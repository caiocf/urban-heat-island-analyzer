"""LstCalculator: temperatura da superficie terrestre (LST) a partir de DN Landsat de nivel 1.

Formulas em precisao dupla, sem aleatoriedade (BR4.6). Todas as grandezas em unidades do SI
(BR3.5). A LST e simplificada (mono-window de uma banda, sem correcao atmosferica): ver a nota de
metodo em `outputs.METHOD_NOTE` (BR3.13).
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np
import rasterio
import shapely
from rasterio.transform import Affine

from urban_heat_island import crs
from urban_heat_island.aoi import AreaDefinition
from urban_heat_island.constants import (
    ASSET_KEYS,
    COLLECTION,
    DATA_ORIGIN_SYNTHETIC,
    PROBE_WINDOW_SIZE,
    SINGLE_BAND,
    SYNTHETIC_LABEL,
)
from urban_heat_island.context import RunContext
from urban_heat_island.errors import PipelineStageError
from urban_heat_island.mtl import CalibrationCoefficients, parse_mtl
from urban_heat_island.scene import SceneSelection

STAGE = "lst"
NODATA: Final = -9999.0
KELVIN_OFFSET: Final = 273.15
WAVELENGTH_B10_M: Final = 10.895e-6
RHO_MK: Final = 1.438e-2
EMISSIVITY_WATER: Final = 0.991
EMISSIVITY_SOIL: Final = 0.971
EMISSIVITY_VEGETATION: Final = 0.987
NDVI_SOIL_LIMIT: Final = 0.2
NDVI_VEGETATION_LIMIT: Final = 0.5
SATURATED_DN: Final = 65535
RASTER_NAME: Final = "lst_celsius.tif"

# Ordem de precedencia dos motivos de mascara (BR3.6). Cada pixel conta no primeiro motivo.
MASK_REASONS: Final = (
    "fill",
    "dilated_cloud",
    "cirrus",
    "cloud",
    "cloud_shadow",
    "saturated",
    "outside_aoi",
    "radiance_invalid",
    "ndvi_invalid",
    "lst_invalid",
)
QA_BIT_FILL, QA_BIT_DILATED, QA_BIT_CIRRUS, QA_BIT_CLOUD, QA_BIT_SHADOW = 0, 1, 2, 3, 4


# --- formulas puras --------------------------------------------------------------------------


def radiance(dn: np.ndarray, mult: float, add: float) -> np.ndarray:
    """BR3.2: radiancia = MULT * DN + ADD."""
    return mult * dn.astype(np.float64) + add


def brightness_temperature(rad: np.ndarray, k1: float, k2: float) -> np.ndarray:
    """BR3.2: BT (K) = K2 / ln(K1 / L + 1). Radiancia menor ou igual a 0 gera NaN."""
    safe = np.where(rad > 0, rad, np.nan)
    with np.errstate(all="ignore"):
        return k2 / np.log(k1 / safe + 1.0)


def reflectance(dn: np.ndarray, mult: float, add: float, sun_elevation_deg: float) -> np.ndarray:
    """BR3.3: refletancia do topo da atmosfera, corrigida pelo seno da elevacao solar."""
    return (mult * dn.astype(np.float64) + add) / math.sin(math.radians(sun_elevation_deg))


def ndvi(red: np.ndarray, nir: np.ndarray) -> np.ndarray:
    """BR3.3: (nir - red) / (nir + red); soma zero ou valor nao finito gera NaN."""
    red = np.asarray(red, dtype=np.float64)
    nir = np.asarray(nir, dtype=np.float64)
    total = nir + red
    with np.errstate(all="ignore"):
        value = (nir - red) / np.where(total == 0, np.nan, total)
    return np.where(np.isfinite(value), value, np.nan)


def emissivity_from_ndvi(values: np.ndarray) -> np.ndarray:
    """BR3.4: agua para NDVI < 0, solo para 0 a < 0,2, vegetacao acima de 0,5, mistura entre."""
    pv = np.clip(
        ((values - NDVI_SOIL_LIMIT) / (NDVI_VEGETATION_LIMIT - NDVI_SOIL_LIMIT)) ** 2, 0, 1
    )
    mixed = EMISSIVITY_VEGETATION * pv + EMISSIVITY_SOIL * (1.0 - pv)
    return np.select(
        [values < 0, values < NDVI_SOIL_LIMIT, values > NDVI_VEGETATION_LIMIT],
        [EMISSIVITY_WATER, EMISSIVITY_SOIL, EMISSIVITY_VEGETATION],
        default=mixed,
    )


def lst_kelvin(bt: np.ndarray, emissivity: np.ndarray) -> np.ndarray:
    """BR3.5: LST_K = BT / (1 + (lambda * BT / rho) * ln(emissividade)), lambda em metros."""
    with np.errstate(all="ignore"):
        return bt / (1.0 + (WAVELENGTH_B10_M * bt / RHO_MK) * np.log(emissivity))


# --- calculo sobre uma janela ----------------------------------------------------------------


@dataclass(frozen=True)
class LstComputation:
    lst_celsius: np.ndarray  # float64; NaN nos pixels mascarados
    mask_summary: dict[str, int]
    reflectance_clamped: int


def compute_lst(
    dn10: np.ndarray,
    dn4: np.ndarray,
    dn5: np.ndarray,
    qa: np.ndarray,
    inside_aoi: np.ndarray,
    coefficients: CalibrationCoefficients,
) -> LstComputation:
    """BR3.1 a BR3.6: mascara com um so motivo por pixel e LST em Celsius nos pixels validos."""
    c = coefficients
    qa = qa.astype(np.int64)
    rad = radiance(dn10, c.radiance_mult_b10, c.radiance_add_b10)
    bt = brightness_temperature(rad, c.k1_constant_b10, c.k2_constant_b10)
    red_raw = reflectance(dn4, c.reflectance_mult_b4, c.reflectance_add_b4, c.sun_elevation_deg)
    nir_raw = reflectance(dn5, c.reflectance_mult_b5, c.reflectance_add_b5, c.sun_elevation_deg)
    negative = (red_raw < 0) | (nir_raw < 0)
    index = ndvi(np.maximum(red_raw, 0.0), np.maximum(nir_raw, 0.0))
    kelvin = lst_kelvin(bt, emissivity_from_ndvi(np.nan_to_num(index, nan=0.0)))
    celsius = kelvin - KELVIN_OFFSET

    def bit(position: int) -> np.ndarray:
        return ((qa >> position) & 1).astype(bool)

    conditions = (
        bit(QA_BIT_FILL) | (dn10 == 0),
        bit(QA_BIT_DILATED),
        bit(QA_BIT_CIRRUS),
        bit(QA_BIT_CLOUD),
        bit(QA_BIT_SHADOW),
        (dn10 == SATURATED_DN) | (dn4 == SATURATED_DN) | (dn5 == SATURATED_DN),
        ~inside_aoi,
        ~(rad > 0) | ~np.isfinite(bt),
        ~np.isfinite(index),
        ~np.isfinite(celsius),
    )
    code = np.zeros(dn10.shape, dtype=np.int8)
    for number, condition in enumerate(conditions, start=1):
        code = np.where((code == 0) & condition, np.int8(number), code)
    valid = code == 0
    summary = {"valid": int(valid.sum())}
    for number, reason in enumerate(MASK_REASONS, start=1):
        summary[reason] = int((code == number).sum())
    return LstComputation(
        lst_celsius=np.where(valid, celsius, np.nan),
        mask_summary=summary,
        reflectance_clamped=int((negative & valid).sum()),
    )


# --- grade e janela de pixels ----------------------------------------------------------------


def pixel_window(
    area: AreaDefinition, epsg: int, shape: tuple[int, int], transform: tuple[float, ...]
) -> dict[str, int]:
    """BR3.1: janela inteira, arredondada para fora e recortada ao raster (bbox projetado)."""
    a, b, c, d, e, f = transform[:6]
    if b != 0 or d != 0 or a <= 0 or e >= 0:
        raise PipelineStageError(
            STAGE, "internal", "grade do raster nao e norte-acima: rotacao nao suportada"
        )
    x0, y0, x1, y1 = crs.transform_bbox(area.bbox, crs.WGS84, f"EPSG:{epsg}")
    rows, cols = shape
    col0 = max(0, math.floor((x0 - c) / a))
    col1 = min(cols, math.ceil((x1 - c) / a))
    row0 = max(0, math.floor((y1 - f) / e))
    row1 = min(rows, math.ceil((y0 - f) / e))
    if col1 <= col0 or row1 <= row0:
        raise PipelineStageError(
            STAGE,
            "data_unavailable",
            "a janela de pixels da area fica fora do raster da cena",
            detail={"area_bbox": str(area.bbox)},
            remediation="Escolha uma area coberta pela cena.",
        )
    return {"col_off": col0, "row_off": row0, "width": col1 - col0, "height": row1 - row0}


@dataclass(frozen=True)
class LstRaster:
    lst_id: str
    pixel_grid_ref: Path
    crs: str
    resolution: tuple[float, float]
    unit: str
    nodata_value: float
    valid_pixel_count: int
    statistics_available: bool
    lst_min: float | None
    lst_mean: float | None
    lst_max: float | None
    mask_summary: dict[str, int]
    reference: str
    data_origin: str
    shape: tuple[int, int]


def _write_raster_atomic(
    path: Path,
    data: np.ndarray,
    transform: Affine,
    crs_text: str,
    tags: dict[str, str],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f"{path.name}.tmp-{os.getpid()}")
    try:
        with rasterio.open(
            temp,
            "w",
            driver="GTiff",
            height=data.shape[0],
            width=data.shape[1],
            count=1,
            dtype="float32",
            crs=crs_text,
            transform=transform,
            nodata=NODATA,
        ) as dst:
            dst.write(data.astype("float32"), 1)
            dst.update_tags(**tags)
        os.replace(temp, path)
    except (OSError, rasterio.errors.RasterioError) as exc:
        temp.unlink(missing_ok=True)
        raise PipelineStageError(
            "write-outputs",
            "source_unavailable",
            f"nao foi possivel gravar o raster local {path}: {exc}",
            remediation="Confira permissao e espaco em disco do diretorio de saida.",
        ) from None
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


class LstCalculator:
    def __init__(self, ctx: RunContext, *, allow_synthetic: bool = False) -> None:
        self._ctx = ctx
        self._allow_synthetic = allow_synthetic

    def calculate(self, area: AreaDefinition, scene: SceneSelection, work_dir: Path) -> LstRaster:
        ctx = self._ctx
        self._refuse_unsupported(scene)
        if scene.proj_epsg is None or scene.proj_shape is None or scene.proj_transform is None:
            raise PipelineStageError(
                STAGE,
                "data_unavailable",
                f"a cena {scene.scene_id} nao traz proj:epsg, proj:shape e proj:transform",
            )
        window = pixel_window(area, scene.proj_epsg, scene.proj_shape, scene.proj_transform)
        coefficients = self._validate_access(scene, window)

        bands: dict[str, np.ndarray] = {}
        for logical in ("lwir11", "red", "nir08", "qa_pixel"):
            data = ctx.read_window(scene.asset_hrefs[logical], window, [SINGLE_BAND], stage=STAGE)
            plane = np.asarray(data)[0]
            if plane.shape != (window["height"], window["width"]):
                raise PipelineStageError(
                    STAGE,
                    "source_unavailable",
                    f"a banda {ASSET_KEYS[logical]} devolveu formato {plane.shape}, esperado "
                    f"{(window['height'], window['width'])}",
                )
            bands[logical] = plane
        ctx.record_provenance(
            step=STAGE,
            source_kind="landsat_asset",
            source_name=f"{scene.provider} {scene.scene_id}",
            reference=scene.asset_hrefs["lwir11"],
            details={
                "bands": ", ".join(ASSET_KEYS[k] for k in bands),
                "window": f"{window['width']}x{window['height']}",
                "data_origin": scene.data_origin,
            },
        )

        a, b, c, d, e, f = scene.proj_transform[:6]
        crs_text = f"EPSG:{scene.proj_epsg}"
        projected = crs.transform_geometry(area.shape(), crs.WGS84, crs_text)
        cols = c + (window["col_off"] + np.arange(window["width"]) + 0.5) * a
        rows = f + (window["row_off"] + np.arange(window["height"]) + 0.5) * e
        grid_x, grid_y = np.meshgrid(cols, rows)
        inside = shapely.contains_xy(projected, grid_x, grid_y)

        result = compute_lst(
            bands["lwir11"], bands["red"], bands["nir08"], bands["qa_pixel"], inside, coefficients
        )
        total = window["width"] * window["height"]
        assert sum(result.mask_summary.values()) == total
        valid = result.mask_summary["valid"]
        ctx.set_count("window_pixels", total)
        ctx.set_count("valid_pixels", valid)
        ctx.set_count("reflectance_clamped", result.reflectance_clamped)

        values = result.lst_celsius[np.isfinite(result.lst_celsius)]
        stats = (float(values.min()), float(values.mean()), float(values.max())) if valid else None
        tags = {"data_origin": scene.data_origin, "scene_id": scene.scene_id, "unit": "degC"}
        if scene.data_origin == DATA_ORIGIN_SYNTHETIC:
            tags["label"] = SYNTHETIC_LABEL
        path = work_dir / ctx.run_id / RASTER_NAME
        _write_raster_atomic(
            path,
            np.where(np.isfinite(result.lst_celsius), result.lst_celsius, NODATA),
            Affine(a, b, c + window["col_off"] * a, d, e, f + window["row_off"] * e),
            crs_text,
            tags,
        )
        ctx.record_provenance(
            step=STAGE,
            source_kind="local_computation",
            source_name="LstCalculator mono-window",
            reference=scene.calibration_ref,
            details={
                "scene_id": scene.scene_id,
                "acquired_at": "" if scene.acquired_at is None else scene.acquired_at.isoformat(),
                "provider": scene.provider,
                "collection": scene.collection,
                "quality_band": "QA_PIXEL",
                "data_origin": scene.data_origin,
                **coefficients.as_details(),
            },
        )
        ctx.record_peak_memory()
        return LstRaster(
            lst_id=f"lst-{ctx.run_id}",
            pixel_grid_ref=path,
            crs=crs_text,
            resolution=(abs(a), abs(e)),
            unit="degC",
            nodata_value=NODATA,
            valid_pixel_count=valid,
            statistics_available=valid > 0,
            lst_min=None if stats is None else stats[0],
            lst_mean=None if stats is None else stats[1],
            lst_max=None if stats is None else stats[2],
            mask_summary=result.mask_summary,
            reference=scene.scene_id,
            data_origin=scene.data_origin,
            shape=(window["height"], window["width"]),
        )

    def _refuse_unsupported(self, scene: SceneSelection) -> None:
        if scene.collection != COLLECTION:
            raise PipelineStageError(
                STAGE,
                "validation",
                "a calibracao de DN nao e aplicada a produto ja processado e essa configuracao "
                "nao e suportada nesta versao",
            )
        synthetic_port = bool(getattr(self._ctx.raster, "synthetic", False))
        if (scene.data_origin == DATA_ORIGIN_SYNTHETIC or synthetic_port) and not (
            self._allow_synthetic
        ):
            raise PipelineStageError(
                STAGE,
                "validation",
                "dados sinteticos sao recusados na execucao real (BR5.9)",
                remediation="Use --demo-synthetic apenas para a demonstracao rotulada.",
            )

    def _validate_access(
        self, scene: SceneSelection, window: dict[str, int]
    ) -> CalibrationCoefficients:
        """BR3.12: baixa o MTL, valida os coeficientes e le uma janela minima da banda 10."""
        ctx = self._ctx
        dependency = "mtl"
        try:
            text = ctx.fetch_text(scene.calibration_ref, stage=STAGE)
            coefficients = parse_mtl(text, stage=STAGE)
            ctx.record_dependency_status("mtl", "external_dataset", True, "coeficientes validos")
            dependency = "landsat_asset"
            probe = {
                "col_off": window["col_off"],
                "row_off": window["row_off"],
                "width": min(PROBE_WINDOW_SIZE, window["width"]),
                "height": min(PROBE_WINDOW_SIZE, window["height"]),
            }
            ctx.read_window(scene.asset_hrefs["lwir11"], probe, [SINGLE_BAND], stage=STAGE)
            ctx.record_dependency_status("landsat_asset", "external_dataset", True, "janela lida")
        except PipelineStageError as exc:
            ctx.record_dependency_status(dependency, "external_dataset", False, exc.message)
            raise
        return coefficients
