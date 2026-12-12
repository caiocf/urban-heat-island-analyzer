"""Testes do LandCoverProvider (BR6.1 a BR6.9) e do modo sintetico de U2. Sem rede.

As fontes sao falsas (respostas montadas no teste ou em `tests/fixtures/osm/`); a validacao real
esta adiada (ADR-011).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from shapely.geometry import box, mapping, shape
from shapely.geometry.base import BaseGeometry

from urban_heat_island import crs
from urban_heat_island.adapters.overpass_direct import OverpassDirectSource
from urban_heat_island.adapters.vector_mcp import VectorMcpSource
from urban_heat_island.aoi import area_from_bbox, area_from_geojson
from urban_heat_island.config import LandCoverSettings
from urban_heat_island.context import RunContext
from urban_heat_island.demo_synthetic import (
    LAND_COVER_LABEL,
    LAND_COVER_SOURCE,
    SyntheticVectorSource,
)
from urban_heat_island.errors import PipelineStageError, ToolError
from urban_heat_island.land_cover import LandCoverProvider, classify, root_tiles
from urban_heat_island.ports import FeatureBatch, VectorLayerName
from urban_heat_island.resilience import RetryPolicy

FIXTURES = Path(__file__).parent / "fixtures" / "osm"
FIXED_NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
WGS = "EPSG:4326"
UTM = "EPSG:32613"
AREA = area_from_bbox([-105.00, 39.74, -104.96, 39.78])
EMPTY = FeatureBatch((), False)


class FakeSource:
    """VectorSourcePort falso: o comportamento vem de `handler(bbox, layer)`."""

    data_origin = "real"
    source_name = "fake-vector"
    reference = "fake://vector"
    source_notes = ("nota de teste",)

    def __init__(self, handler: Callable[[tuple[float, ...], str], FeatureBatch]) -> None:
        self.handler = handler
        self.calls: list[tuple[tuple[float, ...], str]] = []

    def fetch(
        self, bbox: tuple[float, float, float, float], layer: VectorLayerName, max_features: int
    ) -> FeatureBatch:
        self.calls.append((bbox, layer))
        return self.handler(bbox, layer)


def gfeature(
    osm_id: int | None, geometry: BaseGeometry | Mapping[str, Any] | None, **tags: str
) -> dict[str, Any]:
    props: dict[str, Any] = dict(tags)
    if osm_id is not None:
        props.update(osm_type="way", osm_id=str(osm_id))
    geo = mapping(geometry) if isinstance(geometry, BaseGeometry) else geometry
    return {"type": "Feature", "geometry": geo, "properties": props}


def batch(*features: dict[str, Any]) -> FeatureBatch:
    return FeatureBatch(tuple(features), False)


def context(demo: bool = False) -> RunContext:
    return RunContext(
        config={"demo_synthetic": True} if demo else {},
        retry_policy=RetryPolicy(2, 0.0, 1.0, 0.0),
        now=lambda: FIXED_NOW,
    )


def provider(source: Any, **settings: Any) -> LandCoverProvider:
    values = {"tile_size_deg": 0.04, **settings}
    return LandCoverProvider(source, LandCoverSettings(**values), sleep=lambda _s: None)


def only_land_use(features: Callable[[], list[dict[str, Any]]]):
    def handler(bbox, layer):
        return batch(*features()) if layer == "land_use" else EMPTY

    return handler


def load(source: Any, ctx: RunContext | None = None, crs_name: str = WGS, **settings: Any):
    ctx = ctx or context()
    return provider(source, **settings).load(AREA, crs_name, ctx), ctx


def classes(collection: Mapping[str, Any]) -> list[str]:
    return [f["properties"]["land_cover_class"] for f in collection["features"]]


# --- partes e subdivisao (BR6.2) ------------------------------------------------------------


def test_root_tiles_cover_the_bbox_and_skip_tiles_outside_the_area():
    full = root_tiles(AREA, 0.01)
    assert len(full) == 16 and len({t.tile_id for t in full}) == 16
    assert min(t.bbox[0] for t in full) == pytest.approx(-105.0)
    assert max(t.bbox[2] for t in full) == pytest.approx(-104.96)
    corner = {
        "type": "Polygon",
        "coordinates": [
            [
                [-105.0, 39.74],
                [-104.96, 39.74],
                [-104.96, 39.75],
                [-104.99, 39.75],
                [-104.99, 39.78],
                [-105.0, 39.78],
                [-105.0, 39.74],
            ]
        ],
    }
    ids = {t.tile_id for t in root_tiles(area_from_geojson(corner), 0.01)}
    assert "t0-3" in ids and "t3-3" not in ids and len(ids) < 16


def test_limit_exceeded_subdivides_into_four_and_logs_every_tile():
    def handler(bbox, layer):
        return FeatureBatch((), (bbox[2] - bbox[0]) > 0.015)

    source = FakeSource(handler)
    layer, ctx = load(source)
    statuses = [r.status for r in layer.tile_log]
    assert statuses.count("subdivided") == 10 and statuses.count("complete") == 32
    assert len(source.calls) == 42 and layer.completeness_status == "complete"
    ids = {r.tile_id for r in layer.tile_log}
    assert {"t0-0", "t0-0.0", "t0-0.0.3"} <= ids
    assert ctx.record.counts["land_cover_tiles_subdivided"] == 10
    assert ctx.record.counts["land_cover_tiles_requested"] == 42


def test_limit_at_max_depth_fails_and_never_returns_a_truncated_layer():
    source = FakeSource(lambda bbox, layer: FeatureBatch((), True))
    with pytest.raises(PipelineStageError) as info:
        load(source, max_subdivision_depth=1)
    error = info.value
    assert error.stage == "land-cover" and error.category == "data_unavailable"
    failed = json.loads(error.detail["failed_tile"])
    assert failed["tile_id"] == "t0-0.0" and failed["layer"] == "land_use"
    log = json.loads(error.detail["tile_log"])
    assert log[0] == {"tile_id": "t0-0", "layer": "land_use", "count": 0, "status": "subdivided"}
    assert "max_subdivision_depth" in error.message or "profundidade" in error.message


def test_request_ceiling_fails_naming_the_ceiling_and_suggesting_overpass():
    source = FakeSource(lambda bbox, layer: EMPTY)
    with pytest.raises(PipelineStageError) as info:
        load(source, tile_size_deg=0.01, max_requests_per_layer=3)
    assert len(source.calls) == 3
    assert "max_requests_per_layer" in info.value.message
    assert "overpass" in info.value.remediation
    assert info.value.category == "data_unavailable"


# --- juncao e deduplicacao (BR6.3) ------------------------------------------------------------


def test_feature_split_across_tiles_is_united_into_one_whole_feature():
    border = box(-104.985, 39.75, -104.975, 39.76)  # cruza a divisa de partes em -104.98

    def handler(bbox, layer):
        piece = box(*bbox).intersection(border)
        if layer != "land_use" or piece.is_empty or piece.area == 0:
            return EMPTY
        return batch(gfeature(900, piece, landuse="residential"))

    source = FakeSource(handler)
    layer, _ = load(source, tile_size_deg=0.02)
    features = layer.land_use_polygons["features"]
    assert len(features) == 1
    assert shape(features[0]["geometry"]).area == pytest.approx(border.area, rel=1e-9)
    assert shape(features[0]["geometry"]).geom_type == "Polygon"
    assert sum(1 for _, name in source.calls if name == "land_use") == 4


def test_deduplication_by_osm_id_and_by_geometry_hash():
    shared = box(-104.99, 39.75, -104.98, 39.76)
    no_id = box(-104.97, 39.75, -104.96, 39.76)
    only_first = box(-104.99, 39.77, -104.98, 39.78)

    def handler(bbox, layer):
        if layer != "land_use":
            return EMPTY
        found = [gfeature(5, shared, landuse="commercial"), gfeature(None, no_id, landuse="grass")]
        if bbox[0] == pytest.approx(-105.0) and bbox[1] == pytest.approx(39.74):
            found.append(gfeature(None, only_first, landuse="grass"))
        return batch(*found)

    layer, _ = load(FakeSource(handler), tile_size_deg=0.01)
    features = layer.land_use_polygons["features"]
    assert len(features) == 3
    by_id = [(f["properties"]["osm_type"], f["properties"]["osm_id"]) for f in features]
    assert by_id.count(("way", "5")) == 1 and by_id.count((None, None)) == 2


def test_output_is_deterministic_and_ordered_by_osm_identity():
    a = gfeature(10, box(-104.99, 39.75, -104.98, 39.76), landuse="residential")
    b = gfeature(2, box(-104.97, 39.75, -104.96, 39.76), landuse="industrial")

    def run(order: list[dict[str, Any]]):
        layer, _ = load(FakeSource(only_land_use(lambda: order)))
        return layer

    first, second = run([a, b]), run([b, a])
    assert json.dumps(first.land_use_polygons, sort_keys=True) == json.dumps(
        second.land_use_polygons, sort_keys=True
    )
    assert [f["properties"]["osm_id"] for f in first.land_use_polygons["features"]] == ["2", "10"]
    assert first.layer_id == second.layer_id


# --- classificacao (BR6.5) -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ({"building": "yes"}, "building"),
        ({"building": "no", "landuse": "residential"}, "residential"),
        ({"landuse": "residential"}, "residential"),
        ({"landuse": "commercial"}, "commercial"),
        ({"landuse": "retail"}, "commercial"),
        ({"landuse": "industrial"}, "industrial"),
        ({"landuse": "grass"}, "vegetation"),
        ({"landuse": "meadow"}, "vegetation"),
        ({"landuse": "forest"}, "vegetation"),
        ({"leisure": "park"}, "vegetation"),
        ({"leisure": "garden"}, "vegetation"),
        ({"natural": "wood"}, "vegetation"),
        ({"natural": "scrub"}, "vegetation"),
        ({"natural": "grassland"}, "vegetation"),
        ({"natural": "water"}, "water"),
        ({"landuse": "reservoir"}, "water"),
        ({"landuse": "farmland"}, "agriculture"),
        ({"landuse": "farmyard"}, "agriculture"),
        ({"landuse": "cemetery"}, "other"),
        ({"amenity": "school"}, "other"),
        ({}, "other"),
        ({"tags": {"landuse": "residential"}}, "residential"),
        ({"landuse": "residential", "natural": "water"}, "residential"),
    ],
)
def test_classification_follows_the_rule_table_in_order(tags, expected):
    assert classify(tags) == expected


def test_building_layer_is_always_building_and_building_tag_wins_in_land_use():
    def handler(bbox, layer):
        if layer == "land_use":
            return batch(
                gfeature(1, box(-104.99, 39.75, -104.98, 39.76), landuse="residential"),
                gfeature(
                    2, box(-104.97, 39.75, -104.96, 39.76), building="school", amenity="school"
                ),
            )
        return batch(gfeature(3, box(-104.99, 39.77, -104.98, 39.78), building="house"))

    layer, ctx = load(FakeSource(handler))
    assert classes(layer.land_use_polygons) == ["residential", "building"]
    assert classes(layer.building_footprints) == ["building"]
    assert "unclassified" not in classes(layer.land_use_polygons)
    assert ctx.record.counts["land_cover_land_use_features"] == 2
    assert ctx.record.counts["land_cover_building_features"] == 1


# --- geometrias (BR6.6) ----------------------------------------------------------------------


def test_invalid_geometries_are_repaired_or_counted_never_silent():
    bowtie = {
        "type": "Polygon",
        "coordinates": [
            [
                [-104.99, 39.75],
                [-104.98, 39.76],
                [-104.98, 39.75],
                [-104.99, 39.76],
                [-104.99, 39.75],
            ]
        ],
    }
    collinear = {
        "type": "Polygon",
        "coordinates": [[[-104.99, 39.75], [-104.98, 39.75], [-104.97, 39.75], [-104.99, 39.75]]],
    }
    features = [
        gfeature(1, bowtie, landuse="residential"),
        gfeature(2, {"type": "Bogus", "coordinates": []}, landuse="residential"),
        gfeature(3, None, landuse="residential"),
        gfeature(4, {"type": "Polygon", "coordinates": []}, landuse="residential"),
        gfeature(5, collinear, landuse="residential"),
    ]
    layer, ctx = load(FakeSource(only_land_use(lambda: features)))
    kept = layer.land_use_polygons["features"]
    assert [f["properties"]["osm_id"] for f in kept] == ["1"]
    assert shape(kept[0]["geometry"]).is_valid and not shape(kept[0]["geometry"]).is_empty
    assert ctx.record.counts["land_cover_invalid"] == 4


def test_points_and_lines_are_dropped_and_counted_but_multipolygons_are_kept():
    multi = box(-104.99, 39.75, -104.98, 39.76).union(box(-104.97, 39.75, -104.96, 39.76))
    features = [
        gfeature(1, {"type": "Point", "coordinates": [-104.98, 39.76]}, amenity="cafe"),
        gfeature(2, {"type": "LineString", "coordinates": [[-104.99, 39.75], [-104.98, 39.76]]}),
        gfeature(
            3,
            {
                "type": "GeometryCollection",
                "geometries": [{"type": "Point", "coordinates": [-104.98, 39.76]}],
            },
        ),
        gfeature(4, multi, landuse="commercial"),
    ]
    layer, ctx = load(FakeSource(only_land_use(lambda: features)))
    assert ctx.record.counts["land_cover_non_polygon_dropped"] == 3
    kept = layer.land_use_polygons["features"]
    assert [f["properties"]["osm_id"] for f in kept] == ["4"]
    assert kept[0]["geometry"]["type"] == "MultiPolygon"


def test_features_are_clipped_to_the_area_and_outside_ones_are_counted():
    half_out = box(-105.01, 39.75, -104.99, 39.76)
    outside = box(-105.50, 39.75, -105.40, 39.76)
    features = [
        gfeature(1, half_out, landuse="residential"),
        gfeature(2, outside, landuse="residential"),
    ]
    layer, ctx = load(FakeSource(only_land_use(lambda: features)))
    kept = layer.land_use_polygons["features"]
    assert len(kept) == 1 and ctx.record.counts["land_cover_clipped_out"] == 1
    clipped = shape(kept[0]["geometry"])
    assert clipped.bounds[0] == pytest.approx(-105.0) and clipped.bounds[2] == pytest.approx(
        -104.99
    )
    assert AREA.shape().buffer(1e-9).contains(clipped)


def test_geometries_are_reprojected_to_the_target_crs_and_metadata_is_filled():
    inside = box(-104.99, 39.75, -104.98, 39.76)
    layer, ctx = load(
        FakeSource(only_land_use(lambda: [gfeature(1, inside, landuse="residential")])),
        crs_name=UTM,
    )
    x, y, _, _ = shape(layer.land_use_polygons["features"][0]["geometry"]).bounds
    corners = [
        crs.transform_point(lon, lat, WGS, UTM)
        for lon in (-104.99, -104.98)
        for lat in (39.75, 39.76)
    ]
    assert x == pytest.approx(min(c[0] for c in corners), abs=1e-3)
    assert y == pytest.approx(min(c[1] for c in corners), abs=1e-3)
    assert 100_000 < x < 900_000 and y > 4_000_000  # metros, nao graus
    assert len(layer.layer_id) == 12 and layer.reference == AREA.area_id
    assert layer.completeness_status == "complete" and layer.data_origin == "real"
    assert layer.extracted_at == FIXED_NOW and layer.source_notes == ("nota de teste",)
    assert layer.query["source"] == "fake-vector" and layer.query["layers"] == "land_use,building"
    assert "token" not in " ".join(layer.query)


def test_empty_layer_is_valid_and_complete():
    layer, ctx = load(FakeSource(lambda bbox, name: EMPTY))
    assert layer.land_use_polygons["features"] == [] and layer.building_footprints["features"] == []
    assert layer.completeness_status == "complete"
    assert {r.status for r in layer.tile_log} == {"complete"} and len(layer.tile_log) == 2
    assert ctx.record.counts["land_cover_invalid"] == 0


def test_invalid_target_crs_is_a_validation_error():
    with pytest.raises(PipelineStageError) as info:
        load(FakeSource(lambda bbox, name: EMPTY), crs_name="EPSG:99999999")
    assert info.value.stage == "land-cover" and info.value.category == "validation"


# --- fonte indisponivel (BR6.8) e procedencia (BR6.7) -----------------------------------------


def test_unavailable_source_fails_after_retries_naming_the_source_and_the_tile():
    def handler(bbox, layer):
        raise ToolError("upstream", "HTTP 503: Service Unavailable", server="fake-vector")

    source = FakeSource(handler)
    with pytest.raises(PipelineStageError) as info:
        load(source)
    error = info.value
    assert len(source.calls) == 2  # duas tentativas pela politica de U1
    assert error.stage == "land-cover" and error.category == "source_unavailable"
    assert "fake-vector" in error.message and "overpass" in error.remediation
    assert json.loads(error.detail["failed_tile"])["tile_id"] == "t0-0"
    other = FakeSource(handler)
    other.source_name = "overpass"
    with pytest.raises(PipelineStageError) as info:
        load(other)
    assert "geo-vector" in info.value.remediation


def test_provenance_counts_and_step_timing_are_recorded():
    features = [
        gfeature(1, box(-104.99, 39.75, -104.98, 39.76), landuse="residential"),
        gfeature(2, {"type": "Point", "coordinates": [-104.98, 39.76]}, amenity="cafe"),
    ]
    layer, ctx = load(FakeSource(only_land_use(lambda: features)))
    (entry,) = ctx.record.provenance_entries
    assert entry.source_kind == "openstreetmap" and entry.step == "land-cover"
    assert entry.source_name == "fake-vector" and entry.retrieved_at == FIXED_NOW
    assert entry.details["land_use_features"] == "1" and entry.details["non_polygon_dropped"] == "1"
    assert entry.details["tile_size_deg"] == "0.04" and entry.details["data_origin"] == "real"
    assert json.loads(entry.details["tile_feature_counts"]) == {
        "land_use:t0-0": 2,
        "building:t0-0": 0,
    }
    assert "land-cover" in ctx.record.step_timings
    assert layer.tile_log[0].feature_count == 2


# --- modo sintetico (BR6.9) ------------------------------------------------------------------


class CountingSynthetic(SyntheticVectorSource):
    def __init__(self) -> None:
        self.calls = 0

    def fetch(self, bbox, layer, max_features):
        self.calls += 1
        return super().fetch(bbox, layer, max_features)


def test_real_run_refuses_a_synthetic_source_before_any_request():
    source = CountingSynthetic()
    with pytest.raises(PipelineStageError) as info:
        load(source, context(demo=False))
    assert info.value.stage == "land-cover" and info.value.category == "validation"
    assert source.calls == 0


def test_demo_run_labels_everything_as_synthetic():
    layer, ctx = load(SyntheticVectorSource(), context(demo=True), tile_size_deg=0.01)
    assert layer.data_origin == "synthetic" and layer.query["source"] == LAND_COVER_SOURCE
    assert (
        LAND_COVER_LABEL in layer.source_notes
        and LAND_COVER_LABEL == "SINTÉTICO, NÃO É OBSERVAÇÃO REAL"
    )
    assert layer.land_use_polygons["features"] and layer.building_footprints["features"]
    assert set(classes(layer.land_use_polygons)) <= {
        "residential",
        "commercial",
        "vegetation",
        "industrial",
        "water",
        "agriculture",
    }
    assert ctx.record.provenance_entries[0].details["data_origin"] == "synthetic"


def test_synthetic_output_does_not_depend_on_the_tile_size():
    coarse, _ = load(SyntheticVectorSource(), context(demo=True), tile_size_deg=0.04)
    fine, _ = load(SyntheticVectorSource(), context(demo=True), tile_size_deg=0.01)

    def identity(collection):
        return [
            (f["properties"]["osm_id"], round(shape(f["geometry"]).area, 12))
            for f in collection["features"]
        ]

    assert identity(coarse.land_use_polygons) == identity(fine.land_use_polygons)
    assert identity(coarse.building_footprints) == identity(fine.building_footprints)


def test_synthetic_source_reports_limit_when_the_window_has_too_many_blocks():
    assert (
        SyntheticVectorSource().fetch((-105.0, 39.74, -104.96, 39.78), "land_use", 3).limit_exceeded
    )


# --- fronteira: provedor + adaptadores + respostas de exemplo ---------------------------------


class FixtureTools:
    def call(self, server: str, tool: str, arguments: Mapping[str, object]) -> Mapping[str, Any]:
        name = (
            "geo_vector_buildings.json"
            if arguments["layers"] == ["building"]
            else "geo_vector_land_use.json"
        )
        return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_provider_with_geo_vector_adapter_and_recorded_responses():
    layer, ctx = load(VectorMcpSource(FixtureTools()))
    assert sorted(classes(layer.land_use_polygons)) == [
        "industrial",
        "residential",
        "vegetation",
        "water",
    ]
    assert classes(layer.building_footprints) == ["building", "building"]
    assert ctx.record.counts["land_cover_non_polygon_dropped"] == 1
    hashed = [f for f in layer.land_use_polygons["features"] if f["properties"]["osm_id"] is None]
    assert len(hashed) == 1  # a feicao sem osm_id usa a reserva por hash
    assert layer.query["source"] == "geo-vector"


def test_provider_with_overpass_adapter_and_recorded_responses():
    body = json.loads((FIXTURES / "overpass_land_use.json").read_text(encoding="utf-8"))

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json=body if "landuse" in request.content.decode() else {"elements": []}
        )

    source = OverpassDirectSource(
        "https://overpass.example/api", transport=httpx.MockTransport(handler)
    )
    layer, ctx = load(source)
    by_id = {f["properties"]["osm_id"]: f for f in layer.land_use_polygons["features"]}
    assert set(by_id) == {"301", "303"} and ctx.record.counts["land_cover_non_polygon_dropped"] == 1
    assert by_id["301"]["properties"]["land_cover_class"] == "commercial"
    water = shape(by_id["303"]["geometry"])
    assert len(water.interiors) == 1 and water.area == pytest.approx(0.01 * 0.01 - 0.004 * 0.004)


# --- propriedade de reprojecao (Hypothesis 2) -------------------------------------------------


@given(
    lon=st.floats(-107.9, -102.2),
    lat=st.floats(35.0, 42.0),
    width=st.floats(1e-4, 5e-2),
    height=st.floats(1e-4, 5e-2),
)
def test_geometry_reprojection_round_trip_within_1e8_degrees(lon, lat, width, height):
    original = box(lon, lat, lon + width, lat + height)
    projected = crs.transform_geometry(original, WGS, UTM)
    assert projected.area > 0 and projected.bounds[0] > 100_000
    back = crs.transform_geometry(projected, UTM, WGS)
    assert np.allclose(
        np.asarray(back.exterior.coords), np.asarray(original.exterior.coords), atol=1e-8, rtol=0
    )
