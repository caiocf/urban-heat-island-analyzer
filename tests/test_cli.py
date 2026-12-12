"""Testes do PipelineCli: codigos de saida, precedencia, fluxo com portas simuladas e demo."""

from __future__ import annotations

import re
import socket
import subprocess
import sys
from datetime import date

import numpy as np
import pytest
import rasterio
from PIL import Image

from helpers import make_item
from test_lst import _dn_for_bt, _dn_for_reflectance
from urban_heat_island import cli
from urban_heat_island.config import ENV_USGS_TOKEN
from urban_heat_island.constants import SYNTHETIC_LABEL
from urban_heat_island.context import RunContext
from urban_heat_island.errors import ToolError
from urban_heat_island.outcome import EXIT_CODES, decide_outcome
from urban_heat_island.redaction import clear_registered_secrets

TOKEN = "tok-cli-isca-0123456789"
BBOX = ["--bbox", "-105.00", "39.74", "-104.98", "39.76"]
COVERING = {
    "type": "Polygon",
    "coordinates": [
        [[-107.1, 39.2], [-104.4, 39.2], [-104.4, 41.4], [-107.1, 41.4], [-107.1, 39.2]]
    ],
}


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    clear_registered_secrets()
    monkeypatch.chdir(tmp_path)  # sem .env na pasta de trabalho
    yield
    clear_registered_secrets()


class FakeTools:
    def __init__(self, items=None, error=None):
        self.items, self.error, self.calls = items or [], error, 0

    def call(self, server, tool, arguments):
        self.calls += 1
        if self.error:
            raise self.error
        return {"items": self.items, "sources": [], "partial": False}


class ConstRaster:
    """Raster simulado so em teste: valores constantes por ativo, sem arquivo e sem rede."""

    def __init__(self, qa=0, fetch_error=None):
        from helpers import mtl_json

        self.values = {
            "lwir11": _dn_for_bt(306.0),
            "red": _dn_for_reflectance(0.10, 4),
            "nir08": _dn_for_reflectance(0.32, 5),
            "qa_pixel": qa,
        }
        self.text, self.fetch_error = mtl_json(), fetch_error

    def fetch_text(self, href):
        if self.fetch_error:
            raise self.fetch_error
        return self.text

    def read_window(self, href, window, bands):
        key = next(k for k in self.values if href.reveal().endswith(f"_{k}.TIF"))
        shape = (1, int(window["height"]), int(window["width"]))
        return np.full(shape, self.values[key], dtype=np.uint16)


def _factory(tools=None, raster=None):
    def make(config, credentials):
        return RunContext(
            config=config.to_mapping(),
            timeout_policy=config.timeout_policy,
            retry_policy=config.retry_policy,
            tools=tools if tools is not None else FakeTools([make_item(geometry=COVERING)]),
            raster=raster if raster is not None else ConstRaster(),
            sleep=lambda _s: None,
        )

    return make


def _run(argv, *, env=None, factory=None):
    return cli.main(argv, environ=env or {}, context_factory=factory or _factory())


# --- ajuda, versao e uso invalido -------------------------------------------------------------


def test_help_documents_options_and_exit_codes(capsys):
    assert cli.main(["--help"]) == 0
    text = capsys.readouterr().out
    for option in ("--bbox", "--geojson", "--reference-date", "--config", "--output-dir"):
        assert option in text
    assert "--demo-synthetic" in text
    for code in ("0 ", "1 ", "2 ", "3 "):
        assert f"  {code}" in text
    assert "reservado" in text


def test_exit_codes_table_is_fixed():
    assert EXIT_CODES == {
        "success": 0,
        "stage_failure": 1,
        "invalid_usage_or_area": 2,
        "partial_similarity_incomplete": 3,
    }


@pytest.mark.parametrize(
    ("argv", "fragment"),
    [
        (["--bbox", "-105", "39.7", "-104.9", "39.8", "--geojson", "a.json"], "--bbox e --geojson"),
        (["--bbox", "-105", "39.7", "-104.9", "91"], "latitude norte"),
        (["--bbox", "-104.9", "39.7", "-105", "39.8"], "longitude oeste"),
        (["--geojson", "nao-existe.geojson"], "nao encontrado"),
        (["--reference-date", "2999-01-01"], "reference-date"),
        (["--reference-date", "ontem"], "formato invalido"),
        (["--config", "nao-existe.toml"], "nao encontrado"),
    ],
)
def test_invalid_usage_exits_2_writes_nothing_and_names_the_problem(
    argv, fragment, tmp_path, capsys
):
    out = tmp_path / "saida"
    code = _run([*argv, "--output-dir", str(out)])
    captured = capsys.readouterr()
    assert code == 2
    assert fragment in captured.err
    assert not out.exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == []


