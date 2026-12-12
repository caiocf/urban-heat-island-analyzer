"""PipelineCli: argumentos, ordem das etapas, desfecho e codigo de saida (BR5.1, BR5.2, D1, D2).

E o unico modulo que importa todas as etapas. Decide o `ExecutionOutcome` (precedencia de BR5.1) e
o codigo de saida; o OutputWriter so grava arquivos. O modo `--demo-synthetic` (BR5.9, ADR-011) e
importado de forma tardia, so no ramo da opcao explicita: a execucao real nunca carrega o gerador
sintetico.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from datetime import date
from pathlib import Path
from typing import Any

from urban_heat_island import __version__
from urban_heat_island.aoi import AreaDefinition, area_from_bbox, resolve_area
from urban_heat_island.config import (
    CREDENTIAL_ENV_NAMES,
    AppConfig,
    check_startup_environment,
    load_config,
    load_credentials,
    missing_credentials,
)
from urban_heat_island.constants import (
    DATA_ORIGIN_REAL,
    DATA_ORIGIN_SYNTHETIC,
    SYNTHETIC_LABEL,
    SYNTHETIC_SCENE_ID,
)
from urban_heat_island.context import RunContext
from urban_heat_island.errors import PipelineStageError
from urban_heat_island.local_temperature import LocalTemperature
from urban_heat_island.lst import LstCalculator, LstRaster
from urban_heat_island.outcome import (
    EXIT_STAGE_FAILURE,
    INVALID_INPUT_STAGES,
    ExecutionOutcome,
    decide_outcome,
)
from urban_heat_island.outputs import LOG_NAME, OutputWriter
from urban_heat_island.redaction import SensitiveValue, redact_text
from urban_heat_island.scene import LandsatSceneSelector, SceneSelection, search_windows
from urban_heat_island.wiring import build_context, configure_logging, stac_server_name

PROG = "uhi-analyzer"
EPILOG = f"""\
codigos de saida:
  0  sucesso (PNG e resumo gravados)
  1  falha de etapa (inclui nenhum pixel valido); o resumo e gravado quando a area ja era valida
  2  uso invalido ou area invalida; nada e gravado
  3  reservado a execucao parcial de uma etapa futura (nao usado nesta versao)

