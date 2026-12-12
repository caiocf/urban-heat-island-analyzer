"""Testes do OutputWriter: PNG, resumo, escrita atomica, limpeza e .gitignore (BR4.10, BR5.x)."""

from __future__ import annotations

import os
import shutil
import subprocess
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import pytest
import rasterio
from PIL import Image
from rasterio.transform import from_origin

from urban_heat_island.aoi import DateWindow, area_from_bbox
from urban_heat_island.constants import SYNTHETIC_LABEL
from urban_heat_island.context import RunContext
from urban_heat_island.errors import PipelineStageError
from urban_heat_island.lst import LstRaster
from urban_heat_island.outcome import decide_outcome
from urban_heat_island.outputs import (
    METHOD_NOTE,
    OutputWriter,
    png_footer,
    png_title,
    write_atomic,
)
from urban_heat_island.redaction import SensitiveValue, clear_registered_secrets
from urban_heat_island.scene import SceneSelection

AREA = area_from_bbox((-105.00, 39.74, -104.96, 39.78))
REFERENCE = date(2026, 12, 11)
BR54_FIELDS = (
    "summary_id",
    "run_id",
    "area_bbox",
    "scene_id",
    "acquired_at",
    "reference_date",
    "initial_window",
    "fallback_window",
    "selected_window",
    "cloud_cover",
    "valid_pixel_count",
    "statistics_available",
    "mask_summary",
    "lst_min",
    "lst_mean",
    "lst_max",
    "step_timings",
    "total_duration_seconds",
    "timeout_policy",
    "retry_policy",
    "files",
    "detail_status",
    "failure_stage",
    "failure_message",
    "method_note",
)


@pytest.fixture(autouse=True)
def _clean_registry():
    clear_registered_secrets()
    yield
    clear_registered_secrets()


def _scene(origin="real", scene_id="LC09_TEST") -> SceneSelection:
    return SceneSelection(
        scene_id=scene_id,
        platform="LANDSAT_9",
        collection="landsat-c2l1",
        provider="USGS LandsatLook",
        acquired_at=datetime(2026, 12, 2, 17, 43, tzinfo=UTC),
        cloud_cover=4.0,
        reference_date=REFERENCE,
        initial_window=DateWindow(date(2026, 11, 26), REFERENCE),
        fallback_window=DateWindow(date(2026, 11, 12), REFERENCE),
        selected_window="initial",
        asset_hrefs={},
        calibration_ref=None,  # type: ignore[arg-type]
        data_origin=origin,
    )


def _lst(tmp_path: Path, *, valid=True, origin="real") -> LstRaster:
    data = np.full((30, 40), -9999.0, dtype="float32")
    if valid:
        data[5:25, 5:35] = np.linspace(20.0, 40.0, 30, dtype="float32")
    path = tmp_path / "work" / "r" / "lst_celsius.tif"
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=30,
        width=40,
        count=1,
        dtype="float32",
        crs="EPSG:32613",
        transform=from_origin(500000, 4400000, 30, 30),
        nodata=-9999.0,
    ) as dst:
        dst.write(data, 1)
    count = 600 if valid else 0
    return LstRaster(
        lst_id="lst-1",
        pixel_grid_ref=path,
        crs="EPSG:32613",
        resolution=(30.0, 30.0),
        unit="degC",
        nodata_value=-9999.0,
        valid_pixel_count=count,
        statistics_available=valid,
        lst_min=20.0 if valid else None,
        lst_mean=30.0 if valid else None,
        lst_max=40.0 if valid else None,
        mask_summary={"valid": count, "fill": 1200 - count},
        reference="LC09_TEST",
        data_origin=origin,
        shape=(30, 40),
    )


def _ctx() -> RunContext:
    ctx = RunContext(config={})
    ctx.record.step_timings.update({"aoi": 0.01, "lst": 1.5})
    return ctx


def _write(out, tmp_path, *, outcome=None, scene="default", lst="default", failure=None, **kw):
    scene = _scene() if scene == "default" else scene
    lst = _lst(tmp_path) if lst == "default" else lst
    outcome = outcome or decide_outcome(valid_pixel_count=getattr(lst, "valid_pixel_count", None))
    writer = OutputWriter(out, allow_synthetic=kw.pop("allow_synthetic", False))
    return writer.write(
        outcome=outcome,
        ctx=kw.pop("ctx", None) or _ctx(),
        area=AREA,
        reference_date=REFERENCE,
        scene=scene,
        lst=lst,
        failure=failure,
        data_origin=kw.pop("data_origin", "real"),
    )


# --- escrita atomica --------------------------------------------------------------------------


def test_write_atomic_replaces_file_and_leaves_no_temp(tmp_path):
    target = tmp_path / "a.txt"
    write_atomic(target, "um")
    write_atomic(target, b"dois")
    assert target.read_bytes() == b"dois"
    assert [p.name for p in tmp_path.iterdir()] == ["a.txt"]


def test_write_atomic_failure_keeps_previous_good_file_and_removes_temp(tmp_path, monkeypatch):
    target = tmp_path / "run_summary.md"
    write_atomic(target, "bom")

    def boom(src, dst):
        raise OSError("disco cheio")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        write_atomic(target, "novo")
    monkeypatch.undo()
    assert target.read_text() == "bom"
    assert [p.name for p in tmp_path.iterdir()] == ["run_summary.md"]


# --- sucesso ----------------------------------------------------------------------------------


