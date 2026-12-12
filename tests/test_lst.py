"""Testes do LstCalculator: formulas, mascara, calculo e propriedades (BR3.x, BR4.6)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime

import numpy as np
import pytest
import rasterio
from hypothesis import given
from hypothesis import strategies as st

from helpers import make_item, mtl_json
from urban_heat_island import crs
from urban_heat_island.aoi import DateWindow, area_from_bbox
from urban_heat_island.context import RunContext
from urban_heat_island.errors import PipelineStageError, ToolError
from urban_heat_island.lst import (
    MASK_REASONS,
    LstCalculator,
    brightness_temperature,
    compute_lst,
    emissivity_from_ndvi,
    lst_kelvin,
    ndvi,
    pixel_window,
    radiance,
    reflectance,
)
from urban_heat_island.mtl import parse_mtl
from urban_heat_island.redaction import SensitiveUrl, clear_registered_secrets
from urban_heat_island.scene import SceneSelection

COEFFS = parse_mtl(mtl_json())
BBOX = (-105.00, 39.74, -104.96, 39.78)
AREA = area_from_bbox(BBOX)
EPSG = 32613
ORIGIN_X, ORIGIN_Y = crs.transform_point(-105.01, 39.79, crs.WGS84, f"EPSG:{EPSG}")
ORIGIN_X, ORIGIN_Y = float(round(ORIGIN_X)), float(round(ORIGIN_Y))
GRID = (260, 320)  # linhas, colunas (30 m): cobre mais que o bbox de 0,04 por 0,04 grau
TRANSFORM = (30.0, 0.0, ORIGIN_X, 0.0, -30.0, ORIGIN_Y)


@pytest.fixture(autouse=True)
def _clean_registry():
    clear_registered_secrets()
    yield
    clear_registered_secrets()


# --- formulas ---------------------------------------------------------------------------------


def test_reference_value_bt_300_emissivity_098_gives_about_301_4_kelvin():
    kelvin = lst_kelvin(np.array([300.0]), np.array([0.98]))[0]
    assert kelvin == pytest.approx(301.4, abs=0.05)
    # lambda em micrometros (erro de unidade) daria um valor absurdo
    assert abs(kelvin - 300.0) < 5


def test_brightness_temperature_inverts_planck_and_rejects_non_positive_radiance():
    k1, k2 = COEFFS.k1_constant_b10, COEFFS.k2_constant_b10
    rad = k1 / (np.exp(k2 / 300.0) - 1.0)
    assert brightness_temperature(np.array([rad]), k1, k2)[0] == pytest.approx(300.0)
    assert np.isnan(brightness_temperature(np.array([0.0, -1.0]), k1, k2)).all()


def test_radiance_and_reflectance_formulas():
    assert radiance(np.array([1000]), 3.342e-4, 0.1)[0] == pytest.approx(0.4342)
    value = reflectance(np.array([10000]), 2e-5, -0.1, 30.0)[0]
    assert value == pytest.approx(0.1 / 0.5)


def test_ndvi_sum_zero_is_invalid_and_known_value():
    result = ndvi(np.array([0.0, 0.1]), np.array([0.0, 0.3]))
    assert np.isnan(result[0])
    assert result[1] == pytest.approx(0.5)


@pytest.mark.parametrize(
    ("value", "expected"),
    [(-0.3, 0.991), (0.0, 0.971), (0.1, 0.971), (0.2, 0.971), (0.5, 0.987), (0.8, 0.987)],
)
def test_emissivity_water_soil_vegetation(value, expected):
    assert emissivity_from_ndvi(np.array([value]))[0] == pytest.approx(expected)


def test_emissivity_is_mixed_between_soil_and_vegetation():
    value = emissivity_from_ndvi(np.array([0.35]))[0]
    assert 0.971 < value < 0.987


# --- mascara e calculo sobre janela ----------------------------------------------------------


def _dn_for_bt(bt: float) -> int:
    rad = COEFFS.k1_constant_b10 / (np.exp(COEFFS.k2_constant_b10 / bt) - 1.0)
    return round((rad - COEFFS.radiance_add_b10) / COEFFS.radiance_mult_b10)


def _dn_for_reflectance(value: float, band: int = 4) -> int:
    mult = COEFFS.reflectance_mult_b4 if band == 4 else COEFFS.reflectance_mult_b5
    add = COEFFS.reflectance_add_b4 if band == 4 else COEFFS.reflectance_add_b5
    sun = np.sin(np.radians(COEFFS.sun_elevation_deg))
    return round((value * sun - add) / mult)


def _scene(shape=(4, 4)):
    dn10 = np.full(shape, _dn_for_bt(300.0), dtype=np.uint16)
    dn4 = np.full(shape, _dn_for_reflectance(0.10, 4), dtype=np.uint16)
    dn5 = np.full(shape, _dn_for_reflectance(0.30, 5), dtype=np.uint16)
    qa = np.zeros(shape, dtype=np.uint16)
    inside = np.ones(shape, dtype=bool)
    return dn10, dn4, dn5, qa, inside


def test_compute_lst_valid_pixels_have_plausible_celsius_and_full_mask_summary():
    result = compute_lst(*_scene(), COEFFS)
    assert result.mask_summary["valid"] == 16
    assert sum(result.mask_summary.values()) == 16
    assert set(result.mask_summary) == {"valid", *MASK_REASONS}
    assert np.nanmin(result.lst_celsius) == pytest.approx(27.0, abs=1.5)  # BT 300 K = 26,85 C


def test_mask_reasons_are_exclusive_and_follow_precedence():
    dn10, dn4, dn5, qa, inside = _scene()
    flat = {name: i for i, name in enumerate(MASK_REASONS)}
    qa_flat = qa.reshape(-1)
    qa_flat[flat["fill"]] = 1 << 0
    qa_flat[flat["dilated_cloud"]] = 1 << 1
    qa_flat[flat["cirrus"]] = 1 << 2
    qa_flat[flat["cloud"]] = 1 << 3
    qa_flat[flat["cloud_shadow"]] = 1 << 4
    dn10.reshape(-1)[flat["saturated"]] = 65535
    inside.reshape(-1)[flat["outside_aoi"]] = False
    dn10.reshape(-1)[flat["radiance_invalid"]] = 1  # radiancia = 0,1003 > 0: ainda valida
    dn4.reshape(-1)[flat["ndvi_invalid"]] = 100  # refletancia negativa vira 0 nas duas bandas
    dn5.reshape(-1)[flat["ndvi_invalid"]] = 100
    # pixel com varios motivos conta so no primeiro (nuvem e fora da area: cloud)
    qa_flat[12] = 1 << 3
    inside.reshape(-1)[12] = False
    result = compute_lst(dn10, dn4, dn5, qa, inside, COEFFS)
    summary = result.mask_summary
    for reason in ("fill", "dilated_cloud", "cirrus", "saturated", "outside_aoi", "ndvi_invalid"):
        assert summary[reason] == 1, reason
    assert summary["cloud"] == 2 and summary["cloud_shadow"] == 1
    assert sum(summary.values()) == 16
    assert np.isnan(result.lst_celsius).sum() == 16 - summary["valid"]


def test_non_positive_radiance_is_masked_as_radiance_invalid():
    dn10, dn4, dn5, qa, inside = _scene()
    dn10[0, 0] = 1  # dn nao zero; radiancia = ADD + MULT, positiva
    shifted = replace(COEFFS, radiance_add_b10=-1.0)
    result = compute_lst(dn10, dn4, dn5, qa, inside, shifted)
    assert result.mask_summary["radiance_invalid"] == 1
    assert result.mask_summary["valid"] < 16


def test_negative_reflectance_is_clamped_to_zero_and_counted_but_pixel_stays_valid():
    dn10, dn4, dn5, qa, inside = _scene()
    dn4[0, 0] = 100  # (2e-5 * 100 - 0,1) < 0
    result = compute_lst(dn10, dn4, dn5, qa, inside, COEFFS)
    assert result.reflectance_clamped == 1
    assert result.mask_summary["valid"] == 16
    assert np.isfinite(result.lst_celsius[0, 0])


def test_water_soil_and_vegetation_pixels_use_their_emissivity():
    dn10, dn4, dn5, qa, inside = _scene()
    dn4[0, 0], dn5[0, 0] = _dn_for_reflectance(0.20, 4), _dn_for_reflectance(0.05, 5)  # agua
    dn4[0, 1], dn5[0, 1] = _dn_for_reflectance(0.20, 4), _dn_for_reflectance(0.22, 5)  # solo
    dn4[0, 2], dn5[0, 2] = _dn_for_reflectance(0.05, 4), _dn_for_reflectance(0.40, 5)  # vegetacao
    lst = compute_lst(dn10, dn4, dn5, qa, inside, COEFFS).lst_celsius
    # mesma BT: menor emissividade da LST maior (solo 0,971 > vegetacao 0,987 > agua 0,991)
    assert lst[0, 1] > lst[0, 2] > lst[0, 0]


def test_saturation_in_any_thermal_or_reflective_band_is_masked():
    dn10, dn4, dn5, qa, inside = _scene()
    dn4[1, 1] = 65535
    dn5[2, 2] = 65535
    result = compute_lst(dn10, dn4, dn5, qa, inside, COEFFS)
    assert result.mask_summary["saturated"] == 2


def test_zero_valid_pixels_gives_all_nan():
    dn10, dn4, dn5, qa, inside = _scene()
    qa[:] = 1
    result = compute_lst(dn10, dn4, dn5, qa, inside, COEFFS)
    assert result.mask_summary["valid"] == 0 and result.mask_summary["fill"] == 16
    assert np.isnan(result.lst_celsius).all()


# --- propriedades (Hypothesis) ----------------------------------------------------------------


@given(
    red=st.floats(min_value=0.0, max_value=1e6, allow_nan=False),
    nir=st.floats(min_value=0.0, max_value=1e6, allow_nan=False),
)
def test_property_ndvi_is_between_minus_one_and_one(red, nir):
    """Propriedade 3: refletancias nao negativas com denominador positivo dao NDVI em [-1, 1]."""
    if red + nir <= 0:
        assert np.isnan(ndvi(np.array([red]), np.array([nir]))[0])
        return
    value = ndvi(np.array([red]), np.array([nir]))[0]
    assert -1.0 <= value <= 1.0


@given(
    dn=st.lists(st.integers(min_value=0, max_value=65535), min_size=16, max_size=16),
    qa=st.lists(st.integers(min_value=0, max_value=31), min_size=16, max_size=16),
)
def test_property_lst_is_deterministic_and_mask_sums_to_total(dn, qa):
    """BR4.6: mesma entrada, mesma saida; a soma de mask_summary e o total de pixels."""
    dn10 = np.array(dn, dtype=np.uint16).reshape(4, 4)
    dn4 = np.roll(dn10, 1)
    dn5 = np.roll(dn10, 2)
    qa_array = np.array(qa, dtype=np.uint16).reshape(4, 4)
    inside = np.ones((4, 4), dtype=bool)
    first = compute_lst(dn10, dn4, dn5, qa_array, inside, COEFFS)
    second = compute_lst(dn10, dn4, dn5, qa_array, inside, COEFFS)
    assert np.array_equal(first.lst_celsius, second.lst_celsius, equal_nan=True)
    assert first.mask_summary == second.mask_summary
    assert sum(first.mask_summary.values()) == 16
    assert first.mask_summary["valid"] == int(np.isfinite(first.lst_celsius).sum())


# --- calculadora com portas simuladas ---------------------------------------------------------


class FakeRaster:
    """Raster de teste: uma grade completa por ativo; cada leitura devolve a janela pedida."""

    def __init__(self, grids, text=None, fetch_error=None, read_error=None):
        self.grids = grids
        self.text = mtl_json() if text is None else text
        self.fetch_error, self.read_error = fetch_error, read_error
        self.reads = []

    def fetch_text(self, href):
        if self.fetch_error:
            raise self.fetch_error
        return self.text

    def read_window(self, href, window, bands):
        if self.read_error:
            raise self.read_error
        self.reads.append(dict(window))
        key = next(k for k in self.grids if href.reveal().endswith(f"_{k}.TIF"))
        c0, r0, w, h = (window[k] for k in ("col_off", "row_off", "width", "height"))
        return self.grids[key][r0 : r0 + h, c0 : c0 + w][np.newaxis]


def _grids(qa_value=0):
    rows, cols = GRID
    return {
        "lwir11": np.full(GRID, _dn_for_bt(305.0), dtype=np.uint16),
        "red": np.full(GRID, _dn_for_reflectance(0.12, 4), dtype=np.uint16),
        "nir08": np.full(GRID, _dn_for_reflectance(0.30, 5), dtype=np.uint16),
        "qa_pixel": np.full(GRID, qa_value, dtype=np.uint16),
    }


def _selection(**overrides):
    item = make_item()
    hrefs = {
        logical: SensitiveUrl(item["assets"][real]["href"])
        for logical, real in {
            "lwir11": "lwir11",
            "red": "red",
            "nir08": "nir08",
            "qa_pixel": "qa_pixel",
            "mtl": "MTL.json",
        }.items()
    }
    fields = {
        "scene_id": "LC09_TEST",
        "platform": "LANDSAT_9",
        "collection": "landsat-c2l1",
        "provider": "USGS LandsatLook",
        "acquired_at": datetime(2026, 12, 2, 17, 43, tzinfo=UTC),
        "cloud_cover": 5.0,
        "reference_date": date(2026, 12, 11),
        "initial_window": DateWindow(date(2026, 11, 26), date(2026, 12, 11)),
        "fallback_window": DateWindow(date(2026, 11, 12), date(2026, 12, 11)),
        "selected_window": "initial",
        "asset_hrefs": hrefs,
        "calibration_ref": hrefs["mtl"],
        "proj_epsg": EPSG,
        "proj_shape": GRID,
        "proj_transform": TRANSFORM,
    }
    fields.update(overrides)
    return SceneSelection(**fields)


def _calculate(tmp_path, raster, scene=None, allow_synthetic=False):
    ctx = RunContext(config={}, raster=raster)
    raster_result = LstCalculator(ctx, allow_synthetic=allow_synthetic).calculate(
        AREA, scene or _selection(), tmp_path / "work"
    )
    return ctx, raster_result


def test_pixel_window_rounds_outward_and_clips_to_raster():
    window = pixel_window(AREA, EPSG, GRID, TRANSFORM)
    assert 112 <= window["width"] <= 118 and 145 <= window["height"] <= 152
    assert window["col_off"] >= 0 and window["row_off"] >= 0
    clipped = pixel_window(AREA, EPSG, (100, 90), TRANSFORM)
    assert clipped["col_off"] + clipped["width"] <= 90
    assert clipped["row_off"] + clipped["height"] <= 100
    assert clipped["width"] < window["width"]


def test_pixel_window_outside_raster_and_rotated_grid_fail():
    far = (30.0, 0.0, ORIGIN_X + 500_000, 0.0, -30.0, ORIGIN_Y)
    with pytest.raises(PipelineStageError) as info:
        pixel_window(AREA, EPSG, GRID, far)
    assert info.value.category == "data_unavailable"
    with pytest.raises(PipelineStageError) as rotated:
        pixel_window(AREA, EPSG, GRID, (30.0, 1.0, ORIGIN_X, 1.0, -30.0, ORIGIN_Y))
    assert rotated.value.category == "internal"


def test_calculate_writes_georeferenced_raster_and_reports_statistics(tmp_path):
    raster = FakeRaster(_grids())
    ctx, result = _calculate(tmp_path, raster)
    assert result.statistics_available and result.valid_pixel_count > 0
    assert result.lst_min <= result.lst_mean <= result.lst_max
    assert result.lst_mean == pytest.approx(305.0 - 273.15 + 1.0, abs=2.5)
    assert result.unit == "degC" and result.nodata_value == -9999.0
    assert result.mask_summary["valid"] == result.valid_pixel_count
    assert sum(result.mask_summary.values()) == result.shape[0] * result.shape[1]
    assert result.mask_summary["outside_aoi"] > 0  # cantos do bbox projetado
    with rasterio.open(result.pixel_grid_ref) as src:
        assert src.crs.to_string() == "EPSG:32613"
        assert src.res == (30.0, 30.0)
        assert src.nodata == -9999.0
        assert src.dtypes[0] == "float32"
        assert src.tags()["data_origin"] == "real"
        data = src.read(1)
    assert int((data != -9999.0).sum()) == result.valid_pixel_count
    assert ctx.record.counts["valid_pixels"] == result.valid_pixel_count
    assert ctx.record.dependency_statuses["mtl"].available
    kinds = {e.source_kind for e in ctx.record.provenance_entries}
    assert {"landsat_asset", "local_computation"} <= kinds
    local = next(e for e in ctx.record.provenance_entries if e.source_kind == "local_computation")
    assert local.details["quality_band"] == "QA_PIXEL"
    assert "radiance_mult_b10" in local.details


def test_calculate_is_deterministic_for_same_scene_and_parameters(tmp_path):
    first = _calculate(tmp_path / "a", FakeRaster(_grids()))[1]
    second = _calculate(tmp_path / "b", FakeRaster(_grids()))[1]
    assert (first.lst_min, first.lst_mean, first.lst_max) == (
        second.lst_min,
        second.lst_mean,
        second.lst_max,
    )
    assert first.mask_summary == second.mask_summary
    with rasterio.open(first.pixel_grid_ref) as a, rasterio.open(second.pixel_grid_ref) as b:
        assert np.array_equal(a.read(1), b.read(1))


def test_calculate_with_no_valid_pixel_reports_statistics_unavailable(tmp_path):
    _, result = _calculate(tmp_path, FakeRaster(_grids(qa_value=1)))
    assert result.valid_pixel_count == 0
    assert result.statistics_available is False
    assert (result.lst_min, result.lst_mean, result.lst_max) == (None, None, None)
    with rasterio.open(result.pixel_grid_ref) as src:
        assert (src.read(1) == -9999.0).all()


def test_access_probe_failures_keep_category_and_record_dependency(tmp_path):
    ctx = RunContext(
        config={}, raster=FakeRaster(_grids(), fetch_error=ToolError("authentication", "401"))
    )
    with pytest.raises(PipelineStageError) as info:
        LstCalculator(ctx).calculate(AREA, _selection(), tmp_path)
    assert info.value.category == "authentication" and info.value.stage == "lst"
    assert ctx.dependency_status("mtl").available is False

    ctx = RunContext(
        config={}, raster=FakeRaster(_grids(), text=mtl_json(K1_CONSTANT_BAND_10=None))
    )
    with pytest.raises(PipelineStageError) as missing:
        LstCalculator(ctx).calculate(AREA, _selection(), tmp_path)
    assert missing.value.category == "data_unavailable"
    assert "K1_CONSTANT_BAND_10" in missing.value.message

    ctx = RunContext(
        config={},
        raster=FakeRaster(_grids(), read_error=ToolError("unavailable", "arquivo pequeno demais")),
    )
    with pytest.raises(PipelineStageError) as small:
        LstCalculator(ctx).calculate(AREA, _selection(), tmp_path)
    assert small.value.category == "source_unavailable"
    assert ctx.dependency_status("landsat_asset").available is False


def test_processed_product_and_missing_grid_are_refused(tmp_path):
    ctx = RunContext(config={}, raster=FakeRaster(_grids()))
    with pytest.raises(PipelineStageError) as processed:
        LstCalculator(ctx).calculate(AREA, _selection(collection="landsat-c2l2-st"), tmp_path)
    assert "ja processado" in processed.value.message
    with pytest.raises(PipelineStageError) as grid:
        LstCalculator(ctx).calculate(AREA, _selection(proj_epsg=None), tmp_path)
    assert grid.value.category == "data_unavailable"


def test_synthetic_scene_is_refused_in_real_mode_and_allowed_only_explicitly(tmp_path):
    scene = _selection(data_origin="synthetic")
    with pytest.raises(PipelineStageError) as info:
        _calculate(tmp_path, FakeRaster(_grids()), scene)
    assert "sinteticos" in info.value.message
    _, result = _calculate(tmp_path, FakeRaster(_grids()), scene, allow_synthetic=True)
    assert result.data_origin == "synthetic"
    with rasterio.open(result.pixel_grid_ref) as src:
        assert "SINTÉTICO" in src.tags()["label"]


def test_synthetic_reader_is_refused_in_real_mode(tmp_path):
    raster = FakeRaster(_grids())
    raster.synthetic = True
    with pytest.raises(PipelineStageError):
        _calculate(tmp_path, raster)
