from pathlib import Path

import numpy as np
import rasterio
from PIL import Image

from urban_heat_island.cli import main

EXAMPLE = (
    Path(__file__).resolve().parents[1] / "examples/sao-paulo-landsat/2025-09-02-ibirapuera.tif"
)


def test_real_local_geotiff_creates_map_and_preserves_data(tmp_path):
    output = tmp_path / "maps"
    code = main(
        [
            "--temperature-geotiff",
            str(EXAMPLE),
            "--area-name",
            "Ibirapuera, São Paulo",
            "--output-dir",
            str(output),
        ],
        environ={},
    )
    assert code == 0
    with Image.open(output / "lst_temperature.png") as png:
        assert png.text["data_origin"] == "real"
        assert "Ibirapuera" in png.text["Title"] and "2025-09-02" in png.text["Title"]
    summary = (output / "run_summary.md").read_text(encoding="utf-8")
    assert "`area_name`: Ibirapuera, São Paulo" in summary
    assert "`valid_pixel_count`: 20850" in summary
    assert "`lst_mean`: 28.39 °C" in summary
    assert "importada de um GeoTIFF local" in summary

    (exported,) = output.glob("work/*/lst_celsius.tif")
    with rasterio.open(EXAMPLE) as original, rasterio.open(exported) as raster:
        assert original.transform == raster.transform
        assert np.array_equal(original.read(1), raster.read(1))


def test_local_geotiff_rejects_synthetic_and_conflicting_modes(tmp_path):
    synthetic = tmp_path / "synthetic.tif"
    with rasterio.open(EXAMPLE) as src, rasterio.open(synthetic, "w", **src.profile) as dst:
        dst.write(src.read(1), 1)
        dst.update_tags(units="celsius", data_origin="synthetic")

    output = tmp_path / "maps"
    assert (
        main(["--temperature-geotiff", str(synthetic), "--output-dir", str(output)], environ={})
        == 2
    )
    assert not output.exists()
    assert main(["--temperature-geotiff", str(EXAMPLE), "--demo-synthetic"], environ={}) == 2
