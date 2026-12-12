"""OutputWriter: PNG de temperatura, resumo de execucao e escrita atomica (BR4.10, BR5.3 a BR5.8).

O OutputWriter nunca decide o codigo de saida: recebe o `ExecutionOutcome` pronto (BR5.1).
"""

from __future__ import annotations

import io
import os
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Final

import numpy as np
import rasterio
from matplotlib import colormaps
from matplotlib.figure import Figure

from urban_heat_island.aoi import AreaDefinition, DateWindow
from urban_heat_island.constants import DATA_ORIGIN_REAL, DATA_ORIGIN_SYNTHETIC, SYNTHETIC_LABEL
from urban_heat_island.context import ProvenanceEntry, RunContext
from urban_heat_island.errors import PipelineStageError
from urban_heat_island.local_temperature import LOCAL_METHOD_NOTE, LocalTemperature
from urban_heat_island.lst import LstRaster
from urban_heat_island.outcome import ExecutionOutcome
from urban_heat_island.redaction import redact_text
from urban_heat_island.resilience import RetryPolicy, TimeoutPolicy
from urban_heat_island.scene import SceneSelection

STAGE = "write-outputs"
PNG_NAME: Final = "lst_temperature.png"
SUMMARY_NAME: Final = "run_summary.md"
LOG_NAME: Final = "run.log"
PNG_SIZE_PX: Final = (1200, 900)
PNG_DPI: Final = 100
UNAVAILABLE: Final = "indisponível"

METHOD_NOTE: Final = (
    "LST de uma banda sem correção atmosférica (sem vapor d'água nem temperatura atmosférica), "
    "calculada com refletância do topo da atmosfera. A emissividade é estimada só pelo NDVI, com "
    "água assumida para NDVI negativo (sombra e neve também caem aí) e refletância negativa "
    "levada a 0. A saturação é detectada pelo DN máximo. Não há validação contra medida de campo. "
    "Os valores são estimativas para análise relativa entre áreas da mesma cena, e não "
    "temperatura absoluta calibrada."
)


@dataclass(frozen=True)
class WriteResult:
    files: Sequence[Path]
    sections_written: Sequence[str]
    notes: Sequence[str] = ()


@dataclass(frozen=True)
class ExecutionSummary:
    summary_id: str
    run_id: str
    scene_id: str | None
    acquired_at: datetime | None
    reference_date: Any
    initial_window: DateWindow | None
    fallback_window: DateWindow | None
    cloud_cover: float | None
    valid_pixel_count: int
    statistics_available: bool
    lst_min: float | None
    lst_mean: float | None
    lst_max: float | None
    step_timings: Mapping[str, float]
    files: Sequence[Path]
    area_bbox: tuple[float, float, float, float]
    selected_window: str | None
    mask_summary: Mapping[str, int] | None
    detail_status: str
    failure_stage: str | None
    failure_message: str | None
    timeout_policy: TimeoutPolicy
    retry_policy: RetryPolicy
    total_duration_seconds: float
    method_note: str
    data_origin: str
    counts: Mapping[str, int | float] = field(default_factory=dict)
    provenance: Sequence[ProvenanceEntry] = ()
    area_name: str | None = None


# --- escrita atomica ---------------------------------------------------------------------------


