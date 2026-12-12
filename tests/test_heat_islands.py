"""Testes do HeatIslandDetector (BR7.1 a BR7.10) e da ligacao no pipeline (U3). Sem rede.

Os rasters sao gerados em `tmp_path` e os poligonos montados no proprio teste, ambos
deterministicos. Nada aqui e dado real: sao rasters e poligonos sinteticos de teste.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import h3
import numpy as np
import pytest
import rasterio
from rasterio.transform import Affine
from shapely.geometry import box, mapping
from shapely.geometry.base import BaseGeometry

from urban_heat_island import crs
from urban_heat_island.aoi import area_from_bbox
from urban_heat_island.config import DetectionSettings, load_config
from urban_heat_island.constants import SYNTHETIC_LABEL
from urban_heat_island.context import RunContext
from urban_heat_island.errors import PipelineStageError
from urban_heat_island.heat_islands import (
    BUILDING,
    UNCLASSIFIED,
    CoverIndex,
    HeatIsland,
    HeatIslandDetector,
    cell_polygon,
    dominant_class,
    rank_islands,
)
from urban_heat_island.land_cover import LandCoverLayer
from urban_heat_island.lst import NODATA, LstRaster
from urban_heat_island.wiring import build_heat_island_detector, detect_heat_islands

CRS_NAME = "EPSG:32613"
ORIGIN_X, ORIGIN_Y, PIXEL = 500_000.0, 4_400_000.0, 30.0
SHAPE = (100, 100)
FIXED_NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)

Overrides = Mapping[str, float]


def context() -> RunContext:
    return RunContext(config={}, now=lambda: FIXED_NOW)


@lru_cache(maxsize=4)
def pixel_cells(shape: tuple[int, int]) -> np.ndarray:
    """Celula H3 (res 9) do centro de cada pixel da grade de teste."""
    rows, cols = np.indices(shape)
    xs = ORIGIN_X + (cols.ravel() + 0.5) * PIXEL
    ys = ORIGIN_Y - (rows.ravel() + 0.5) * PIXEL
    lon, lat = crs.transform_points(xs, ys, CRS_NAME, crs.WGS84)
    ids = [h3.latlng_to_cell(la, lo, 9) for la, lo in zip(lat.tolist(), lon.tolist(), strict=True)]
    return np.array(ids).reshape(shape)


def grid_cells(shape: tuple[int, int] = SHAPE) -> list[str]:
    return sorted({str(c) for c in pixel_cells(shape).ravel()})


def centre_cell(shape: tuple[int, int] = SHAPE) -> str:
    return str(pixel_cells(shape)[shape[0] // 2, shape[1] // 2])


def base_value(cell: str) -> float:
    """Valor de fundo com variacao pequena e deterministica (desvio padrao maior que zero)."""
    return 30.0 + (int(cell, 16) % 3) * 0.1


def make_lst(
    tmp_path: Path,
    overrides: Overrides | None = None,
    *,
    shape: tuple[int, int] = SHAPE,
    background: Callable[[str], float | None] = base_value,
    data_origin: str = "real",
    pixel_nodata: tuple[tuple[int, int], ...] = (),
    name: str = "lst.tif",
) -> LstRaster:
    """Raster de LST: cada celula recebe `overrides[cell]` ou o fundo (`None` e nodata)."""
    ids = pixel_cells(shape)
    data = np.full(shape, NODATA, dtype=np.float64)
    for cell in grid_cells(shape):
        value = (overrides or {}).get(cell, background(cell))
        if value is not None:
            data[ids == cell] = value
    for row, col in pixel_nodata:
        data[row, col] = NODATA
    path = tmp_path / name
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=shape[0],
        width=shape[1],
        count=1,
        dtype="float32",
        crs=CRS_NAME,
        transform=Affine(PIXEL, 0.0, ORIGIN_X, 0.0, -PIXEL, ORIGIN_Y),
        nodata=NODATA,
    ) as dst:
        dst.write(data.astype("float32"), 1)
    valid = data != NODATA
    return LstRaster(
        lst_id="lst-test",
        pixel_grid_ref=path,
        crs=CRS_NAME,
        resolution=(PIXEL, PIXEL),
        unit="degC",
        nodata_value=NODATA,
        valid_pixel_count=int(valid.sum()),
        statistics_available=bool(valid.any()),
        lst_min=float(data[valid].min()) if valid.any() else None,
        lst_mean=float(data[valid].mean()) if valid.any() else None,
        lst_max=float(data[valid].max()) if valid.any() else None,
        mask_summary={},
        reference="scene-test",
        data_origin=data_origin,
        shape=shape,
    )


def feature(geometry: BaseGeometry, land_cover_class: str | None = None) -> dict[str, Any]:
    props = {} if land_cover_class is None else {"land_cover_class": land_cover_class}
    return {"type": "Feature", "geometry": dict(mapping(geometry)), "properties": props}


def make_layer(
    land_use: list[tuple[str, BaseGeometry]] = (),  # type: ignore[assignment]
    buildings: list[BaseGeometry] = (),  # type: ignore[assignment]
    data_origin: str = "real",
) -> LandCoverLayer:
    return LandCoverLayer(
        layer_id="layer-test",
        land_use_polygons={
            "type": "FeatureCollection",
            "features": [feature(g, label) for label, g in land_use],
        },
        building_footprints={
            "type": "FeatureCollection",
            "features": [feature(g, "building") for g in buildings],
        },
        query={},
        extracted_at=FIXED_NOW,
        tile_log=(),
        data_origin=data_origin,
        reference="area-test",
    )


def projected(cell: str) -> BaseGeometry:
    return crs.transform_geometry(cell_polygon(cell), crs.WGS84, CRS_NAME)


def detect(lst: LstRaster, layer: LandCoverLayer | None = None, **settings: Any):
    return HeatIslandDetector(DetectionSettings(**settings)).detect(
        lst, layer or make_layer(), context()
    )


def hot_overrides(cells: list[str], value: float = 60.0) -> dict[str, float]:
    return {c: value for c in cells}


# --- agregacao e limiar (BR7.1 a BR7.3) -----------------------------------------------------


def test_aggregates_valid_pixels_into_res9_cells(tmp_path):
    values = {c: 20.0 + i for i, c in enumerate(grid_cells())}
    result = detect(make_lst(tmp_path, values))
    ids = pixel_cells(SHAPE)
    assert [c.h3_index for c in result.cells] == sorted(values)
    assert result.valid_cell_count == len(values)
    for cell in result.cells:
        assert h3.get_resolution(cell.h3_index) == 9
        assert cell.lst_mean == pytest.approx(values[cell.h3_index])
        assert cell.valid_pixel_count == int((ids == cell.h3_index).sum())
        assert cell.reference == "lst-test+layer-test"


def test_invalid_pixels_do_not_count_in_the_mean(tmp_path):
    cell = centre_cell()
    rows, cols = np.nonzero(pixel_cells(SHAPE) == cell)
    dropped = tuple(zip(rows[:3].tolist(), cols[:3].tolist(), strict=True))
    full = detect(make_lst(tmp_path, {cell: 40.0}, name="a.tif"))
    holes = detect(make_lst(tmp_path, {cell: 40.0}, pixel_nodata=dropped, name="b.tif"))
    one = next(c for c in holes.cells if c.h3_index == cell)
    ref = next(c for c in full.cells if c.h3_index == cell)
    assert one.valid_pixel_count == ref.valid_pixel_count - 3
    assert one.lst_mean == pytest.approx(40.0)  # o nodata nao entra na media


def test_cell_without_valid_pixel_is_excluded_and_counted(tmp_path):
    ids = grid_cells()
    empty = {ids[0], ids[1], ids[2]}
    lst = make_lst(tmp_path, background=lambda c: None if c in empty else base_value(c))
    result = detect(lst)
    assert result.excluded_cell_count == 3
    assert empty.isdisjoint(c.h3_index for c in result.cells)
    assert result.valid_cell_count == len(ids) - 3


def test_threshold_is_mean_plus_two_population_deviations(tmp_path):
    cells = grid_cells()
    hot = hot_overrides(cells[:3], 60.0)
    result = detect(make_lst(tmp_path, hot))
    values = np.array([c.lst_mean for c in result.cells])
    assert result.mean_lst == pytest.approx(values.mean())
    assert result.std_lst == pytest.approx(values.std(ddof=0))
    limit = values.mean() + 2 * values.std(ddof=0)
    assert {c.h3_index for c in result.cells if c.is_hot} == set(cells[:3])
    assert all(c.lst_mean > limit for c in result.cells if c.is_hot)
    assert result.status == "islands_detected"


def test_cell_exactly_at_the_threshold_is_not_hot(tmp_path):
    # Cinco celulas validas: quatro em 0 e uma em 5. media 1, desvio 2, limiar 1 + 4 = 5.
    chosen = grid_cells()[:5]
    keep = {chosen[0]: 5.0, **{c: 0.0 for c in chosen[1:]}}
    lst = make_lst(tmp_path, keep, background=lambda c: keep.get(c))
    result = detect(lst, min_valid_cells=5)
    assert result.mean_lst == 1.0 and result.std_lst == 2.0
    assert not any(c.is_hot for c in result.cells)
    assert result.status == "no_islands_detected"


def test_unreliable_threshold_with_few_valid_cells_keeps_cells(tmp_path):
    result = detect(make_lst(tmp_path, shape=(20, 20)))
    assert result.status == "threshold_unreliable"
    assert result.status_reason == "insufficient_valid_h3_cells"
    assert result.valid_cell_count < 30 and result.cells
    assert result.islands == ()
    assert not any(c.is_hot for c in result.cells)


def test_unreliable_threshold_with_zero_deviation_keeps_cells(tmp_path):
    result = detect(make_lst(tmp_path, background=lambda _c: 31.0))
    assert result.status == "threshold_unreliable"
    assert result.status_reason == "zero_standard_deviation"
    assert result.std_lst == 0.0 and result.islands == ()
    assert len(result.cells) == result.valid_cell_count >= 30


def test_min_valid_cells_is_configurable(tmp_path):
    lst = make_lst(tmp_path, shape=(20, 20))
    assert detect(lst).status_reason == "insufficient_valid_h3_cells"
    relaxed = detect(lst, min_valid_cells=1)
    assert relaxed.status_reason != "insufficient_valid_h3_cells"


def test_unreadable_grid_is_a_stage_error(tmp_path):
    lst = dataclasses.replace(make_lst(tmp_path), pixel_grid_ref=tmp_path / "missing.tif")
    with pytest.raises(PipelineStageError) as error:
        detect(lst)
    assert error.value.stage == "heat-islands" and error.value.category == "source_unavailable"


# --- cobertura por celula (BR7.4) ------------------------------------------------------------


def test_cell_without_polygons_is_unclassified(tmp_path):
    result = detect(make_lst(tmp_path))
    for cell in result.cells:
        assert cell.dominant_cover == UNCLASSIFIED
        assert cell.cover_shares == {UNCLASSIFIED: pytest.approx(1.0)}


def test_building_in_both_layers_is_counted_once(tmp_path):
    cell = centre_cell()
    half = projected(cell).intersection(box(*projected(cell).bounds[:2], *_mid(cell)))
    layer = make_layer(land_use=[("building", half)], buildings=[half])
    result = detect(make_lst(tmp_path), layer)
    one = next(c for c in result.cells if c.h3_index == cell)
    expected = half.area / projected(cell).area
    assert one.cover_shares[BUILDING] == pytest.approx(expected)
    assert one.cover_shares[UNCLASSIFIED] == pytest.approx(1 - expected)
    assert sum(one.cover_shares.values()) == pytest.approx(1.0)


def _mid(cell: str) -> tuple[float, float]:
    min_x, min_y, max_x, max_y = projected(cell).bounds
    return (min_x + max_x) / 2, (min_y + max_y) / 2


def test_overlapping_osm_polygons_of_other_classes_do_not_double_count(tmp_path):
    cell = centre_cell()
    big = projected(cell).buffer(50)
    layer = make_layer(land_use=[("vegetation", big), ("residential", big), ("water", big)])
    result = detect(make_lst(tmp_path), layer)
    one = next(c for c in result.cells if c.h3_index == cell)
    assert sum(one.cover_shares.values()) == pytest.approx(1.0)
    assert one.cover_shares == {
        "residential": pytest.approx(1.0)
    }  # menor rotulo vence a sobreposicao
    assert one.dominant_cover == "residential"


def test_building_takes_precedence_over_land_use_classes(tmp_path):
    cell = centre_cell()
    area = projected(cell)
    left = area.intersection(box(area.bounds[0], area.bounds[1], _mid(cell)[0], area.bounds[3]))
    layer = make_layer(land_use=[("commercial", area.buffer(10))], buildings=[left])
    one = next(c for c in detect(make_lst(tmp_path), layer).cells if c.h3_index == cell)
    assert one.cover_shares[BUILDING] + one.cover_shares["commercial"] == pytest.approx(1.0)
    assert one.cover_shares[BUILDING] == pytest.approx(left.area / area.area)
    assert UNCLASSIFIED not in one.cover_shares


def test_dominant_cover_tie_goes_to_smallest_label():
    assert dominant_class({"vegetation": 5.0, "commercial": 5.0, UNCLASSIFIED: 1.0}) == "commercial"
    assert dominant_class({"vegetation": 5.0, "commercial": 5.0 - 1e-10}) == "commercial"
    assert dominant_class({"vegetation": 5.1, "commercial": 5.0}) == "vegetation"


def test_cover_index_ignores_degenerate_geometry(tmp_path):
    layer = make_layer(land_use=[("water", box(0, 0, 0, 0))])
    assert CoverIndex(layer).polygon_count == 0
    assert CoverIndex(layer).intersections(projected(centre_cell())) == []


# --- ilhas, atributos e ranking (BR7.5 a BR7.9) ----------------------------------------------


def test_two_separated_hot_groups_make_two_islands(tmp_path):
    centre = centre_cell()
    near = [centre, sorted(h3.grid_ring(centre, 1))[0]]
    far = next(c for c in grid_cells() if h3.grid_distance(c, centre) >= 6)
    result = detect(make_lst(tmp_path, hot_overrides([*near, far])))
    assert result.status == "islands_detected"
    assert sorted(i.cell_count for i in result.islands) == [1, 2]
    assert {c for i in result.islands for c in i.cell_indexes} == {*near, far}
    assert [i.rank for i in result.islands] == [1, 2]
    for island in result.islands:
        assert island.island_id == f"HI-{min(island.cell_indexes)}"


def test_ring_of_hot_cells_is_one_island_with_cool_centre(tmp_path):
    centre = centre_cell()
    ring = sorted(h3.grid_ring(centre, 1))
    result = detect(make_lst(tmp_path, hot_overrides(ring)))
    assert len(result.islands) == 1
    island = result.islands[0]
    assert list(island.cell_indexes) == ring and island.cell_count == 6
    assert centre not in island.cell_indexes
    assert next(c for c in result.cells if c.h3_index == centre).is_hot is False


def test_island_attributes(tmp_path):
    centre = centre_cell()
    pair = sorted([centre, sorted(h3.grid_ring(centre, 1))[0]])
    values = {pair[0]: 55.0, pair[1]: 65.0}
    cover = projected(pair[0]).union(projected(pair[1])).buffer(5)
    layer = make_layer(land_use=[("industrial", cover)])
    result = detect(make_lst(tmp_path, values), layer)
    island = result.islands[0]
    cells = {c.h3_index: c for c in result.cells}
    pixels = [cells[c].valid_pixel_count for c in pair]
    expected_mean = (55.0 * pixels[0] + 65.0 * pixels[1]) / sum(pixels)
    assert island.lst_mean == pytest.approx(expected_mean)
    assert island.lst_max == pytest.approx(65.0)
    assert island.area_km2 == round(sum(h3.cell_area(c, unit="km^2") for c in pair), 6)
    assert list(island.cell_indexes) == pair
    assert island.cell_count == 2
    assert sum(island.cover_shares.values()) == pytest.approx(1.0)
    assert island.cover_shares == {"industrial": pytest.approx(1.0)}
    assert island.dominant_cover == "industrial"
    lon, lat = island.centroid
    assert abs(lon - (-105.0)) < 0.1 and abs(lat - 39.7) < 0.1
    assert result.islands[0].rank == 1


def _island(island_id: str, area: float, lst_mean: float) -> HeatIsland:
    return HeatIsland(island_id, 0, 1, area, lst_mean, lst_mean, "x", {"x": 1.0}, (0.0, 0.0), ())


def test_ranking_breaks_ties_by_lst_then_id():
    ranked = rank_islands(
        [
            _island("HI-c", 1.0, 40.0),
            _island("HI-b", 2.0, 35.0),
            _island("HI-a", 1.0, 40.0),
            _island("HI-d", 1.0, 41.0),
        ]
    )
    assert [i.island_id for i in ranked] == ["HI-b", "HI-d", "HI-a", "HI-c"]
    assert [i.rank for i in ranked] == [1, 2, 3, 4]


def test_no_hot_cell_means_no_islands_without_failure(tmp_path):
    result = detect(make_lst(tmp_path))
    assert result.status == "no_islands_detected"
    assert result.status_reason is None
    assert result.islands == () and result.cells


def test_detection_is_deterministic(tmp_path):
    centre = centre_cell()
    lst = make_lst(tmp_path, hot_overrides(sorted(h3.grid_ring(centre, 1))))
    layer = make_layer(land_use=[("vegetation", projected(centre).buffer(300))])
    assert detect(lst, layer) == detect(lst, layer)


# --- precondicao, origem e procedencia (BR7.10) ------------------------------------------------


def test_detect_refuses_a_raster_without_statistics(tmp_path):
    lst = dataclasses.replace(make_lst(tmp_path), statistics_available=False)
    with pytest.raises(PipelineStageError) as error:
        detect(lst)
    assert error.value.stage == "heat-islands" and error.value.category == "internal"


@pytest.mark.parametrize(
    ("lst_origin", "land_origin", "expected"),
    [
        ("real", "real", "real"),
        ("synthetic", "real", "synthetic"),
        ("real", "synthetic", "synthetic"),
        ("synthetic", "synthetic", "synthetic"),
    ],
)
def test_data_origin_is_synthetic_when_any_input_is(tmp_path, lst_origin, land_origin, expected):
    ctx = context()
    result = HeatIslandDetector().detect(
        make_lst(tmp_path, data_origin=lst_origin), make_layer(data_origin=land_origin), ctx
    )
    assert result.data_origin == expected
    assert result.label == (SYNTHETIC_LABEL if expected == "synthetic" else None)
    entry = ctx.record.provenance_entries[-1]
    assert entry.source_kind == "local_computation" and entry.step == "heat-islands"
    assert entry.details["h3_resolution"] == "9"
    assert entry.details["lst_data_origin"] == lst_origin
    assert entry.details["land_cover_data_origin"] == land_origin
    assert entry.details["divergent_origins"] == str(lst_origin != land_origin).lower()


def test_divergent_origins_log_a_warning(tmp_path, caplog):
    import logging

    logger = logging.getLogger("urban_heat_island")
    logger.addHandler(caplog.handler)
    try:
        with caplog.at_level(logging.WARNING, logger="urban_heat_island"):
            HeatIslandDetector().detect(
                make_lst(tmp_path, data_origin="synthetic"), make_layer(), context()
            )
    finally:
        logger.removeHandler(caplog.handler)
    assert any("divergentes" in r.getMessage() for r in caplog.records)


# --- configuracao e ligacao ---------------------------------------------------------------------


def test_detection_settings_are_validated():
    assert DetectionSettings().h3_resolution == 9 and DetectionSettings().min_valid_cells == 30
    with pytest.raises(ValueError, match="h3_resolution"):
        DetectionSettings(h3_resolution=8)
    with pytest.raises(ValueError, match="min_valid_cells"):
        DetectionSettings(min_valid_cells=0)


def test_detection_section_in_toml(tmp_path):
    toml = tmp_path / "c.toml"
    toml.write_text("[detection]\nmin_valid_cells = 12\n", encoding="utf-8")
    config = load_config({}, toml, mcp_config_paths=[])
    assert config.detection.min_valid_cells == 12
    assert config.to_mapping()["h3_resolution"] == 9
    assert build_heat_island_detector(config) is not None


@pytest.mark.parametrize(
    "body", ["h3_resolution = 8", "min_valid_cells = 0", "min_valid_cells = 'x'"]
)
def test_invalid_detection_settings_are_config_errors(tmp_path, body):
    toml = tmp_path / "c.toml"
    toml.write_text(f"[detection]\n{body}\n", encoding="utf-8")
    with pytest.raises(PipelineStageError) as error:
        load_config({}, toml, mcp_config_paths=[])
    assert error.value.stage == "config"


def test_wiring_skips_detection_without_statistics(tmp_path):
    config = load_config({}, None, mcp_config_paths=[])
    lst = dataclasses.replace(make_lst(tmp_path), statistics_available=False)
    assert detect_heat_islands(config, lst, make_layer(), context()) is None


def test_wiring_runs_the_demo_synthetic_chain_and_labels_the_result(tmp_path):
    from urban_heat_island.demo_synthetic import (
        SyntheticRasterReader,
        build_demo_context,
        synthetic_scene,
    )
    from urban_heat_island.lst import LstCalculator
    from urban_heat_island.wiring import build_demo_land_cover_provider

    config = load_config({}, None, mcp_config_paths=[])
    ctx = build_demo_context(config)
    area = area_from_bbox([-105.00, 39.74, -104.96, 39.78])
    scene = synthetic_scene(area, date(2026, 12, 11))
    ctx.raster = SyntheticRasterReader(scene)
    lst = LstCalculator(ctx, allow_synthetic=True).calculate(area, scene, tmp_path)
    layer = build_demo_land_cover_provider(config).load(area, lst.crs, ctx)
    result = detect_heat_islands(config, lst, layer, ctx)
    assert result is not None
    assert result.data_origin == "synthetic" and result.label == SYNTHETIC_LABEL
    assert result.valid_cell_count > 0
    assert all(abs(sum(c.cover_shares.values()) - 1.0) < 1e-6 for c in result.cells)
    assert ctx.record.provenance_entries[-1].details["data_origin"] == "synthetic"
