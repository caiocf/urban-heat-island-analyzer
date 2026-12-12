"""Propriedades Hypothesis de U3: ida e volta do indice H3 (1) e cardinalidade da juncao (4)."""

from __future__ import annotations

from datetime import UTC, datetime
from functools import lru_cache

import h3
from hypothesis import given
from hypothesis import strategies as st
from shapely.geometry import box, mapping
from shapely.geometry.base import BaseGeometry

from urban_heat_island import crs
from urban_heat_island.heat_islands import UNCLASSIFIED, CoverIndex, cell_polygon, shares_from_areas
from urban_heat_island.land_cover import LandCoverLayer

CRS_NAME = "EPSG:32613"
CLASSES = ("building", "commercial", "residential", "vegetation", "water")
AREA_TOLERANCE = 1e-6


@given(
    lat=st.floats(min_value=-85.0, max_value=85.0, allow_nan=False),
    lon=st.floats(min_value=-180.0, max_value=180.0, allow_nan=False),
)
def test_property_1_h3_round_trip(lat, lon):
    """AC5.1.1: coordenada para celula para centro para celula devolve a mesma celula (res 9)."""
    cell = h3.latlng_to_cell(lat, lon, 9)
    centre_lat, centre_lon = h3.cell_to_latlng(cell)
    assert h3.latlng_to_cell(centre_lat, centre_lon, 9) == cell
    assert h3.get_resolution(cell) == 9


@lru_cache(maxsize=1)
def _cells() -> tuple[tuple[str, BaseGeometry], ...]:
    centre = h3.latlng_to_cell(39.74, -105.0, 9)
    cells = [centre, *sorted(h3.grid_ring(centre, 1))[:2]]
    return tuple((c, crs.transform_geometry(cell_polygon(c), crs.WGS84, CRS_NAME)) for c in cells)


def _layer(boxes: list[tuple[str, BaseGeometry]], buildings: list[BaseGeometry]) -> LandCoverLayer:
    def feature(geometry: BaseGeometry, label: str) -> dict:
        return {
            "type": "Feature",
            "geometry": dict(mapping(geometry)),
            "properties": {"land_cover_class": label},
        }

    return LandCoverLayer(
        layer_id="prop",
        land_use_polygons={
            "type": "FeatureCollection",
            "features": [feature(g, c) for c, g in boxes],
        },
        building_footprints={
            "type": "FeatureCollection",
            "features": [feature(g, "building") for g in buildings],
        },
        query={},
        extracted_at=datetime(2026, 12, 11, tzinfo=UTC),
        tile_log=(),
        data_origin="real",
        reference="prop",
    )


@st.composite
def _polygons(draw):
    """Caixas sobrepostas ou nao, perto das celulas de teste, com classes aleatorias."""
    _, anchor = _cells()[0]
    cx, cy = anchor.centroid.x, anchor.centroid.y

    def one() -> BaseGeometry:
        x = cx + draw(st.floats(-500.0, 500.0))
        y = cy + draw(st.floats(-500.0, 500.0))
        return box(x, y, x + draw(st.floats(5.0, 600.0)), y + draw(st.floats(5.0, 600.0)))

    land_use = draw(st.lists(st.tuples(st.sampled_from(CLASSES), st.builds(one)), max_size=6))
    buildings = draw(st.lists(st.builds(one), max_size=3))
    return land_use, buildings


@given(_polygons())
def test_property_4_spatial_join_cardinality_and_areas(polygons):
    """AC5.1.3: areas por classe dentro da celula, soma 1, pares limitados, vazio e unclassified."""
    land_use, buildings = polygons
    index = CoverIndex(_layer(land_use, buildings))
    for _cell, area in _cells():
        cover, pairs = index.classify(area)
        assert all(a <= area.area * (1 + AREA_TOLERANCE) for a in cover.areas.values())
        assert abs(sum(cover.areas.values()) - area.area) <= area.area * AREA_TOLERANCE
        shares = shares_from_areas(cover.areas, cover.total)
        assert abs(sum(shares.values()) - 1.0) <= AREA_TOLERANCE
        assert pairs <= index.polygon_count  # no maximo um par por poligono e por celula
        if not land_use and not buildings:
            assert cover.areas == {UNCLASSIFIED: area.area}
    total_pairs = sum(index.classify(a)[1] for _, a in _cells())
    assert total_pairs <= len(_cells()) * index.polygon_count


@given(st.integers(min_value=0, max_value=3))
def test_property_4_cell_without_polygons_is_unclassified(count):
    far = box(0.0, 0.0, 10.0, 10.0)  # longe de qualquer celula de teste
    index = CoverIndex(_layer([("water", far)] * count, []))
    for _cell, area in _cells():
        cover, pairs = index.classify(area)
        assert pairs == 0
        assert list(cover.areas) == [UNCLASSIFIED]
