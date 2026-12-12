"""Teste de integracao com o OpenStreetMap real (AC4.1.1, ADR-004, ADR-011). EXECUCAO ADIADA.

Marcador `integration`: fora da suite padrao e da CI. Sem a opcao explicita `UHI_RUN_REAL_OSM=1` o
teste e PULADO com o motivo; nunca e dado como aprovado sem rodar. Com a opcao ele faz chamadas
reais ao `geo-vector` (ou a Overpass, com `UHI_REAL_OSM_BACKEND=overpass`) sobre uma area pequena.
A execucao real fica para a etapa final de testes de integracao e confirma os valores provisorios de
tamanho de parte, limite de feicoes e profundidade (ADR-004).

Comando (com a opcao de execucao real):
`UHI_RUN_REAL_OSM=1 .venv/bin/python -m pytest tests/integration/test_real_osm.py -m integration`
"""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

import pytest

from urban_heat_island.aoi import resolve_area
from urban_heat_island.config import load_config
from urban_heat_island.context import RunContext
from urban_heat_island.crs import utm_epsg_for
from urban_heat_island.wiring import build_land_cover_provider

pytestmark = pytest.mark.integration

OPT_IN = "UHI_RUN_REAL_OSM"
SKIP_REASON = (
    f"{OPT_IN}=1 ausente: o teste de integracao com o OpenStreetMap real esta ADIADO "
    "(ADR-011). Nao foi executado."
)


@pytest.fixture(scope="module")
def opted_in() -> None:
    if os.environ.get(OPT_IN) != "1":
        pytest.skip(SKIP_REASON)


def test_real_osm_layer_for_a_small_area_is_complete_and_in_the_target_crs(opted_in):
    config_path = os.environ.get("UHI_CONFIG")
    config = load_config(
        {"bbox": [-105.00, 39.74, -104.98, 39.76]},
        Path(config_path) if config_path else None,
    )
    if os.environ.get("UHI_REAL_OSM_BACKEND", "mcp") == "overpass":
        config = replace(config, vector_backend="overpass")
    area = resolve_area(config)
    west, south, east, north = area.bbox
    target_crs = f"EPSG:{utm_epsg_for((west + east) / 2.0, (south + north) / 2.0)}"
    context = RunContext(
        config=config.to_mapping(),
        timeout_policy=config.timeout_policy,
        retry_policy=config.retry_policy,
    )
    layer = build_land_cover_provider(config).load(area, target_crs, context)
    assert layer.completeness_status == "complete" and layer.data_origin == "real"
    assert layer.tile_log, "o registro de partes deve existir"
    assert len(layer.land_use_polygons["features"]) + len(layer.building_footprints["features"]) > 0
    first = (layer.land_use_polygons["features"] or layer.building_footprints["features"])[0]
    assert first["geometry"]["coordinates"], "geometria no CRS de destino (metros)"
    assert context.record.provenance_entries[0].source_kind == "openstreetmap"
