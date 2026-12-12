"""Testes da porta vetorial, dos adaptadores geo-vector e Overpass, da configuracao e da ligacao.

Sem rede: respostas de exemplo em `tests/fixtures/osm/` e `httpx.MockTransport`. A validacao real
esta adiada (ADR-011).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import httpx
import pytest

from urban_heat_island.adapters.overpass_direct import (
    OverpassDirectSource,
    build_query,
    element_to_feature,
)
from urban_heat_island.adapters.vector_mcp import (
    LAYER_FILTERS,
    VectorMcpSource,
    is_limit_refusal,
    normalize_feature,
)
from urban_heat_island.config import DEFAULT_OVERPASS_URL, LandCoverSettings, load_config
from urban_heat_island.demo_synthetic import SyntheticVectorSource
from urban_heat_island.errors import PipelineStageError, ToolError
from urban_heat_island.land_cover import LandCoverProvider
from urban_heat_island.wiring import (
    build_demo_land_cover_provider,
    build_land_cover_provider,
    build_vector_source,
)

FIXTURES = Path(__file__).parent / "fixtures" / "osm"
BBOX = (-105.0, 39.74, -104.96, 39.78)


def fixture(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class FakeTools:
    """ToolPort falso: devolve uma resposta fixa ou levanta o erro dado."""

    def __init__(self, result: Mapping[str, Any] | ToolError) -> None:
        self.result = result
        self.calls: list[tuple[str, str, Mapping[str, object]]] = []

    def call(self, server: str, tool: str, arguments: Mapping[str, object]) -> Mapping[str, Any]:
        self.calls.append((server, tool, arguments))
        if isinstance(self.result, ToolError):
            raise self.result
        return self.result


# --- geo-vector -------------------------------------------------------------------------


def test_geo_vector_success_normalizes_ids_and_sends_arguments():
    tools = FakeTools(fixture("geo_vector_land_use.json"))
    batch = VectorMcpSource(tools).fetch(BBOX, "land_use", 2000)
    assert not batch.limit_exceeded and len(batch.features) == 5
    assert tools.calls == [
        (
            "geo-vector",
            "vector_features",
            {"bbox": list(BBOX), "layers": LAYER_FILTERS["land_use"], "max_features": 2000},
        )
    ]
    by_class = {
        f["properties"].get("landuse") or f["properties"].get("leisure"): f for f in batch.features
    }
    assert by_class["residential"]["properties"]["osm_id"] == "101"  # inteiro vira texto
    relation = next(f for f in batch.features if f["properties"].get("natural") == "water")
    assert (relation["properties"]["osm_type"], relation["properties"]["osm_id"]) == (
        "relation",
        "55",
    )


def test_geo_vector_feature_without_osm_id_keeps_no_identity():
    batch = VectorMcpSource(FakeTools(fixture("geo_vector_land_use.json"))).fetch(
        BBOX, "land_use", 2000
    )
    industrial = next(f for f in batch.features if f["properties"].get("landuse") == "industrial")
    assert "osm_id" not in industrial["properties"] and "osm_type" not in industrial["properties"]


def test_geo_vector_limit_refusal_becomes_limit_exceeded():
    message = fixture("geo_vector_limit_refusal.json")["message"]
    tools = FakeTools(ToolError("validation", message, server="geo-vector", tool="vector_features"))
    batch = VectorMcpSource(tools).fetch(BBOX, "building", 2000)
    assert batch.limit_exceeded and batch.features == ()


def test_geo_vector_other_validation_error_is_not_a_limit():
    error = ToolError("validation", "bbox area 9000 km2 exceeds max_area_km2", server="geo-vector")
    with pytest.raises(ToolError) as info:
        VectorMcpSource(FakeTools(error)).fetch(BBOX, "land_use", 2000)
    assert info.value is error


def test_geo_vector_server_error_is_reraised_retryable():
    error = ToolError("upstream", "HTTP 503", server="geo-vector")
    with pytest.raises(ToolError) as info:
        VectorMcpSource(FakeTools(error)).fetch(BBOX, "land_use", 2000)
    assert info.value.retryable


@pytest.mark.parametrize(
    "payload",
    [{"count": 3}, {"features": "nao e lista"}, {"features": [42]}],
    ids=["sem-features", "features-invalido", "item-invalido"],
)
def test_geo_vector_invalid_response_is_unavailable(payload):
    with pytest.raises(ToolError) as info:
        VectorMcpSource(FakeTools(payload)).fetch(BBOX, "land_use", 10)
    assert info.value.category == "unavailable"


def test_geo_vector_accepts_nested_feature_collection():
    nested = {"feature_collection": {"features": fixture("geo_vector_buildings.json")["features"]}}
    batch = VectorMcpSource(FakeTools(nested)).fetch(BBOX, "building", 10)
    assert [f["properties"]["osm_id"] for f in batch.features] == ["201", "202"]


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("request matches more than max_features features", True),
        ("too many features, use a narrower bbox", True),
        ("bbox area exceeds max_area_km2 for features", False),
        ("malformed bbox", False),
    ],
)
def test_limit_refusal_detection(message, expected):
    assert is_limit_refusal(message) is expected


def test_normalize_feature_parses_prefixed_id():
    out = normalize_feature({"id": "way/9", "geometry": None, "properties": {}})
    assert out["properties"] == {"osm_type": "way", "osm_id": "9"}


# --- Overpass ---------------------------------------------------------------------------


def overpass(handler) -> OverpassDirectSource:
    return OverpassDirectSource(
        "https://overpass.example/api/interpreter",
        timeout_seconds=30,
        transport=httpx.MockTransport(handler),
    )


def test_overpass_success_builds_polygons_lines_and_holes():
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = request.content.decode()
        seen["agent"] = request.headers["user-agent"]
        return httpx.Response(200, json=fixture("overpass_land_use.json"))

    batch = overpass(handler).fetch(BBOX, "land_use", 2000)
    assert not batch.limit_exceeded and len(batch.features) == 3
    way, line, relation = batch.features
    assert way["geometry"]["type"] == "Polygon" and way["properties"]["osm_id"] == "301"
    assert line["geometry"]["type"] == "LineString"
    assert (
        relation["geometry"]["type"] == "Polygon" and len(relation["geometry"]["coordinates"]) == 2
    )
    assert relation["properties"]["osm_type"] == "relation"
    assert "urban-heat-island-analyzer" in seen["agent"]
    assert "out+geom+2001" in seen["body"] or "out%20geom%202001" in seen["body"]


def test_overpass_query_uses_south_west_north_east_order():
    query = build_query(BBOX, "building", 100, 30.0)
    assert "(39.74,-105.0,39.78,-104.96)" in query
    assert 'way["building"]' in query and "landuse" not in query
    assert "[timeout:30]" in query and "out geom 101;" in query


def test_overpass_more_elements_than_limit_is_limit_exceeded():
    elements = fixture("overpass_land_use.json")
    batch = overpass(lambda request: httpx.Response(200, json=elements)).fetch(BBOX, "land_use", 2)
    assert batch.limit_exceeded and batch.features == ()


@pytest.mark.parametrize(
    ("status", "category", "retryable"),
    [(504, "upstream", True), (429, "upstream", True), (400, "validation", False)],
)
def test_overpass_http_errors_are_classified(status, category, retryable):
    source = overpass(lambda request: httpx.Response(status))
    with pytest.raises(ToolError) as info:
        source.fetch(BBOX, "land_use", 10)
    assert info.value.category == category and info.value.retryable is retryable
    assert info.value.http_status == status


def test_overpass_runtime_error_remark_is_upstream_not_limit():
    body = fixture("overpass_runtime_error.json")
    with pytest.raises(ToolError) as info:
        overpass(lambda request: httpx.Response(200, json=body)).fetch(BBOX, "land_use", 10)
    assert info.value.category == "upstream"


def test_overpass_connection_failure_is_network_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("recusada")

    with pytest.raises(ToolError) as info:
        overpass(handler).fetch(BBOX, "land_use", 10)
    assert info.value.category == "network"


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, content=b"<html>nao e json</html>"),
        httpx.Response(200, json=[1, 2]),
        httpx.Response(200, json={"version": 0.6}),
    ],
    ids=["nao-json", "nao-objeto", "sem-elements"],
)
def test_overpass_invalid_responses_are_unavailable(response):
    with pytest.raises(ToolError) as info:
        overpass(lambda request: response).fetch(BBOX, "land_use", 10)
    assert info.value.category == "unavailable"


def test_overpass_incomplete_relation_has_no_geometry_and_bad_element_fails():
    incomplete = element_to_feature({"type": "relation", "id": 5, "members": [], "tags": {}})
    assert incomplete["geometry"] is None
    with pytest.raises(ToolError):
        element_to_feature({"type": "node", "id": 1})
    with pytest.raises(ToolError):
        element_to_feature({"type": "way", "id": 1, "geometry": [{"lat": "x", "lon": 1}]})


# --- configuracao e ligacao -------------------------------------------------------------


def test_land_cover_config_defaults_and_toml_overrides(tmp_path):
    defaults = load_config({}, mcp_config_paths=[])
    assert defaults.vector_backend == "mcp" and defaults.overpass_url == DEFAULT_OVERPASS_URL
    assert defaults.land_cover == LandCoverSettings(0.01, 2000, 4, 2000)
    toml = tmp_path / "config.toml"
    toml.write_text(
        '[backend]\nvector = "overpass"\noverpass_url = "https://o.example/api"\n'
        "[land_cover]\ntile_size_deg = 0.02\nmax_features = 500\n"
        "max_subdivision_depth = 2\nmax_requests_per_layer = 50\n",
        encoding="utf-8",
    )
    cfg = load_config({}, toml, mcp_config_paths=[])
    assert cfg.vector_backend == "overpass" and cfg.overpass_url == "https://o.example/api"
    assert cfg.land_cover == LandCoverSettings(0.02, 500, 2, 50)
    mapping = cfg.to_mapping()
    assert mapping["vector_backend"] == "overpass" and mapping["max_requests_per_layer"] == 50


@pytest.mark.parametrize(
    "toml_text",
    [
        '[backend]\nvector = "outro"\n',
        "[land_cover]\ntile_size_deg = 0\n",
        "[land_cover]\nmax_features = 0\n",
        "[land_cover]\nmax_subdivision_depth = -1\n",
        "[land_cover]\nmax_requests_per_layer = 0\n",
        '[land_cover]\nmax_features = "muitas"\n',
        "[land_cover]\nsegredo = 1\n",
    ],
)
def test_invalid_land_cover_config_is_rejected(tmp_path, toml_text):
    toml = tmp_path / "config.toml"
    toml.write_text(toml_text, encoding="utf-8")
    with pytest.raises(PipelineStageError) as info:
        load_config({}, toml, mcp_config_paths=[])
    assert info.value.stage == "config" and info.value.category == "validation"


def test_wiring_selects_the_vector_source_and_providers(tmp_path):
    default = load_config({}, mcp_config_paths=[])
    assert isinstance(build_vector_source(default), VectorMcpSource)
    toml = tmp_path / "config.toml"
    toml.write_text('[backend]\nvector = "overpass"\n', encoding="utf-8")
    overpass_cfg = load_config({}, toml, mcp_config_paths=[])
    source = build_vector_source(overpass_cfg)
    assert isinstance(source, OverpassDirectSource) and source.reference == DEFAULT_OVERPASS_URL
    assert isinstance(build_land_cover_provider(default), LandCoverProvider)
    demo = build_demo_land_cover_provider(default)
    assert isinstance(demo, LandCoverProvider)
    assert isinstance(SyntheticVectorSource(), SyntheticVectorSource)


def test_unconfigured_geo_vector_server_fails_in_the_land_cover_stage():
    config = load_config({}, mcp_config_paths=[])
    with pytest.raises(PipelineStageError) as info:
        build_vector_source(config).fetch(BBOX, "land_use", 10)
    assert info.value.stage == "land-cover" and info.value.category == "validation"
    assert "overpass" in info.value.remediation
