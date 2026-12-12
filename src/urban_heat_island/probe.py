"""Sonda de acesso real (BR3.12): valida o acesso aos dados reais antes de qualquer calculo.

Uso: `python -m urban_heat_island.probe [--config ARQUIVO.toml]`

Ordem: (1) busca STAC publica de uma cena sobre a area do corte, confirmando as chaves reais dos
ativos e o nome da propriedade de nuvens; (2) credencial presente no `.env`; (3) download
autenticado do MTL e validacao dos coeficientes; (4) leitura de uma janela de 16 por 16 pixels da
banda 10. Nenhum dado e simulado. Nenhum valor de credencial e impresso.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from urban_heat_island.config import (
    CREDENTIAL_ENV_NAMES,
    AppConfig,
    check_startup_environment,
    load_config,
    load_credentials,
    missing_credentials,
)
from urban_heat_island.constants import (
    ASSET_KEYS,
    CLOUD_COVER_PROPERTY,
    COLLECTION,
    PLATFORM_PROPERTY,
    PLATFORMS,
    PROBE_WINDOW_SIZE,
    SINGLE_BAND,
)
from urban_heat_island.context import RunContext
from urban_heat_island.errors import PipelineStageError
from urban_heat_island.mtl import CalibrationCoefficients, parse_mtl
from urban_heat_island.redaction import SensitiveUrl, redact_text
from urban_heat_island.wiring import build_context, configure_logging, stac_server_name

STAGE = "lst"
PROBE_BBOX = (-105.00, 39.74, -104.96, 39.78)
PROBE_LOOKBACK_DAYS = 60
AUTH_MECHANISM = "cabecalho Authorization: Bearer com o Application Token do USGS ERS"


@dataclass
class ProbeEvidence:
    """Evidencia do acesso real. Nunca contem valores de credencial."""

    scene_id: str | None = None
    platform: str | None = None
    cloud_cover_property: str | None = None
    real_asset_keys: list[str] = field(default_factory=list)
    missing_asset_keys: list[str] = field(default_factory=list)
    mtl_asset_key: str | None = None
    auth_mechanism: str = AUTH_MECHANISM
    mtl_coefficients_ok: bool = False
    window_shape: tuple[int, ...] | None = None
    window_dtype: str | None = None
    steps: list[tuple[str, bool, str]] = field(default_factory=list)
    error: str | None = None
    failed_step: str | None = None

    def add(self, name: str, ok: bool, detail: str) -> None:
        self.steps.append((name, ok, redact_text(detail)))


def _search_scene(ctx: RunContext, config: AppConfig, today: datetime) -> dict[str, Any]:
    server = stac_server_name(config)
    start = (today - timedelta(days=PROBE_LOOKBACK_DAYS)).strftime("%Y-%m-%dT00:00:00Z")
    result = ctx.call_tool(
        server,
        "stac_search_multi",
        {
            "bbox": list(PROBE_BBOX),
            "datetime_range": [start, today.strftime("%Y-%m-%dT23:59:59Z")],
            "collections": [COLLECTION],
            "limit": 20,
        },
        stage="scene-selection",
    )
    items = [i for i in result.get("items", []) if isinstance(i, Mapping)]
    candidates = [
        i for i in items if (i.get("properties") or {}).get(PLATFORM_PROPERTY) in PLATFORMS
    ]
    if not candidates:
        raise PipelineStageError(
            "scene-selection",
            "data_unavailable",
            f"nenhuma cena Landsat 8 ou 9 da colecao {COLLECTION} nos ultimos "
            f"{PROBE_LOOKBACK_DAYS} dias sobre a area da sonda",
        )
    candidates.sort(
        key=lambda i: str(i.get("datetime") or i["properties"].get("datetime")), reverse=True
    )
    return dict(candidates[0])


def _check_catalog_item(item: Mapping[str, Any], evidence: ProbeEvidence) -> None:
    assets = item.get("assets") or {}
    props = item.get("properties") or {}
    evidence.scene_id = str(item.get("id"))
    evidence.platform = str(props.get(PLATFORM_PROPERTY))
    evidence.real_asset_keys = sorted(assets)
    evidence.missing_asset_keys = [
        logical for logical, real in ASSET_KEYS.items() if real not in assets
    ]
    evidence.mtl_asset_key = ASSET_KEYS["mtl"]
    cloud = props.get(CLOUD_COVER_PROPERTY)
    if isinstance(cloud, int | float) and not isinstance(cloud, bool):
        evidence.cloud_cover_property = CLOUD_COVER_PROPERTY
    if evidence.missing_asset_keys or evidence.cloud_cover_property is None:
        raise PipelineStageError(
            "scene-selection",
            "data_unavailable",
            "as chaves de ativos ou a propriedade de nuvens do catalogo diferem das constantes: "
            f"ausentes={evidence.missing_asset_keys}, "
            f"propriedade_de_nuvens={'ok' if evidence.cloud_cover_property else 'ausente'}",
            remediation="Atualize a tabela ASSET_KEYS em constants.py com as chaves reais.",
        )


def _window_for(item: Mapping[str, Any]) -> dict[str, int]:
    shape = (item.get("properties") or {}).get("proj:shape")
    size = PROBE_WINDOW_SIZE
    if not (isinstance(shape, list | tuple) and len(shape) == 2):
        return {"col_off": 0, "row_off": 0, "width": size, "height": size}
    rows, cols = int(shape[0]), int(shape[1])
    return {
        "col_off": max(0, cols // 2 - size // 2),
        "row_off": max(0, rows // 2 - size // 2),
        "width": size,
        "height": size,
    }


def run_probe(
    ctx: RunContext,
    config: AppConfig,
    environ: Mapping[str, str],
    *,
    today: datetime | None = None,
) -> ProbeEvidence:
    """Executa a sonda e devolve a evidencia. Em falha, `evidence.error` traz o erro sanitizado."""
    evidence = ProbeEvidence()
    today = today or datetime.now(UTC)
    step = "catalogo"
    try:
        with ctx.step("probe"):
            item = _search_scene(ctx, config, today)
            _check_catalog_item(item, evidence)
            ctx.record_dependency_status(
                "stac_catalog", "direct_client", True, f"cena {evidence.scene_id}"
            )
            ctx.record_provenance(
                step="probe",
                source_kind="stac_catalog",
                source_name=stac_server_name(config),
                reference=config.stac_url,
                details={"scene_id": evidence.scene_id or ""},
            )
            evidence.add(
                step, True, f"cena {evidence.scene_id}; {len(evidence.real_asset_keys)} ativos"
            )

            step = "credencial"
            credentials = load_credentials(config.env_file, environ)
            absent = missing_credentials(credentials)
            if absent:
                ctx.record_dependency_status("credential", "credential", False, f"faltam {absent}")
                raise PipelineStageError(
                    STAGE,
                    "authentication",
                    f"credencial ausente: defina {', '.join(absent)} no arquivo {config.env_file}",
                    detail={"variaveis_ausentes": ", ".join(absent)},
                    remediation=(
                        f"Crie {config.env_file} a partir de .env.example e preencha "
                        f"{', '.join(CREDENTIAL_ENV_NAMES)} (Application Token da conta USGS ERS)."
                    ),
                )
            ctx.record_dependency_status("credential", "credential", True, "variaveis presentes")
            evidence.add(step, True, f"variaveis presentes: {', '.join(sorted(credentials))}")

            step = "mtl"
            assets = item["assets"]
            mtl_href = SensitiveUrl(str(assets[ASSET_KEYS["mtl"]]["href"]))
            text = ctx.fetch_text(mtl_href, stage=STAGE)
            coefficients: CalibrationCoefficients = parse_mtl(text, stage=STAGE)
            evidence.mtl_coefficients_ok = True
            ctx.record_dependency_status("mtl", "external_dataset", True, "coeficientes validos")
            evidence.add(
                step, True, f"{len(coefficients.as_details())} coeficientes numericos e finitos"
            )

            step = "janela"
            href = SensitiveUrl(str(assets[ASSET_KEYS["lwir11"]]["href"]))
            window = _window_for(item)
            data = ctx.read_window(href, window, [SINGLE_BAND], stage=STAGE)
            evidence.window_shape = tuple(int(n) for n in data.shape)
            evidence.window_dtype = str(data.dtype)
            expected = (1, PROBE_WINDOW_SIZE, PROBE_WINDOW_SIZE)
            if evidence.window_shape != expected:
                raise PipelineStageError(
                    STAGE,
                    "source_unavailable",
                    f"janela lida com formato {evidence.window_shape}, esperado {expected}",
                )
            ctx.record_dependency_status("landsat_asset", "external_dataset", True, "janela lida")
            evidence.add(step, True, f"janela {evidence.window_shape} {evidence.window_dtype}")
    except PipelineStageError as exc:
        evidence.failed_step = step
        evidence.error = f"[{exc.stage}/{exc.category}] {exc.message}"
        if exc.remediation:
            evidence.error += f" Acao: {exc.remediation}"
        evidence.add(step, False, evidence.error)
        ctx.record_dependency_status(
            {"catalogo": "stac_catalog", "credencial": "credential", "mtl": "mtl"}.get(
                step, "landsat_asset"
            ),
            "external_dataset",
            False,
            evidence.error,
        )
    return evidence


def format_report(evidence: ProbeEvidence) -> str:
    lines = ["Sonda de acesso real (BR3.12)"]
    for name, ok, detail in evidence.steps:
        lines.append(f"  [{'OK' if ok else 'FALHA'}] {name}: {detail}")
    lines.append(f"Cena: {evidence.scene_id} ({evidence.platform})")
    lines.append(f"Propriedade de nuvens: {evidence.cloud_cover_property}")
    lines.append(f"Chaves dos ativos exigidas ausentes: {evidence.missing_asset_keys or 'nenhuma'}")
    lines.append(f"Chave real do MTL: {evidence.mtl_asset_key}")
    lines.append(f"Mecanismo de autenticacao: {evidence.auth_mechanism}")
    lines.append(f"Janela lida: {evidence.window_shape} {evidence.window_dtype or ''}".rstrip())
    lines.append(
        "Resultado: " + ("SUCESSO" if evidence.error is None else f"FALHA - {evidence.error}")
    )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m urban_heat_island.probe", description=__doc__)
    parser.add_argument("--config", type=Path, default=None, help="arquivo TOML opcional")
    args = parser.parse_args(argv)
    environ = dict(os.environ)
    try:
        check_startup_environment(environ)
        config = load_config({}, args.config)
        configure_logging(config.log_level)
        credentials = load_credentials(config.env_file, environ)
        ctx = build_context(config, credentials)
    except PipelineStageError as exc:
        print(f"Falha na inicializacao: {exc.message} {exc.remediation}", file=sys.stderr)
        return 1
    evidence = run_probe(ctx, config, environ)
    print(format_report(evidence))
    logging.getLogger("urban_heat_island").handlers.clear()
    return 0 if evidence.error is None else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
