"""Testes sem rede da sonda de acesso real (BR3.12): catalogo gravado, MTL e janela simulados."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
import pytest

from helpers import make_item, mtl_json
from urban_heat_island.config import load_config
from urban_heat_island.context import RunContext
from urban_heat_island.errors import PipelineStageError, ToolError
from urban_heat_island.mtl import parse_mtl
from urban_heat_island.probe import format_report, main, run_probe
from urban_heat_island.redaction import clear_registered_secrets

TOKEN = "tok-probe-abcdef-987654"
TODAY = datetime(2026, 12, 11, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _clean_registry():
    clear_registered_secrets()
    yield
    clear_registered_secrets()


class FakeTools:
    def __init__(self, items=None, error=None):
        self.items, self.error, self.calls = items, error, []

    def call(self, server, tool, arguments):
        self.calls.append((server, tool, dict(arguments)))
        if self.error:
            raise self.error
        return {"items": self.items, "sources": [], "partial": False}


class FakeRaster:
    def __init__(self, text=None, window=None, text_error=None, window_error=None):
        self.text = mtl_json() if text is None else text
        self.window = np.zeros((1, 16, 16), dtype=np.uint16) if window is None else window
        self.text_error, self.window_error = text_error, window_error
        self.fetched, self.read = [], []

    def fetch_text(self, href):
        self.fetched.append(href)
        if self.text_error:
            raise self.text_error
        return self.text

    def read_window(self, href, window, bands):
        self.read.append((href, dict(window), list(bands)))
        if self.window_error:
            raise self.window_error
        return self.window


def _setup(tmp_path, *, with_token=True, tools=None, raster=None):
    env = tmp_path / ".env"
    if with_token:
        env.write_text(f"USGS_TOKEN={TOKEN}\n", encoding="utf-8")
    toml = tmp_path / "c.toml"
    toml.write_text(f'[run]\nenv_file = "{env}"\n[backend]\nstac = "direct"\n', encoding="utf-8")
    config = load_config({}, toml)
    ctx = RunContext(
        config=config.to_mapping(),
        tools=tools or FakeTools([make_item()]),
        raster=raster or FakeRaster(),
        sleep=lambda s: None,
    )
    return ctx, config


def test_probe_success_records_real_keys_and_window(tmp_path):
    ctx, config = _setup(tmp_path)
    evidence = run_probe(ctx, config, {}, today=TODAY)
    assert evidence.error is None
    assert evidence.scene_id == "LC09_L1TP_034032_20261202_20261202_02_T1"
    assert evidence.cloud_cover_property == "eo:cloud_cover"
    assert evidence.mtl_asset_key == "MTL.json" and "lwir11" in evidence.real_asset_keys
    assert evidence.window_shape == (1, 16, 16) and evidence.mtl_coefficients_ok
    assert [s[0] for s in evidence.steps] == ["catalogo", "credencial", "mtl", "janela"]
    report = format_report(evidence)
    assert "SUCESSO" in report and TOKEN not in report
    # a janela fica no centro da cena, com o shape do item
    window = ctx.raster.read[0][1]
    assert window["col_off"] == 7791 // 2 - 8 and window["row_off"] == 7901 // 2 - 8
    assert (
        ctx.dependency_status("mtl").available and ctx.dependency_status("landsat_asset").available
    )
    assert ctx.tools.calls[0][1] == "stac_search_multi"
    assert ctx.tools.calls[0][2]["collections"] == ["landsat-c2l1"]


def test_probe_stops_without_credential_naming_variables_only(tmp_path):
    ctx, config = _setup(tmp_path, with_token=False)
    evidence = run_probe(ctx, config, {}, today=TODAY)
    assert evidence.failed_step == "credencial" and evidence.scene_id is not None
    assert "USGS_TOKEN" in evidence.error and ".env.example" in evidence.error
    assert ctx.raster.fetched == [] and ctx.raster.read == []
    assert ctx.dependency_status("credential").available is False
    assert "FALHA" in format_report(evidence)


def test_probe_authentication_failure_on_mtl_is_reported_sanitized(tmp_path):
    error = ToolError("authentication", f"redirecionado ao login; Bearer {TOKEN}", http_status=302)
    ctx, config = _setup(tmp_path, raster=FakeRaster(text_error=error))
    evidence = run_probe(ctx, config, {}, today=TODAY)
    assert evidence.failed_step == "mtl" and "authentication" in evidence.error
    assert TOKEN not in format_report(evidence)
    assert ctx.raster.read == []


def test_probe_read_failure_reports_gdal_text_and_category(tmp_path):
    error = ToolError("unavailable", "asset is too small to be a valid TIFF")
    ctx, config = _setup(tmp_path, raster=FakeRaster(window_error=error))
    evidence = run_probe(ctx, config, {}, today=TODAY)
    assert evidence.failed_step == "janela" and "too small" in evidence.error
    assert "source_unavailable" in evidence.error


def test_probe_wrong_window_shape_fails(tmp_path):
    ctx, config = _setup(tmp_path, raster=FakeRaster(window=np.zeros((1, 4, 4), dtype=np.uint16)))
    evidence = run_probe(ctx, config, {}, today=TODAY)
    assert evidence.failed_step == "janela" and "(1, 4, 4)" in evidence.error


@pytest.mark.parametrize(
    "item",
    [
        make_item(asset_keys=["red", "nir08", "lwir11", "qa_pixel"]),  # sem MTL.json
        make_item(cloud=None),
    ],
)
def test_probe_catalog_differs_from_constants(tmp_path, item):
    ctx, config = _setup(tmp_path, tools=FakeTools([item]))
    evidence = run_probe(ctx, config, {}, today=TODAY)
    assert evidence.failed_step == "catalogo" and "ASSET_KEYS" in evidence.error


def test_probe_no_scene_and_catalog_unreachable(tmp_path):
    ctx, config = _setup(tmp_path, tools=FakeTools([make_item(platform="LANDSAT_7")]))
    assert "nenhuma cena" in run_probe(ctx, config, {}, today=TODAY).error
    down = FakeTools(error=ToolError("upstream", "503"))
    ctx, config = _setup(tmp_path, tools=down)
    evidence = run_probe(ctx, config, {}, today=TODAY)
    assert evidence.failed_step == "catalogo" and "source_unavailable" in evidence.error
    assert len(down.calls) == 3  # tentativas da politica


# --- parse_mtl ---------------------------------------------------------------------------


def test_parse_mtl_reads_coefficients():
    coeffs = parse_mtl(mtl_json())
    assert coeffs.k1_constant_b10 == 774.8853 and coeffs.sun_elevation_deg == 25.59819699
    assert coeffs.reflectance_add_b4 == -0.1


@pytest.mark.parametrize(
    ("text", "needle"),
    [
        (mtl_json(RADIANCE_MULT_BAND_10=None), "RADIANCE_MULT_BAND_10"),
        (mtl_json(K2_CONSTANT_BAND_10="abc"), "K2_CONSTANT_BAND_10"),
        (mtl_json(SUN_ELEVATION="nan"), "SUN_ELEVATION"),
        (mtl_json(K1_CONSTANT_BAND_10="-1"), "K1"),
        (mtl_json(SUN_ELEVATION="95"), "SUN_ELEVATION"),
        ('{"outra": 1}', "LANDSAT_METADATA_FILE"),
        ("<html>login</html>", "JSON"),
    ],
)
def test_parse_mtl_rejects_invalid(text, needle):
    with pytest.raises(PipelineStageError) as info:
        parse_mtl(text)
    assert needle in info.value.message


def test_main_reports_startup_failure_without_credentials(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GDAL_HTTP_UNSAFESSL", "YES")
    assert main([]) == 1
    assert "GDAL_HTTP_UNSAFESSL" in capsys.readouterr().err