credenciais: a busca e leitura de uma cena Landsat Level-1 exigem USGS_TOKEN.
--temperature-geotiff importa temperaturas em Celsius, sem rede nem credenciais.
--demo-synthetic gera dados SINTETICOS locais, sem rede nem credencial; toda saida e rotulada
'{SYNTHETIC_LABEL}'.
"""

ContextFactory = Callable[[AppConfig, Mapping[str, SensitiveValue]], RunContext]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Calcula a temperatura da superficie (LST) de uma area a partir de uma cena "
        "Landsat real e grava um PNG e um resumo de execucao.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--bbox",
        nargs=4,
        type=float,
        metavar=("OESTE", "SUL", "LESTE", "NORTE"),
        help="area em graus WGS84 (padrao: Denver); exclusivo com --geojson",
    )
    parser.add_argument("--geojson", metavar="ARQUIVO", help="area em GeoJSON (Polygon)")
    parser.add_argument(
        "--reference-date",
        metavar="AAAA-MM-DD",
        help="data de referencia da busca (padrao: hoje em UTC)",
    )
    parser.add_argument("--config", metavar="ARQUIVO", help="arquivo de configuracao TOML")
    parser.add_argument(
        "--output-dir", metavar="DIRETORIO", help="pasta de saida (padrao: ./output)"
    )
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument(
        "--temperature-geotiff",
        type=Path,
        metavar="ARQUIVO",
        help="GeoTIFF local de temperatura da superfície em Celsius",
    )
    parser.add_argument("--area-name", help="nome da área no mapa de um GeoTIFF local")
    inputs.add_argument(
        "--demo-synthetic",
        action="store_true",
        help=f"demonstracao local com dados SINTETICOS rotulados '{SYNTHETIC_LABEL}' "
        "(sem rede, sem credencial; nunca e o padrao nem uma alternativa a falhas)",
    )
    parser.add_argument("--version", action="version", version=f"{PROG} {__version__}")
    return parser


def _cli_overrides(args: argparse.Namespace) -> dict[str, object]:
    values: dict[str, object] = {
        "bbox": args.bbox,
        "geojson": args.geojson,
        "reference_date": args.reference_date,
        "output_dir": args.output_dir,
    }
    return {key: value for key, value in values.items() if value is not None}


def _report_error(exc: PipelineStageError) -> None:
    print(f"Erro [{exc.stage}]: {exc.message}", file=sys.stderr)
    if exc.remediation:
        print(f"Ação sugerida: {exc.remediation}", file=sys.stderr)


def _require_credentials(
    ctx: RunContext, config: AppConfig, credentials: Mapping[str, SensitiveValue]
) -> None:
    """BR3.12 passo 1 e BR4.8: credencial ausente falha de forma acionavel, sem alternativa."""
    absent = missing_credentials(credentials)
    if absent:
        ctx.record_dependency_status("credential", "credential", False, f"faltam {absent}")
        raise PipelineStageError(
            "lst",
            "authentication",
            f"credencial ausente: defina {', '.join(absent)} no arquivo {config.env_file}",
            detail={"variaveis_ausentes": ", ".join(absent)},
            remediation=(
                f"Copie .env.example para {config.env_file} e preencha "
                f"{', '.join(CREDENTIAL_ENV_NAMES)} com o Application Token da conta USGS ERS "
                "(https://ers.cr.usgs.gov/register, depois Access Tokens). A execucao real nunca "
                "usa dados sinteticos; para so ver o fluxo funcionando use --demo-synthetic."
            ),
        )
    ctx.record_dependency_status("credential", "credential", True, "variaveis presentes")


def _run_stages(
    ctx: RunContext,
    config: AppConfig,
    area: AreaDefinition,
    credentials: Mapping[str, SensitiveValue],
    reference: date,
    demo: bool,
) -> tuple[SceneSelection | None, LstRaster | None, PipelineStageError | None]:
    scene: SceneSelection | None = None
    lst: LstRaster | None = None
    stage = "startup"
    try:
        if not demo:
            stage = "lst"
            with ctx.step("preflight"):
                _require_credentials(ctx, config, credentials)
        stage = "scene-selection"
        with ctx.step("scene-selection"):
            if demo:
                from urban_heat_island.demo_synthetic import (
                    SyntheticRasterReader,
                    synthetic_scene,
                )

                scene = synthetic_scene(area, reference)
                ctx.raster = SyntheticRasterReader(scene)
                ctx.record_provenance(
                    step="scene-selection",
                    source_kind="local_computation",
                    source_name=SYNTHETIC_SCENE_ID,
                    reference=f"synthetic://{SYNTHETIC_SCENE_ID}",
                    details={"data_origin": DATA_ORIGIN_SYNTHETIC, "label": SYNTHETIC_LABEL},
                )
            else:
                scene = LandsatSceneSelector(ctx, stac_server_name(config)).select(area, reference)
        stage = "lst"
        with ctx.step("lst"):
            lst = LstCalculator(ctx, allow_synthetic=demo).calculate(
                area, scene, config.output_dir / "work"
            )
    except PipelineStageError as exc:
        return scene, lst, exc
    except Exception as exc:  # defeito inesperado: nunca um traceback com possivel segredo
        error = PipelineStageError(
            stage,
            "internal",
            redact_text(f"{type(exc).__name__}: {exc}"),
            remediation="Erro interno inesperado; consulte run.log e relate o problema.",
        )
        return scene, lst, error
    return scene, lst, None


def _finish_logging(handler: logging.Handler | None) -> None:
    logger = logging.getLogger("urban_heat_island")
    if handler is not None:
        handler.close()
    for existing in list(logger.handlers):
        logger.removeHandler(existing)


def run(
    args: argparse.Namespace,
    environ: Mapping[str, str],
    context_factory: ContextFactory = build_context,
) -> int:
    demo = bool(args.demo_synthetic)
    handler: logging.Handler | None = None
    local: LocalTemperature | None = None
    try:
        # Fase 1: uso e area. Qualquer rejeicao aqui sai com 2 e nao grava nada (BR5.6).
        check_startup_environment(environ)
        config = load_config(_cli_overrides(args), Path(args.config) if args.config else None)
        configure_logging(config.log_level)
        if args.area_name and args.temperature_geotiff is None:
            raise PipelineStageError(
                "aoi", "validation", "--area-name exige --temperature-geotiff."
            )
        credentials: Mapping[str, SensitiveValue] = {}
        if args.temperature_geotiff is not None:
            if args.reference_date is not None:
                raise PipelineStageError(
                    "aoi", "validation", "--reference-date só se aplica à busca de cenas."
                )
            local = LocalTemperature.open(args.temperature_geotiff, args.area_name)
            ctx = RunContext(
                config=config.to_mapping(),
                timeout_policy=config.timeout_policy,
                retry_policy=config.retry_policy,
            )
        elif demo:
            from urban_heat_island.demo_synthetic import build_demo_context

            ctx = build_demo_context(config)
        else:
            credentials = load_credentials(config.env_file, environ)
            ctx = context_factory(config, credentials)
        with ctx.step("aoi"):
            area = (
                area_from_bbox(local.bbox, "local_raster")
                if local is not None and config.area_origin == "default"
                else resolve_area(config)
            )
    except PipelineStageError as exc:
        _report_error(exc)
        _finish_logging(None)
        if exc.stage in INVALID_INPUT_STAGES:
            return decide_outcome(invalid_input=True, failed_stage=exc.stage).exit_code
        return decide_outcome(failed_stage=exc.stage).exit_code

    # Fase 2: area valida. A pasta de saida e o log em arquivo existem a partir daqui.
    writer = OutputWriter(config.output_dir, allow_synthetic=demo)
    try:
        writer.prepare()
        log_path = config.output_dir / LOG_NAME
        handler = configure_logging(config.log_level, log_path)
        ctx.record.log_path = log_path
    except PipelineStageError as exc:
        _report_error(exc)
        _finish_logging(None)
        return EXIT_STAGE_FAILURE
    if demo:
        ctx.logger.warning("MODO %s", SYNTHETIC_LABEL)
        print(f"*** {SYNTHETIC_LABEL} ***", file=sys.stderr)

    reference = config.reference_date or ctx.now().date()
    if local is None:
        scene, lst, failure = _run_stages(ctx, config, area, credentials, reference, demo)
    else:
        scene, lst, failure = None, None, None
        ctx.logger.info("GeoTIFF de entrada: %s", local.path)
        try:
            with ctx.step("lst"):
                clip_area = None if area.origin == "local_raster" else area
                lst = local.read(clip_area, ctx, config.output_dir / "work")
        except PipelineStageError as exc:
            failure = exc
    outcome: ExecutionOutcome = decide_outcome(
        failed_stage=None if failure is None else failure.stage,
        valid_pixel_count=None if lst is None else lst.valid_pixel_count,
    )
    origin = DATA_ORIGIN_SYNTHETIC if demo else DATA_ORIGIN_REAL
    try:
        with ctx.step("write-outputs"):
            result = writer.write(
                outcome=outcome,
                ctx=ctx,
                area=area,
                reference_date=reference if local is None else None,
                windows=search_windows(reference) if local is None else None,
                scene=scene,
                lst=lst,
                failure=failure,
                data_origin=origin,
                local=local,
            )
    except PipelineStageError as exc:
        if failure is not None:
            _report_error(failure)
        _report_error(exc)
        _finish_logging(handler)
        return EXIT_STAGE_FAILURE

    _print_result(outcome, failure, lst, result.files, demo)
    ctx.logger.info(
        "desfecho %s (%s), codigo %d", outcome.detail_status, outcome.category, outcome.exit_code
    )
    _finish_logging(handler)
    return outcome.exit_code


def _print_result(
    outcome: ExecutionOutcome,
    failure: PipelineStageError | None,
    lst: LstRaster | None,
    files: Sequence[Path],
    demo: bool,
) -> None:
    if failure is not None:
        _report_error(failure)
    elif outcome.detail_status == "no_valid_pixels":
        print(
            "Erro [lst]: nenhum pixel válido na janela da área; estatísticas indisponíveis",
            file=sys.stderr,
        )
    else:
        assert lst is not None
        print(
            f"Concluído ({outcome.detail_status}): {lst.valid_pixel_count} pixels válidos, "
            f"LST {lst.lst_min:.2f} a {lst.lst_max:.2f} °C (média {lst.lst_mean:.2f} °C)."
        )
    if demo:
        print(f"*** {SYNTHETIC_LABEL} ***")
    for path in files:
        print(f"  arquivo: {path}")


def main(
    argv: Sequence[str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    context_factory: ContextFactory = build_context,
) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code: Any = exc.code
        return code if isinstance(code, int) else (0 if code is None else 2)
    return run(args, dict(os.environ if environ is None else environ), context_factory)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