def test_success_writes_png_1200x900_with_run_id_and_summary_with_all_fields(tmp_path):
    out = tmp_path / "output"
    ctx = _ctx()
    result = _write(out, tmp_path, ctx=ctx)
    png = out / "lst_temperature.png"
    with Image.open(png) as image:
        assert image.size == (1200, 900)
        assert image.text["run_id"] == ctx.run_id
        assert image.text["data_origin"] == "real"
    text = (out / "run_summary.md").read_text(encoding="utf-8")
    for field in BR54_FIELDS:
        assert f"`{field}`" in text, field
    assert "20.00 °C" in text and "40.00 °C" in text and "30.00 °C" in text
    assert METHOD_NOTE in text
    assert "skeleton_completed" in text and "indisponível" in text  # failure_stage vazio
    assert "SINTÉTICO" not in text
    assert set(result.sections_written) == {"png", "summary"}
    assert png in result.files and out / "run_summary.md" in result.files


def test_output_dir_gets_internal_gitignore_once(tmp_path):
    out = tmp_path / "saida" / "nova"
    _write(out, tmp_path)
    guard = out / ".gitignore"
    assert guard.read_text() == "*\n"
    guard.write_text("# personalizado\n")
    _write(out, tmp_path)
    assert guard.read_text() == "# personalizado\n"


@pytest.mark.skipif(shutil.which("git") is None, reason="git indisponivel")
def test_custom_output_dir_is_ignored_by_git(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    out = repo / "minha-saida"
    _write(out, tmp_path)
    for name in ("lst_temperature.png", "run_summary.md"):
        done = subprocess.run(["git", "check-ignore", "-q", f"minha-saida/{name}"], cwd=repo)
        assert done.returncode == 0, name


# --- sem pixel valido e falha de etapa ---------------------------------------------------------


def test_no_valid_pixels_writes_only_summary_and_removes_old_png(tmp_path):
    out = tmp_path / "output"
    out.mkdir()
    (out / "lst_temperature.png").write_bytes(b"png de execucao anterior")
    result = _write(out, tmp_path, lst=_lst(tmp_path, valid=False))
    assert not (out / "lst_temperature.png").exists()
    text = (out / "run_summary.md").read_text(encoding="utf-8")
    assert "no_valid_pixels" in text
    assert "`statistics_available`: false" in text
    assert text.count("indisponível") >= 3  # min, media e max: nunca preenchidos
    assert result.sections_written == ["summary"]
    assert any("removido" in note for note in result.notes)


def test_stage_failure_summary_has_stage_and_sanitized_message_and_no_png(tmp_path):
    out = tmp_path / "output"
    out.mkdir()
    (out / "lst_temperature.png").write_bytes(b"antigo")
    token = SensitiveValue("tok-isca-123456789")
    error = PipelineStageError(
        "scene-selection", "data_unavailable", f"falhou com {token.reveal()} no caminho"
    )
    outcome = decide_outcome(failed_stage=error.stage)
    _write(out, tmp_path, outcome=outcome, scene=None, lst=None, failure=error)
    text = (out / "run_summary.md").read_text(encoding="utf-8")
    assert "`failure_stage`: scene-selection" in text
    assert "stage_error" in text
    assert "tok-isca-123456789" not in text
    assert "`scene_id`: indisponível" in text and "`mask_summary`: indisponível" in text
    assert not (out / "lst_temperature.png").exists()


def test_unwritable_output_dir_fails_naming_the_path(tmp_path):
    blocker = tmp_path / "arquivo"
    blocker.write_text("nao e pasta")
    with pytest.raises(PipelineStageError) as info:
        _write(blocker / "saida", tmp_path)
    assert info.value.stage == "write-outputs"
    assert info.value.category == "source_unavailable"
    assert "arquivo" in info.value.message


# --- rotulos sinteticos ------------------------------------------------------------------------


def test_synthetic_outputs_carry_the_label_everywhere(tmp_path):
    out = tmp_path / "output"
    scene = _scene("synthetic", "SYNTHETIC-DEMO")
    _write(
        out,
        tmp_path,
        scene=scene,
        lst=_lst(tmp_path, origin="synthetic"),
        allow_synthetic=True,
        data_origin="synthetic",
    )
    text = (out / "run_summary.md").read_text(encoding="utf-8")
    assert SYNTHETIC_LABEL in text
    assert "`data_origin`: synthetic" in text
    assert "`scene_id`: SYNTHETIC-DEMO" in text
    with Image.open(out / "lst_temperature.png") as image:
        assert SYNTHETIC_LABEL in image.text["Title"]
        assert image.text["data_origin"] == "synthetic"
    assert SYNTHETIC_LABEL in png_title("SYNTHETIC-DEMO", None, "synthetic")
    assert SYNTHETIC_LABEL in png_footer(AREA.bbox, "run-1", "synthetic")


def test_real_labels_have_no_synthetic_marker():
    assert SYNTHETIC_LABEL not in png_title("LC09_X", datetime(2026, 1, 2, tzinfo=UTC), "real")
    assert SYNTHETIC_LABEL not in png_footer(AREA.bbox, "run-1", "real")


def test_real_mode_writer_refuses_synthetic_data(tmp_path):
    out = tmp_path / "output"
    with pytest.raises(PipelineStageError) as by_origin:
        _write(out, tmp_path, data_origin="synthetic")
    assert "sinteticos" in by_origin.value.message
    with pytest.raises(PipelineStageError):
        _write(out, tmp_path, scene=_scene("synthetic"))
    assert not out.exists()
