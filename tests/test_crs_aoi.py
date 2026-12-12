"""Testes de `crs` e `aoi` (BR1.1 a BR1.4, propriedade 2: ida e volta de CRS)."""

from __future__ import annotations

import json

import pytest
from hypothesis import given
from hypothesis import strategies as st

from urban_heat_island import crs
from urban_heat_island.aoi import (
    DateWindow,
    area_from_bbox,
    area_from_geojson,
    area_from_geojson_file,
    resolve_area,
)
from urban_heat_island.config import DEFAULT_BBOX, load_config
from urban_heat_island.errors import PipelineStageError

SQUARE = [[-105.0, 39.7], [-104.9, 39.7], [-104.9, 39.8], [-105.0, 39.8], [-105.0, 39.7]]


def _reject(call, *fragments: str) -> PipelineStageError:
    with pytest.raises(PipelineStageError) as info:
        call()
    assert info.value.category == "validation"
    for fragment in fragments:
        assert fragment in info.value.message
    return info.value


# --- crs ------------------------------------------------------------------------------------


def test_utm_epsg_for_denver_and_southern_hemisphere():
    assert crs.utm_epsg_for(-104.9, 39.7) == 32613
    assert crs.utm_epsg_for(-46.6, -23.5) == 32723
    assert crs.utm_epsg_for(180.0, 0.0) == 32660


def test_transform_point_denver_is_in_expected_utm_range():
    x, y = crs.transform_point(-104.99, 39.74, crs.WGS84, "EPSG:32613")
    assert 490_000 < x < 510_000
    assert 4_390_000 < y < 4_410_000


def test_transform_bbox_covers_projected_corners():
    bbox = (-105.0, 39.74, -104.96, 39.78)
    x0, y0, x1, y1 = crs.transform_bbox(bbox, crs.WGS84, "EPSG:32613")
    assert x0 < x1 and y0 < y1
    cx, cy = crs.transform_point(bbox[0], bbox[1], crs.WGS84, "EPSG:32613")
    assert x0 <= cx <= x1 and y0 <= cy <= y1


def test_transform_geometry_round_trip_keeps_shape():
    polygon = area_from_bbox((-105.0, 39.7, -104.9, 39.8)).shape()
    projected = crs.transform_geometry(polygon, crs.WGS84, "EPSG:32613")
    back = crs.transform_geometry(projected, "EPSG:32613", crs.WGS84)
    assert back.equals_exact(polygon, 1e-8)


def test_transform_points_arrays_keep_order_of_axes():
    xs, ys = crs.transform_points([-105.0, -104.9], [39.7, 39.8], crs.WGS84, "EPSG:32613")
    assert xs[0] < xs[1] and ys[0] < ys[1]


@given(
    lon=st.floats(min_value=-179.9, max_value=179.9),
    lat=st.floats(min_value=-79.0, max_value=79.0),
)
def test_property_crs_round_trip_wgs84_utm_wgs84(lon, lat):
    """Propriedade 2: EPSG:4326 -> UTM -> EPSG:4326 volta ao ponto, com a ordem dos eixos."""
    utm = f"EPSG:{crs.utm_epsg_for(lon, lat)}"
    x, y = crs.transform_point(lon, lat, crs.WGS84, utm)
    back_lon, back_lat = crs.transform_point(x, y, utm, crs.WGS84)
    assert back_lon == pytest.approx(lon, abs=1e-8)
    assert back_lat == pytest.approx(lat, abs=1e-8)


# --- aoi: bbox ------------------------------------------------------------------------------


def test_default_area_is_denver_and_resolves_from_config():
    area = resolve_area(load_config({}, mcp_config_paths=[]))
    assert area.origin == "default"
    assert area.bbox == DEFAULT_BBOX


def test_bbox_area_id_is_deterministic_and_geometry_is_polygon():
    first = area_from_bbox((-105.0, 39.7, -104.9, 39.8))
    second = area_from_bbox([-105.0, 39.7, -104.9, 39.8])
    other = area_from_bbox((-105.0, 39.7, -104.9, 39.81))
    assert first.area_id == second.area_id
    assert len(first.area_id) == 12
    assert first.area_id != other.area_id
    assert first.geometry["type"] == "Polygon"
    assert first.bbox == (-105.0, 39.7, -104.9, 39.8)