def test_unknown_option_exits_2_without_files(tmp_path, capsys):
    assert _run(["--nao-existe"]) == 2
    assert "unrecognized arguments" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_unsafe_gdal_environment_is_invalid_usage(tmp_path):
    assert _run(BBOX, env={"GDAL_HTTP_UNSAFESSL": "YES"}) == 2
    assert list(tmp_path.iterdir()) == []


# --- precedencia do desfecho ------------------------------------------------------------------


def test_outcome_precedence_invalid_input_stage_error_no_pixels_success():
    assert decide_outcome(invalid_input=True, failed_stage="aoi").detail_status == "invalid_input"
    assert decide_outcome(failed_stage="lst", valid_pixel_count=0).detail_status == "stage_error"
    assert decide_outcome(valid_pixel_count=0).detail_status == "no_valid_pixels"
    success = decide_outcome(valid_pixel_count=5)
    assert (success.detail_status, success.similarity_status, success.exit_code) == (
        "skeleton_completed",
        None,
        0,
    )
    assert decide_outcome(valid_pixel_count=0).exit_code == 1


# --- execucao real com portas simuladas -------------------------------------------------------


def test_real_flow_with_simulated_ports_writes_png_and_summary_and_exits_0(tmp_path, capsys):
    out = tmp_path / "output"
    code = _run(
        [*BBOX, "--reference-date", "2026-12-11", "--output-dir", str(out)],
        env={ENV_USGS_TOKEN: TOKEN},
    )
    captured = capsys.readouterr()
    assert code == 0, captured.err
    with Image.open(out / "lst_temperature.png") as image:
        assert image.size == (1200, 900)
        assert image.text["data_origin"] == "real"
    summary = (out / "run_summary.md").read_text(encoding="utf-8")
    assert "`detail_status`: skeleton_completed" in summary
    assert "`data_origin`: real" in summary
    assert "`scene_id`: LC09_L1TP_034032_20261202_20261202_02_T1" in summary
    assert "`selected_window`: initial" in summary
    assert "2026-11-26 a 2026-12-11" in summary
    assert "SINTÉTICO" not in summary
    assert (out / "run.log").exists() and (out / ".gitignore").read_text() == "*\n"
    work = list((out / "work").glob("*/lst_celsius.tif"))
    assert len(work) == 1
    with rasterio.open(work[0]) as src:
        assert src.tags()["data_origin"] == "real"
    for text in (
        summary,
        (out / "run.log").read_text(encoding="utf-8"),
        captured.out,
        captured.err,
    ):
        assert TOKEN not in text
    assert SYNTHETIC_LABEL not in captured.out + captured.err


def test_real_mode_without_credentials_exits_1_with_actionable_message_and_no_fallback(
    tmp_path, capsys
):
    out = tmp_path / "output"
    tools = FakeTools([make_item(geometry=COVERING)])
    code = _run([*BBOX, "--output-dir", str(out)], factory=_factory(tools=tools))
    captured = capsys.readouterr()
    assert code == 1
    assert "USGS_TOKEN" in captured.err and ".env.example" in captured.err
    assert "ers.cr.usgs.gov/register" in captured.err
    assert tools.calls == 0  # falha antes de qualquer acesso a rede
    assert not (out / "lst_temperature.png").exists()
    summary = (out / "run_summary.md").read_text(encoding="utf-8")
    assert "`data_origin`: real" in summary
    assert "`failure_stage`: lst" in summary and "USGS_TOKEN" in summary
    assert "SYNTHETIC" not in summary and "SINTÉTICO" not in summary
    assert "2026-" in summary  # reference_date e janelas constam mesmo sem cena (BR2.8)


def test_no_eligible_scene_exits_1_and_summary_keeps_reference_and_windows(tmp_path, capsys):
    out = tmp_path / "output"
    code = _run(
        [*BBOX, "--reference-date", "2026-12-11", "--output-dir", str(out)],
        env={ENV_USGS_TOKEN: TOKEN},
        factory=_factory(tools=FakeTools([])),
    )
    assert code == 1
    assert "nenhuma cena" in capsys.readouterr().err
    summary = (out / "run_summary.md").read_text(encoding="utf-8")
    assert "`failure_stage`: scene-selection" in summary
    assert "2026-11-26 a 2026-12-11" in summary and "2026-11-12 a 2026-12-11" in summary
    assert "`reference_date`: 2026-12-11" in summary
    assert not (out / "lst_temperature.png").exists()


