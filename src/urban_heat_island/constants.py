"""Constantes nomeadas de U1. A tabela de chaves de ativos e confirmada pela sonda (BR3.12)."""

from __future__ import annotations

from typing import Final

COLLECTION: Final = "landsat-c2l1"
PLATFORMS: Final = ("LANDSAT_8", "LANDSAT_9")
CLOUD_COVER_PROPERTY: Final = "eo:cloud_cover"
CLOUD_COVER_LIMIT: Final = 20.0
PLATFORM_PROPERTY: Final = "platform"

# Chaves logicas -> chaves reais dos ativos no catalogo STAC do LandsatLook.
# Confirmado contra o catalogo real: o MTL em JSON e o ativo "MTL.json" (nao "mtl").
ASSET_KEYS: Final[dict[str, str]] = {
    "lwir11": "lwir11",
    "red": "red",
    "nir08": "nir08",
    "qa_pixel": "qa_pixel",
    "mtl": "MTL.json",
}

PROVIDER: Final = "USGS LandsatLook"
INITIAL_WINDOW_DAYS: Final = 16
FALLBACK_WINDOW_DAYS: Final = 30
STAC_SEARCH_LIMIT: Final = 100
PROBE_WINDOW_SIZE: Final = 16

# Modo de demonstracao sintetica (BR5.9, ADR-011): rotulo obrigatorio em toda saida sintetica.
SYNTHETIC_LABEL: Final = "SINTÉTICO, NÃO É OBSERVAÇÃO DE SATÉLITE"
SYNTHETIC_SCENE_ID: Final = "SYNTHETIC-DEMO"
DATA_ORIGIN_REAL: Final = "real"
DATA_ORIGIN_SYNTHETIC: Final = "synthetic"

# Bandas do raster: cada ativo e um GeoTIFF de uma banda (indice 1 no rasterio).
SINGLE_BAND: Final = 1

# Coeficientes do MTL (BR3.12). Chaves dentro de LANDSAT_METADATA_FILE.
MTL_REQUIRED_FIELDS: Final = (
    "RADIANCE_MULT_BAND_10",
    "RADIANCE_ADD_BAND_10",
    "K1_CONSTANT_BAND_10",
    "K2_CONSTANT_BAND_10",
    "REFLECTANCE_MULT_BAND_4",
    "REFLECTANCE_ADD_BAND_4",
    "REFLECTANCE_MULT_BAND_5",
    "REFLECTANCE_ADD_BAND_5",
    "SUN_ELEVATION",
)
