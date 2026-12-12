"""Teste de integracao com dados reais do Landsat (NFR4.4, NFR5.4, BR3.12). EXECUCAO ADIADA.

Marcador `integration`: fora da suite padrao e da CI. Sem `USGS_TOKEN` (no `.env` ou no
ambiente) o teste e PULADO com o motivo; nunca e dado como aprovado sem rodar. A execucao real
fica para a etapa final de testes de integracao (ADR-011).

Comando: `.venv/bin/python -m pytest tests/integration -m integration -p no:cacheprovider`
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from PIL import Image

from urban_heat_island import cli
from urban_heat_island.config import ENV_USGS_TOKEN, load_config, load_credentials
from urban_heat_island.constants import SYNTHETIC_LABEL
from urban_heat_island.probe import run_probe
from urban_heat_island.wiring import build_context

pytestmark = pytest.mark.integration

REAL_BBOX = ["--bbox", "-105.00", "39.74", "-104.96", "39.78"]
SKIP_REASON = (
    f"{ENV_USGS_TOKEN} ausente: o teste de integracao com dados reais do Landsat esta ADIADO "
    "ate haver o token no .env (ADR-011). Nao foi executado."
)


@pytest.fixture(scope="module")
def credentials():
    found = load_credentials(Path(".env"), os.environ)
    if ENV_USGS_TOKEN not in found:
        pytest.skip(SKIP_REASON)
    return found


def test_probe_reads_real_mtl_and_a_16x16_window(credentials):
    config = load_config({})
    ctx = build_context(config, credentials)
    evidence = run_probe(ctx, config, os.environ)
    assert evidence.error is None, evidence.error
    assert evidence.mtl_coefficients_ok
    assert evidence.window_shape == (1, 16, 16)


def test_full_cut_over_real_scene_exits_0_with_valid_outputs(credentials, tmp_path, capsys):
    out = tmp_path / "output"
    code = cli.main([*REAL_BBOX, "--output-dir", str(out)])
    captured = capsys.readouterr()
    assert code == 0, captured.err
    with Image.open(out / "lst_temperature.png") as image:
        assert image.size == (1200, 900)
        assert image.text["data_origin"] == "real"
    summary = (out / "run_summary.md").read_text(encoding="utf-8")
    assert "`detail_status`: skeleton_completed" in summary
    assert "`data_origin`: real" in summary
    assert "peak_memory_mb" in summary
    assert SYNTHETIC_LABEL not in summary