def write_atomic(path: Path, data: bytes | str) -> None:
    """Escreve em arquivo temporario no mesmo diretorio e renomeia (BR4.10)."""
    payload = data.encode("utf-8") if isinstance(data, str) else data
    temp = path.with_name(f"{path.name}.tmp-{os.getpid()}")
    try:
        with temp.open("wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


def _opt(value: object, fmt: Callable[[Any], str] = str) -> str:
    return UNAVAILABLE if value is None else fmt(value)


def _window(window: DateWindow | None) -> str:
    return (
        UNAVAILABLE if window is None else f"{window.start.isoformat()} a {window.end.isoformat()}"
    )


def _temperature(value: float | None) -> str:
    return UNAVAILABLE if value is None else f"{value:.2f} °C"


def render_summary(summary: ExecutionSummary) -> str:
    """Markdown com exatamente os campos de BR5.4, mais data_origin e procedencia."""
    lines: list[str] = ["# Resumo de execução", ""]
    if summary.data_origin == DATA_ORIGIN_SYNTHETIC:
        lines += [f"> **{SYNTHETIC_LABEL}**", ""]
    area_label = [f"- `area_name`: {summary.area_name}"] if summary.area_name else []
    lines += [
        f"- `summary_id`: {summary.summary_id}",
        f"- `run_id`: {summary.run_id}",
        f"- `data_origin`: {summary.data_origin}",
        f"- `detail_status`: {summary.detail_status}",
        f"- `failure_stage`: {_opt(summary.failure_stage)}",
        f"- `failure_message`: {_opt(summary.failure_message)}",
        "",
        "## Área e cena",
        "",
        *area_label,
        "- `area_bbox` (oeste, sul, leste, norte; WGS84): "
        + ", ".join(f"{v:.6f}" for v in summary.area_bbox),
        f"- `scene_id`: {_opt(summary.scene_id)}",
        f"- `acquired_at`: {_opt(summary.acquired_at, lambda v: v.isoformat())}",
        f"- `reference_date`: {_opt(summary.reference_date, lambda v: v.isoformat())}",
        f"- `initial_window`: {_window(summary.initial_window)}",
        f"- `fallback_window`: {_window(summary.fallback_window)}",
        f"- `selected_window`: {_opt(summary.selected_window)}",
        f"- `cloud_cover`: {_opt(summary.cloud_cover, lambda v: f'{v:.2f} %')}",
        "",
        "## Resultado da LST (°C)",
        "",
        f"- `valid_pixel_count`: {summary.valid_pixel_count}",
        f"- `statistics_available`: {str(summary.statistics_available).lower()}",
        f"- `lst_min`: {_temperature(summary.lst_min)}",
        f"- `lst_mean`: {_temperature(summary.lst_mean)}",
        f"- `lst_max`: {_temperature(summary.lst_max)}",
    ]
    if summary.mask_summary is None:
        lines.append(f"- `mask_summary`: {UNAVAILABLE}")
    else:
        lines.append("- `mask_summary`:")
        lines += [f"  - {name}: {count}" for name, count in summary.mask_summary.items()]
    lines += ["", "## Execução", ""]
    lines.append("- `step_timings` (segundos, relógio monotônico):")
    lines += [f"  - {name}: {value:.2f}" for name, value in summary.step_timings.items()]
    lines += [
        f"- `total_duration_seconds`: {summary.total_duration_seconds:.2f}",
        f"- `timeout_policy`: {summary.timeout_policy.call_timeout_seconds:g} s por chamada",
        f"- `retry_policy`: máximo de {summary.retry_policy.max_attempts} tentativas, espera "
        f"inicial {summary.retry_policy.initial_delay_seconds:g} s, fator "
        f"{summary.retry_policy.growth_factor:g}, espera máxima "
        f"{summary.retry_policy.max_delay_seconds:g} s",
    ]
    if summary.counts:
        lines.append("- contagens:")
        lines += [f"  - {name}: {value}" for name, value in sorted(summary.counts.items())]
    lines += ["- `files`:"] + [f"  - {path.name}" for path in summary.files]
    if summary.provenance:
        lines += ["", "## Procedência", ""]
        for entry in summary.provenance:
            origin = entry.details.get("data_origin")
            suffix = f" (data_origin: {origin})" if origin else ""
            lines.append(
                f"- {entry.step} · {entry.source_kind} · {entry.source_name} · "
                f"{entry.reference}{suffix}"
            )
    lines += ["", "## Nota de método (`method_note`)", "", summary.method_note, ""]
    return "\n".join(lines)


# --- PNG ---------------------------------------------------------------------------------------


def png_title(scene_id: str, acquired_at: datetime | None, data_origin: str) -> str:
    when = UNAVAILABLE if acquired_at is None else acquired_at.strftime("%Y-%m-%d")
    title = f"LST (°C) · {scene_id} · aquisição {when}"
    if data_origin == DATA_ORIGIN_SYNTHETIC:
        title = f"{SYNTHETIC_LABEL}\n{title}"
    return title


def png_footer(area_bbox: tuple[float, float, float, float], run_id: str, data_origin: str) -> str:
    footer = f"bbox WGS84 (O,S,L,N): {', '.join(f'{v:.4f}' for v in area_bbox)} · run_id: {run_id}"
    if data_origin == DATA_ORIGIN_SYNTHETIC:
        footer = f"{SYNTHETIC_LABEL} · {footer}"
    return footer


def render_png(
    lst: LstRaster,
    *,
    scene_id: str,
    acquired_at: datetime | None,
    area_bbox: tuple[float, float, float, float],
    run_id: str,
    data_origin: str,
    area_name: str | None = None,
) -> bytes:
    """BR5.3: 1200 por 900 px, legenda `LST (°C)`, pixels mascarados transparentes."""
    with rasterio.open(lst.pixel_grid_ref) as src:
        data = src.read(1).astype("float64")
        bounds = src.bounds
        coordinate_unit = "graus" if src.crs.is_geographic else src.crs.linear_units
    masked = np.ma.masked_equal(data, lst.nodata_value)
    cmap = colormaps["inferno"].with_extremes(bad=(0.0, 0.0, 0.0, 0.0))
    synthetic = data_origin == DATA_ORIGIN_SYNTHETIC
    title = png_title(scene_id, acquired_at, data_origin)
    if area_name:
        title = f"{area_name}\n{title}"
    figure = Figure(figsize=(PNG_SIZE_PX[0] / PNG_DPI, PNG_SIZE_PX[1] / PNG_DPI), dpi=PNG_DPI)
    axes = figure.subplots()
    image = axes.imshow(
        masked,
        cmap=cmap,
        extent=(bounds.left, bounds.right, bounds.bottom, bounds.top),
        interpolation="nearest",
    )
    axes.set_title(title, color="#b00020" if synthetic else "black", fontsize=13)
    axes.set_xlabel(f"x ({lst.crs}, {coordinate_unit})")
    axes.set_ylabel(f"y ({lst.crs}, {coordinate_unit})")
    figure.colorbar(image, ax=axes, label="LST (°C)")
    footer = png_footer(area_bbox, run_id, data_origin)
    figure.text(
        0.5, 0.012, footer, ha="center", fontsize=9, color="#b00020" if synthetic else "gray"
    )
    figure.subplots_adjust(
        left=0.1, right=0.95, top=0.9 if synthetic or area_name else 0.93, bottom=0.1
    )
    buffer = io.BytesIO()
    figure.savefig(
        buffer,
        format="png",
        dpi=PNG_DPI,
        metadata={
            "Title": title.replace("\n", " "),
            "run_id": run_id,
            "scene_id": scene_id,
            "data_origin": data_origin,
        },
    )
    return buffer.getvalue()


# --- OutputWriter ------------------------------------------------------------------------------


class OutputWriter:
    def __init__(self, output_dir: Path, *, allow_synthetic: bool = False) -> None:
        self._dir = output_dir
        self._allow_synthetic = allow_synthetic

    @property
    def output_dir(self) -> Path:
        return self._dir

    def prepare(self) -> None:
        """BR5.8: cria a pasta de saida e o `.gitignore` interno com `*` (so se nao existir)."""
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
            guard = self._dir / ".gitignore"
            if not guard.exists():
                write_atomic(guard, "*\n")
        except OSError as exc:
            raise self._write_error(self._dir, exc) from None

    def write(
        self,
        *,
        outcome: ExecutionOutcome,
        ctx: RunContext,
        area: AreaDefinition,
        reference_date: Any,
        scene: SceneSelection | None,
        lst: LstRaster | None,
        failure: PipelineStageError | None,
        data_origin: str,
        windows: tuple[DateWindow, DateWindow] | None = None,
        local: LocalTemperature | None = None,
    ) -> WriteResult:
        scene_origin = None if scene is None else scene.data_origin
        if DATA_ORIGIN_SYNTHETIC in (data_origin, scene_origin) and not self._allow_synthetic:
            raise PipelineStageError(
                STAGE,
                "validation",
                "dados sinteticos sao recusados na execucao real (BR5.9)",
                remediation="Use --demo-synthetic apenas para a demonstracao rotulada.",
            )
        self.prepare()
        png_path = self._dir / PNG_NAME
        summary_path = self._dir / SUMMARY_NAME
        sections: list[str] = []
        notes: list[str] = []
        files: list[Path] = []
        try:
            source = local if local is not None else scene
            if outcome.category == "success" and lst is not None and source is not None:
                png = render_png(
                    lst,
                    scene_id=source.scene_id,
                    acquired_at=source.acquired_at,
                    area_bbox=area.bbox,
                    run_id=ctx.run_id,
                    data_origin=data_origin,
                    area_name=local.area_name if local else None,
                )
                write_atomic(png_path, png)
                files.append(png_path)
                sections.append("png")
            elif png_path.exists():
                png_path.unlink()
                notes.append(f"{PNG_NAME} de execução anterior removido")
        except OSError as exc:
            raise self._write_error(png_path, exc) from None

        log_path = ctx.record.log_path
        files.append(summary_path)
        if log_path is not None and log_path.exists():
            files.append(log_path)
        if lst is not None:
            files.append(lst.pixel_grid_ref)
        summary = self._build_summary(
            outcome,
            ctx,
            area,
            reference_date,
            scene,
            lst,
            failure,
            data_origin,
            files,
            windows,
            local,
        )
        try:
            write_atomic(summary_path, render_summary(summary))
        except OSError as exc:
            raise self._write_error(summary_path, exc) from None
        sections.append("summary")
        return WriteResult(files=files, sections_written=sections, notes=notes)

    def _build_summary(
        self,
        outcome: ExecutionOutcome,
        ctx: RunContext,
        area: AreaDefinition,
        reference_date: Any,
        scene: SceneSelection | None,
        lst: LstRaster | None,
        failure: PipelineStageError | None,
        data_origin: str,
        files: Sequence[Path],
        windows: tuple[DateWindow, DateWindow] | None,
        local: LocalTemperature | None = None,
    ) -> ExecutionSummary:
        failure_message = None
        failure_stage = None
        if failure is not None:
            failure_stage = failure.stage
            failure_message = redact_text(
                f"{failure.message} {failure.remediation}".strip()
            ).replace("\n", " ")
        elif outcome.detail_status == "no_valid_pixels":
            failure_stage = outcome.stage
            failure_message = "nenhum pixel válido na janela da área (nuvens, sombra, fora da área)"
        source = local if local is not None else scene
        return ExecutionSummary(
            summary_id=f"summary-{ctx.run_id}",
            run_id=ctx.run_id,
            scene_id=None if source is None else source.scene_id,
            acquired_at=None if source is None else source.acquired_at,
            reference_date=reference_date,
            initial_window=scene.initial_window if scene else (windows[0] if windows else None),
            fallback_window=scene.fallback_window if scene else (windows[1] if windows else None),
            cloud_cover=None if scene is None else scene.cloud_cover,
            valid_pixel_count=0 if lst is None else lst.valid_pixel_count,
            statistics_available=False if lst is None else lst.statistics_available,
            lst_min=None if lst is None else lst.lst_min,
            lst_mean=None if lst is None else lst.lst_mean,
            lst_max=None if lst is None else lst.lst_max,
            step_timings=dict(ctx.record.step_timings),
            files=list(files),
            area_bbox=area.bbox,
            selected_window=None if scene is None else scene.selected_window,
            mask_summary=None if lst is None else dict(lst.mask_summary),
            detail_status=outcome.detail_status,
            failure_stage=failure_stage,
            failure_message=failure_message,
            timeout_policy=ctx.timeout_policy,
            retry_policy=ctx.retry_policy,
            total_duration_seconds=ctx.total_duration_seconds(),
            method_note=LOCAL_METHOD_NOTE if local else METHOD_NOTE,
            data_origin=data_origin if data_origin else DATA_ORIGIN_REAL,
            counts=dict(ctx.record.counts),
            provenance=tuple(ctx.record.provenance_entries),
            area_name=local.area_name if local else None,
        )

    @staticmethod
    def _write_error(path: Path, exc: OSError) -> PipelineStageError:
        return PipelineStageError(
            STAGE,
            "source_unavailable",
            f"nao foi possivel gravar em {path}: {exc.strerror or exc}",
            detail={"path": str(path)},
            remediation="Confira permissao, espaco em disco e o caminho de --output-dir.",
        )
