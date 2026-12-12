"""Dados de TESTE (nunca usados em execucao real): item STAC no formato do catalogo real e MTL."""

from __future__ import annotations

import json
from typing import Any

BASE = "https://landsatlook.usgs.gov/data/collection02/level-1/standard/oli-tirs/2026/034/032"

REAL_ASSET_KEYS = [
    "thumbnail",
    "reduced_resolution_browse",
    "index",
    "MTL.json",
    "coastal",
    "blue",
    "green",
    "red",
    "nir08",
    "swir16",
    "swir22",
    "pan",
    "cirrus",
    "lwir11",
    "lwir12",
    "qa_pixel",
    "qa_radsat",
]

REAL_MTL_FIELDS = {
    "LEVEL1_RADIOMETRIC_RESCALING": {
        "RADIANCE_MULT_BAND_10": "3.3420E-04",
        "RADIANCE_ADD_BAND_10": "0.10000",
        "REFLECTANCE_MULT_BAND_4": "2.0000E-05",
        "REFLECTANCE_ADD_BAND_4": "-0.100000",
        "REFLECTANCE_MULT_BAND_5": "2.0000E-05",
        "REFLECTANCE_ADD_BAND_5": "-0.100000",
    },
    "LEVEL1_THERMAL_CONSTANTS": {
        "K1_CONSTANT_BAND_10": "774.8853",
        "K2_CONSTANT_BAND_10": "1321.0789",
    },
    "IMAGE_ATTRIBUTES": {"SUN_ELEVATION": "25.59819699"},
}


def make_item(
    scene_id: str = "LC09_L1TP_034032_20261202_20261202_02_T1",
    *,
    platform: str = "LANDSAT_9",
    cloud: float | None = 10.0,
    when: str = "2026-12-02T17:43:39.462777Z",
    asset_keys: list[str] | None = None,
    geometry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    keys = REAL_ASSET_KEYS if asset_keys is None else asset_keys
    props: dict[str, Any] = {
        "datetime": when,
        "platform": platform,
        "proj:epsg": 32613,
        "proj:shape": [7901, 7791],
        "proj:transform": [30, 0, 314985, 0, -30, 4583115],
    }
    if cloud is not None:
        props["eo:cloud_cover"] = cloud
    return {
        "id": scene_id,
        "datetime": when,
        "bbox": [-107.1, 39.2, -104.4, 41.4],
        "geometry": geometry,
        "properties": props,
        "assets": {
            k: {"href": f"{BASE}/{scene_id}/{scene_id}_{k}.TIF", "type": "image/tiff"} for k in keys
        },
    }


def mtl_json(**overrides: Any) -> str:
    sections = json.loads(json.dumps(REAL_MTL_FIELDS))
    for name, value in overrides.items():
        for section in sections.values():
            if name in section:
                if value is None:
                    del section[name]
                else:
                    section[name] = value
    return json.dumps({"LANDSAT_METADATA_FILE": sections})