def test_no_valid_pixels_exits_1_with_summary_only(tmp_path, capsys):
    out = tmp_path / "output"
    out.mkdir()
    (out / "lst_temperature.png").write_bytes(b"antigo")
    code = _run(
        [*BBOX, "--output-dir", str(out)],
        env={ENV_USGS_TOKEN: TOKEN},
        factory=_factory(raster=ConstRaster(qa=1)),
    )
    assert code == 1
    assert "nenhum pixel válido" in capsys.readouterr().err
    assert not (out / "lst_temperature.png").exists()
    summary = (out / "run_summary.md").read_text(encoding="utf-8")
    assert "`detail_status`: no_valid_pixels" in summary
    assert "`statistics_available`: false" in summary


def test_authentication_failure_in_stage_lst_exits_1_and_hides_the_token(tmp_path, capsys):
    out = tmp_path / "output"
    error = ToolError("authentication", f"401 com {TOKEN}")
    code = _run(
        [*BBOX, "--output-dir", str(out)],
        env={ENV_USGS_TOKEN: TOKEN},
        factory=_factory(raster=ConstRaster(fetch_error=error)),
    )
    captured = capsys.readouterr()
    assert code == 1
    assert "Erro [lst]" in captured.err
    summary = (out / "run_summary.md").read_text(encoding="utf-8")
    assert "`failure_stage`: lst" in summary
    for text in (summary, captured.out, captured.err, (out / "run.log").read_text()):
        assert TOKEN not in text


def test_unexpected_error_becomes_internal_stage_error_without_traceback(tmp_path, capsys):
    out = tmp_path / "output"
    tools = FakeTools(error=RuntimeError(f"explodiu com {TOKEN}"))
    code = _run(
        [*BBOX, "--output-dir", str(out)],
        env={ENV_USGS_TOKEN: TOKEN},
        factory=_factory(tools=tools),
    )
    captured = capsys.readouterr()
    assert code == 1
    assert "Traceback" not in captured.err and TOKEN not in captured.err
    summary = (out / "run_summary.md").read_text(encoding="utf-8")
    assert "`failure_stage`: scene-selection" in summary and TOKEN not in summary
    assert "inesperado" in summary


def test_unwritable_output_dir_exits_1_naming_the_path(tmp_path, capsys):
    blocker = tmp_path / "arquivo"
    blocker.write_text("x")
    code = _run([*BBOX, "--output-dir", str(blocker / "saida")], env={ENV_USGS_TOKEN: TOKEN})
    assert code == 1
    assert "arquivo" in capsys.readouterr().err


def test_real_mode_refuses_synthetic_port_and_never_falls_back(tmp_path, capsys):
    out = tmp_path / "output"
    raster = ConstRaster()
    raster.synthetic = True
    code = _run(
        [*BBOX, "--output-dir", str(out)],
        env={ENV_USGS_TOKEN: TOKEN},
        factory=_factory(raster=raster),
    )
    assert code == 1
    assert "sinteticos" in capsys.readouterr().err
    assert not (out / "lst_temperature.png").exists()