@pytest.mark.parametrize(
    ("values", "field", "reason"),
    [
        ((-181.0, 39.7, -104.9, 39.8), "longitude oeste", "fora do intervalo de -180 a 180"),
        ((-105.0, 39.7, 181.0, 39.8), "longitude leste", "fora do intervalo de -180 a 180"),
        ((-105.0, -91.0, -104.9, 39.8), "latitude sul", "fora do intervalo de -90 a 90"),
        ((-105.0, 39.7, -104.9, 91.0), "latitude norte", "fora do intervalo de -90 a 90"),
        ((float("nan"), 39.7, -104.9, 39.8), "longitude oeste", "nao finito"),
        ((-105.0, 39.7, float("inf"), 39.8), "longitude leste", "nao finito"),
        ((-104.9, 39.7, -105.0, 39.8), "longitude oeste", "deve ser menor"),
        ((-105.0, 39.8, -104.9, 39.7), "latitude sul", "deve ser menor"),
        ((170.0, 10.0, -170.0, 20.0), "longitude oeste", "antimeridiano"),
    ],
)
def test_bbox_rejections_name_field_and_reason(values, field, reason):
    error = _reject(lambda: area_from_bbox(values), field, reason)
    assert error.stage == "aoi"


def test_bbox_requires_four_numbers():
    _reject(lambda: area_from_bbox([1, 2, 3]), "quatro numeros")


# --- aoi: GeoJSON ---------------------------------------------------------------------------


def test_geojson_polygon_feature_and_collection_are_accepted_with_same_id():
    polygon = {"type": "Polygon", "coordinates": [SQUARE]}
    feature = {"type": "Feature", "properties": {}, "geometry": polygon}
    collection = {"type": "FeatureCollection", "features": [feature]}
    ids = {area_from_geojson(doc).area_id for doc in (polygon, feature, collection)}
    assert len(ids) == 1
    assert (
        area_from_geojson(polygon).area_id == area_from_bbox((-105.0, 39.7, -104.9, 39.8)).area_id
    )


def test_geojson_multipolygon_and_bbox_envelope():
    other = [[-104.0, 39.0], [-103.9, 39.0], [-103.9, 39.1], [-104.0, 39.1], [-104.0, 39.0]]
    area = area_from_geojson({"type": "MultiPolygon", "coordinates": [[SQUARE], [other]]})
    assert area.geometry["type"] == "MultiPolygon"
    assert area.bbox == (-105.0, 39.0, -103.9, 39.8)


def test_geojson_file_with_non_ascii_name(tmp_path):
    path = tmp_path / "área do centro.geojson"
    path.write_text(json.dumps({"type": "Polygon", "coordinates": [SQUARE]}), encoding="utf-8")
    area = area_from_geojson_file(path)
    assert area.origin == "cli_geojson"
    config = load_config({"geojson": str(path)}, mcp_config_paths=[])
    assert resolve_area(config).area_id == area.area_id


def test_geojson_file_missing_or_not_json(tmp_path):
    _reject(lambda: area_from_geojson_file(tmp_path / "nao-existe.json"), "nao encontrado")
    bad = tmp_path / "ruim.json"
    bad.write_text("{nao e json", encoding="utf-8")
    _reject(lambda: area_from_geojson_file(bad), "JSON invalido")


@pytest.mark.parametrize(
    ("document", "reason"),
    [
        ({"type": "Point", "coordinates": [0, 0]}, "nao suportado"),
        ({"type": "Polygon", "coordinates": []}, "vazia"),
        ({"type": "Polygon", "coordinates": [SQUARE[:3]]}, "menos de 4 posicoes"),
        ({"type": "Polygon", "coordinates": [SQUARE[:-1] + [[-105.0, 39.75]]]}, "anel aberto"),
        (
            {"type": "Polygon", "coordinates": [[[0, 0], [1, 1], [1, 0], [0, 1], [0, 0]]]},
            "autointersectado",
        ),
        ({"type": "FeatureCollection", "features": []}, "exatamente uma"),
        ({"type": "Feature", "geometry": None}, "sem geometria"),
        ([1, 2], "objeto GeoJSON"),
        (
            {"type": "Polygon", "coordinates": [[[200, 0], [201, 0], [201, 1], [200, 0]]]},
            "fora do intervalo",
        ),
        (
            {"type": "Polygon", "coordinates": [[[179, 0], [-179, 0], [-179, 1], [179, 0]]]},
            "antimeridiano",
        ),
        (
            {"type": "Polygon", "coordinates": [[["a", 0], [1, 0], [1, 1], ["a", 0]]]},
            "nao numerica",
        ),
    ],
)
def test_geojson_rejections(document, reason):
    _reject(lambda: area_from_geojson(document), reason)


def test_date_window_is_closed_and_rejects_reversed_dates():
    from datetime import date

    window = DateWindow(date(2026, 1, 1), date(2026, 1, 16))
    assert (window.end - window.start).days + 1 == 16
    with pytest.raises(ValueError):
        DateWindow(date(2026, 1, 2), date(2026, 1, 1))
