"""Modo de demonstracao sintetica local (BR5.9, ADR-011).

SINTÉTICO, NÃO É OBSERVAÇÃO DE SATÉLITE. Este modulo gera, em memoria e de forma determinista, uma
cena e rasters sinteticos para demonstrar o fluxo completo sem rede e sem credencial. So e usado
quando a pessoa passa `--demo-synthetic`: o `cli` o importa nesse ramo e em nenhum outro. Nunca e
padrao e nunca e alternativa depois de uma falha na execucao real.

Os campos (temperatura, NDVI, nuvem) sao funcoes matematicas fixas das coordenadas de pixel, sem
sorteio. Eles NAO representam nenhum lugar real.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any, Final

import numpy as np
from shapely.geometry import box, mapping, shape

from urban_heat_island import crs
from urban_heat_island.aoi import AreaDefinition
from urban_heat_island.config import AppConfig
from urban_heat_island.constants import (
    COLLECTION,
    DATA_ORIGIN_SYNTHETIC,
    SYNTHETIC_LABEL,
    SYNTHETIC_SCENE_ID,
)
from urban_heat_island.context import RunContext
from urban_heat_island.errors import ToolError
from urban_heat_island.mtl import CalibrationCoefficients, parse_mtl
from urban_heat_island.ports import FeatureBatch, VectorLayerName
from urban_heat_island.redaction import SensitiveUrl
from urban_heat_island.scene import SceneSelection, search_windows

PIXEL_SIZE_M: Final = 30.0
GRID_PADDING_PIXELS: Final = 8
SERVER_NAME: Final = "synthetic-demo"
URL_PREFIX: Final = f"synthetic://{SYNTHETIC_SCENE_ID}/"
LOGICAL_KEYS: Final = ("lwir11", "red", "nir08", "qa_pixel", "mtl")
QA_CLOUD: Final = 1 << 3
QA_SHADOW: Final = 1 << 4

# Coeficientes de calibracao SINTETICOS (valores tipicos de ordem de grandeza do Landsat 9).
_MTL_FIELDS: Final[dict[str, float]] = {
    "RADIANCE_MULT_BAND_10": 3.342e-4,
    "RADIANCE_ADD_BAND_10": 0.1,
    "K1_CONSTANT_BAND_10": 774.8853,
    "K2_CONSTANT_BAND_10": 1321.0789,
    "REFLECTANCE_MULT_BAND_4": 2.0e-5,
    "REFLECTANCE_ADD_BAND_4": -0.1,
    "REFLECTANCE_MULT_BAND_5": 2.0e-5,
    "REFLECTANCE_ADD_BAND_5": -0.1,
    "SUN_ELEVATION": 30.0,
}


def synthetic_mtl_text() -> str:
    return json.dumps(
        {
            "LANDSAT_METADATA_FILE": {
                "SYNTHETIC": SYNTHETIC_LABEL,
                "PARAMETERS": {name: str(value) for name, value in _MTL_FIELDS.items()},
            }
        }
    )


def synthetic_scene(area: AreaDefinition, reference_date: date) -> SceneSelection:
    """Cena sintetica `SYNTHETIC-DEMO` com uma grade UTM de 30 m que cobre a area com folga."""
    west, south, east, north = area.bbox
    epsg = crs.utm_epsg_for((west + east) / 2.0, (south + north) / 2.0)
    x0, y0, x1, y1 = crs.transform_bbox(area.bbox, crs.WGS84, f"EPSG:{epsg}")
    pad = GRID_PADDING_PIXELS * PIXEL_SIZE_M
    origin_x = math.floor(x0 / PIXEL_SIZE_M) * PIXEL_SIZE_M - pad
    origin_y = math.ceil(y1 / PIXEL_SIZE_M) * PIXEL_SIZE_M + pad
    cols = math.ceil((x1 + pad - origin_x) / PIXEL_SIZE_M)
    rows = math.ceil((origin_y - (y0 - pad)) / PIXEL_SIZE_M)
    hrefs = {key: SensitiveUrl(f"{URL_PREFIX}{key}") for key in LOGICAL_KEYS}
    initial, fallback = search_windows(reference_date)
    return SceneSelection(
        scene_id=SYNTHETIC_SCENE_ID,
        platform="SYNTHETIC",
        collection=COLLECTION,
        provider=SYNTHETIC_SCENE_ID,
        acquired_at=None,
        cloud_cover=None,
        reference_date=reference_date,
        initial_window=initial,
        fallback_window=fallback,
        selected_window="initial",
        asset_hrefs=hrefs,
        calibration_ref=hrefs["mtl"],
        proj_epsg=epsg,
        proj_shape=(rows, cols),
        proj_transform=(PIXEL_SIZE_M, 0.0, origin_x, 0.0, -PIXEL_SIZE_M, origin_y),
        data_origin=DATA_ORIGIN_SYNTHETIC,
    )


def _gauss(u: np.ndarray, v: np.ndarray, cu: float, cv: float, su: float, sv: float) -> np.ndarray:
    return np.exp(-(((u - cu) / su) ** 2 + ((v - cv) / sv) ** 2))


def _fields(shape: tuple[int, int], c: CalibrationCoefficients) -> dict[str, np.ndarray]:
    """DN sinteticos: nucleo quente, parque (vegetacao), rio (agua) e uma nuvem com sombra."""
    rows, cols = shape
    v, u = np.mgrid[0:rows, 0:cols]
    u = (u + 0.5) / cols
    v = (v + 0.5) / rows
    bt = 296.0 + 9.0 * _gauss(u, v, 0.55, 0.5, 0.2, 0.22) + 0.6 * np.sin(18 * u) * np.cos(14 * v)
    ndvi = np.full(shape, 0.12)
    park = _gauss(u, v, 0.28, 0.72, 0.13, 0.12)
    ndvi = ndvi + 0.55 * park
    bt = bt - 5.0 * park
    river = np.abs(v - (0.22 + 0.25 * u)) < 0.018
    ndvi = np.where(river, -0.25, ndvi)
    bt = np.where(river, bt - 6.0, bt)

    radiance = c.k1_constant_b10 / np.expm1(c.k2_constant_b10 / bt)
    dn10 = np.rint((radiance - c.radiance_add_b10) / c.radiance_mult_b10)
    red = np.full(shape, 0.10)
    nir = red * (1.0 + ndvi) / (1.0 - ndvi)
    sun = math.sin(math.radians(c.sun_elevation_deg))
    dn4 = np.rint((red * sun - c.reflectance_add_b4) / c.reflectance_mult_b4)
    dn5 = np.rint((nir * sun - c.reflectance_add_b5) / c.reflectance_mult_b5)

    qa = np.zeros(shape, dtype=np.uint16)
    cloud = (np.abs(u - 0.82) < 0.07) & (np.abs(v - 0.2) < 0.07)
    shadow = (np.abs(u - 0.9) < 0.05) & (np.abs(v - 0.3) < 0.05) & ~cloud
    qa[cloud] = QA_CLOUD
    qa[shadow] = QA_SHADOW
    return {
        "lwir11": np.clip(dn10, 1, 65534).astype(np.uint16),
        "red": np.clip(dn4, 1, 65534).astype(np.uint16),
        "nir08": np.clip(dn5, 1, 65534).astype(np.uint16),
        "qa_pixel": qa,
    }


class SyntheticRasterReader:
    """Implementa `RasterReaderPort` com dados sinteticos em memoria. Sem rede, sem credencial."""

    synthetic = True

    def __init__(self, scene: SceneSelection) -> None:
        assert scene.proj_shape is not None
        self._shape = scene.proj_shape
        self._coefficients = parse_mtl(synthetic_mtl_text())
        self._cache: dict[str, np.ndarray] = {}

    def fetch_text(self, asset_href: SensitiveUrl) -> str:
        if asset_href.reveal() != f"{URL_PREFIX}mtl":
            raise ToolError("validation", "ativo sintetico desconhecido", server=SERVER_NAME)
        return synthetic_mtl_text()

    def read_window(
        self,
        asset_href: SensitiveUrl,
        window: Mapping[str, int | float],
        bands: Sequence[int],
    ) -> np.ndarray:
        key = asset_href.reveal().removeprefix(URL_PREFIX)
        if key not in LOGICAL_KEYS or key == "mtl":
            raise ToolError(
                "validation", f"ativo sintetico desconhecido: {key}", server=SERVER_NAME
            )
        if key not in self._cache:
            self._cache.update(_fields(self._shape, self._coefficients))
        col, row = int(window["col_off"]), int(window["row_off"])
        width, height = int(window["width"]), int(window["height"])
        rows, cols = self._shape
        if col < 0 or row < 0 or col + width > cols or row + height > rows:
            raise ToolError("validation", "janela fora da grade sintetica", server=SERVER_NAME)
        return self._cache[key][row : row + height, col : col + width][np.newaxis]


LAND_COVER_LABEL: Final = "SINTÉTICO, NÃO É OBSERVAÇÃO REAL"
LAND_COVER_SOURCE: Final = "SYNTHETIC-DEMO"
LAND_COVER_CELL_DEG: Final = 0.004
LAND_COVER_MARGIN_DEG: Final = 0.0002
BUILDING_SIZE_DEG: Final = 0.0012
_LAND_USE_ID_BASE: Final = 9_000_000_000
_BUILDING_ID_BASE: Final = 8_000_000_000
_ID_OFFSET: Final = 50_000
_ID_STRIDE: Final = 100_000
_BLOCK_TAGS: Final[tuple[dict[str, str], ...]] = (
    {"landuse": "residential"},
    {"landuse": "commercial"},
    {"leisure": "park"},
    {"landuse": "industrial"},
    {"natural": "water"},
    {"landuse": "farmland"},
)


class SyntheticVectorSource:
    """Implementa `VectorSourcePort` com blocos e edificacoes sinteticos (BR6.9, ADR-011).

    SINTÉTICO, NÃO É OBSERVAÇÃO REAL. Uma grade fixa de blocos (funcao so das coordenadas, sem
    sorteio): cada bloco devolvido e inteiro e tem identificador estavel, de modo que a saida do
    `LandCoverProvider` nao depende do tamanho das partes. Sem rede.
    """

    data_origin = DATA_ORIGIN_SYNTHETIC
    source_name = LAND_COVER_SOURCE
    reference = f"synthetic://{LAND_COVER_SOURCE}/land-cover"
    source_notes = (LAND_COVER_LABEL,)

    def fetch(
        self, bbox: tuple[float, float, float, float], layer: VectorLayerName, max_features: int
    ) -> FeatureBatch:
        west, south, east, north = bbox
        window = box(west, south, east, north)
        cell = LAND_COVER_CELL_DEG
        features: list[dict[str, Any]] = []
        for i in range(math.floor(west / cell), math.floor(east / cell) + 1):
            for j in range(math.floor(south / cell), math.floor(north / cell) + 1):
                feature = self._feature(i, j, layer)
                if feature is not None and window.intersects(shape(feature["geometry"])):
                    features.append(feature)
        if len(features) > max_features:
            return FeatureBatch((), True)
        return FeatureBatch(tuple(features), False)

    @staticmethod
    def _feature(i: int, j: int, layer: VectorLayerName) -> dict[str, Any] | None:
        cell, margin = LAND_COVER_CELL_DEG, LAND_COVER_MARGIN_DEG
        x0, y0 = i * cell, j * cell
        suffix = (i + _ID_OFFSET) * _ID_STRIDE + (j + _ID_OFFSET)
        if layer == "land_use":
            geometry = box(x0 + margin, y0 + margin, x0 + cell - margin, y0 + cell - margin)
            tags = dict(_BLOCK_TAGS[(i * 3 + j * 5) % len(_BLOCK_TAGS)])
            osm_id = _LAND_USE_ID_BASE + suffix
        else:
            if (i + j) % 2 != 0:
                return None
            size, centre = BUILDING_SIZE_DEG, cell / 2.0
            geometry = box(
                x0 + centre - size / 2,
                y0 + centre - size / 2,
                x0 + centre + size / 2,
                y0 + centre + size / 2,
            )
            tags = {"building": "yes"}
            osm_id = _BUILDING_ID_BASE + suffix
        return {
            "type": "Feature",
            "geometry": dict(mapping(geometry)),
            "properties": {**tags, "osm_type": "way", "osm_id": str(osm_id)},
        }


def build_demo_context(config: AppConfig) -> RunContext:
    """Contexto do modo sintetico: nenhuma porta de rede e nenhuma credencial."""
    return RunContext(
        config={**config.to_mapping(), "demo_synthetic": True},
        timeout_policy=config.timeout_policy,
        retry_policy=config.retry_policy,
    )