def test_real_path_does_not_load_the_synthetic_generator():
    code = (
        "import sys, urban_heat_island.cli as c; "
        "c.main(['--bbox','1','1','0','0']); "
        "assert 'urban_heat_island.demo_synthetic' not in sys.modules"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


# --- modo de demonstracao sintetica -------------------------------------------------------------


def _stats(summary: str) -> tuple[str, str, str]:
    found = [re.search(rf"`{name}`: (.+)", summary) for name in ("lst_min", "lst_mean", "lst_max")]
    assert all(found)
    return tuple(match.group(1) for match in found if match)  # type: ignore[return-value]


@pytest.fixture
def no_network(monkeypatch):
    def refuse(self, *args, **kwargs):
        raise AssertionError("o modo sintetico nao pode abrir conexao de rede")

    monkeypatch.setattr(socket.socket, "connect", refuse)


def _forbid_credentials(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("o modo sintetico nao le credenciais nem o .env")

    monkeypatch.setattr(cli, "load_credentials", refuse)


def test_demo_synthetic_labels_every_output_and_needs_no_network_or_credentials(
    tmp_path, capsys, monkeypatch, no_network
):
    _forbid_credentials(monkeypatch)
    (tmp_path / ".env").write_text("USGS_TOKEN=nao-deve-ser-lido\n")
    out = tmp_path / "output"
    code = cli.main(
        [*BBOX, "--reference-date", "2026-12-11", "--output-dir", str(out), "--demo-synthetic"],
        environ={},
    )
    captured = capsys.readouterr()
    assert code == 0, captured.err
    assert SYNTHETIC_LABEL in captured.out and SYNTHETIC_LABEL in captured.err
    summary = (out / "run_summary.md").read_text(encoding="utf-8")
    assert SYNTHETIC_LABEL in summary
    assert "`data_origin`: synthetic" in summary
    assert "`scene_id`: SYNTHETIC-DEMO" in summary
    assert "(data_origin: synthetic)" in summary  # procedencia
    assert "`detail_status`: skeleton_completed" in summary
    with Image.open(out / "lst_temperature.png") as image:
        assert image.size == (1200, 900)
        assert SYNTHETIC_LABEL in image.text["Title"]
        assert image.text["data_origin"] == "synthetic"
        assert image.text["scene_id"] == "SYNTHETIC-DEMO"
    log = (out / "run.log").read_text(encoding="utf-8")
    assert SYNTHETIC_LABEL in log
    work = next((out / "work").glob("*/lst_celsius.tif"))
    with rasterio.open(work) as src:
        assert src.tags()["data_origin"] == "synthetic"
        assert SYNTHETIC_LABEL in src.tags()["label"]
    assert "nao-deve-ser-lido" not in summary + log


def test_demo_synthetic_is_deterministic_and_real_values_are_plausible(tmp_path, capsys):
    results = []
    for name in ("a", "b"):
        out = tmp_path / name
        argv = [*BBOX, "--reference-date", "2026-12-11", "--output-dir", str(out)]
        assert cli.main([*argv, "--demo-synthetic"], environ={}) == 0
        results.append(_stats((out / "run_summary.md").read_text(encoding="utf-8")))
    assert results[0] == results[1]
    low, mean, high = (float(r.split()[0]) for r in results[0])
    assert 15.0 < low <= mean <= high < 50.0


def test_demo_synthetic_is_never_the_default(tmp_path, capsys):
    out = tmp_path / "output"
    code = _run([*BBOX, "--output-dir", str(out)], factory=_factory(tools=FakeTools([])))
    assert code == 1  # sem credencial: falha, sem alternativa sintetica
    summary = (out / "run_summary.md").read_text(encoding="utf-8")
    assert "SYNTHETIC" not in summary and "SINTÉTICO" not in summary


def test_demo_synthetic_generator_unit(tmp_path):
    from urban_heat_island.aoi import area_from_bbox
    from urban_heat_island.demo_synthetic import (
        SyntheticRasterReader,
        synthetic_mtl_text,
        synthetic_scene,
    )
    from urban_heat_island.mtl import parse_mtl
    from urban_heat_island.redaction import SensitiveUrl

    area = area_from_bbox((-105.00, 39.74, -104.98, 39.76))
    scene = synthetic_scene(area, date(2026, 12, 11))
    assert scene.scene_id == "SYNTHETIC-DEMO" and scene.data_origin == "synthetic"
    assert scene.acquired_at is None and scene.cloud_cover is None
    parse_mtl(synthetic_mtl_text())
    reader = SyntheticRasterReader(scene)
    assert reader.synthetic is True
    rows, cols = scene.proj_shape
    window = {"col_off": 0, "row_off": 0, "width": 5, "height": 4}
    data = reader.read_window(scene.asset_hrefs["lwir11"], window, [1])
    assert data.shape == (1, 4, 5) and data.dtype == np.uint16
    again = SyntheticRasterReader(scene).read_window(scene.asset_hrefs["lwir11"], window, [1])
    assert np.array_equal(data, again)
    with pytest.raises(ToolError):
        reader.read_window(scene.asset_hrefs["lwir11"], {**window, "col_off": cols}, [1])
    with pytest.raises(ToolError):
        reader.read_window(SensitiveUrl("synthetic://SYNTHETIC-DEMO/outro"), window, [1])
    with pytest.raises(ToolError):
        reader.fetch_text(scene.asset_hrefs["lwir11"])
    assert rows > 0
