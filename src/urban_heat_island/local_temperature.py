"""Importa um GeoTIFF de temperatura já convertida para graus Celsius."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import numpy as np
import rasterio
from rasterio.errors import RasterioError
from rasterio.mask import mask
from rasterio.warp import transform_bounds, transform_geom

from urban_heat_island.aoi import AreaDefinition
from urban_heat_island.constants import DATA_ORIGIN_REAL, DATA_ORIGIN_SYNTHETIC
from urban_heat_island.context import RunContext
from urban_heat_island.errors import PipelineStageError
from urban_heat_island.lst import NODATA, RASTER_NAME, LstRaster, _write_raster_atomic

LOCAL_METHOD_NOTE: Final = (
    "Temperatura da superfície em graus Celsius importada de um GeoTIFF local. "
    "A CLI preserva os valores e a máscara do arquivo, aplica o recorte solicitado e calcula "
    "estatísticas dos pixels válidos. Consulte a procedência do raster para conhecer seu método."
)
CELSIUS_UNITS: Final = frozenset({"celsius", "degc", "°c"})
LANDSAT_DATE = re.compile(r"^L[COETM]\d{2}_\w{4}_\d{6}_(\d{8})(?:_|$)")


@dataclass(frozen=True)
class LocalTemperature:
    path: Path
    bbox: tuple[float, float, float, float]
    scene_id: str
    acquired_at: datetime | None
    product: str
    area_name: str | None

    @classmethod
    def open(cls, path: Path, area_name: str | None) -> LocalTemperature:
        if path.suffix.lower() not in {".tif", ".tiff"}:
            raise PipelineStageError("aoi", "validation", "Use um arquivo local .tif ou .tiff.")
        if not path.is_file():
            raise PipelineStageError("aoi", "validation", f"GeoTIFF local não encontrado: {path}")
        try:
            with rasterio.open(path) as src:
                tags = src.tags()
                units = tags.get("units") or tags.get("unit") or src.units[0]
                if (
                    src.driver != "GTiff"
                    or src.count != 1
                    or not src.crs
                    or src.transform.a <= 0
                    or src.transform.e >= 0
                    or src.transform.b != 0
                    or src.transform.d != 0
                ):
                    raise PipelineStageError(
                        "aoi",
                        "validation",
                        "Use um GeoTIFF georreferenciado de uma banda, ao norte.",
                    )
                if not units or units.strip().lower() not in CELSIUS_UNITS:
                    raise PipelineStageError(
                        "aoi",
                        "validation",
                        "O GeoTIFF deve declarar unidade Celsius nos metadados.",
                    )
                if tags.get("data_origin", "").lower() == DATA_ORIGIN_SYNTHETIC:
                    raise PipelineStageError(
                        "aoi", "validation", "O GeoTIFF está identificado como sintético."
                    )
                bbox = transform_bounds(src.crs, "EPSG:4326", *src.bounds)
        except (OSError, RasterioError) as exc:
            raise PipelineStageError(
                "aoi", "validation", f"Não foi possível abrir {path}: {exc}"
            ) from None
        scene_id = tags.get("source_item") or tags.get("scene_id") or path.stem
        match = LANDSAT_DATE.match(scene_id)
        acquired_at = None
        if match:
            try:
                acquired_at = datetime.strptime(match.group(1), "%Y%m%d").replace(tzinfo=UTC)
            except ValueError:
                pass
        return cls(path, bbox, scene_id, acquired_at, tags.get("product", ""), area_name)

    def read(self, area: AreaDefinition | None, ctx: RunContext, work_dir: Path) -> LstRaster:
        try:
            with rasterio.open(self.path) as src:
                crs_text = src.crs.to_string()
                if area is None:
                    cells = src.read(1, masked=True)
                    transform = src.transform
                else:
                    geometry = transform_geom("EPSG:4326", src.crs, dict(area.geometry))
                    cells, transform = mask(src, [geometry], indexes=1, crop=True, filled=False)
        except ValueError as exc:
            raise PipelineStageError(
                "lst", "data_unavailable", f"Área fora do GeoTIFF: {exc}"
            ) from None
        except (OSError, RasterioError) as exc:
            raise PipelineStageError(
                "lst", "source_unavailable", f"Erro ao ler o GeoTIFF: {exc}"
            ) from None

        data = np.asarray(cells.data, dtype=np.float32)
        valid = ~np.ma.getmaskarray(cells) & np.isfinite(data) & (data != NODATA)
        values = data[valid].astype(np.float64)
        count = int(values.size)
        low, mean, high = (
            (float(values.min()), float(values.mean()), float(values.max()))
            if count
            else (None,) * 3
        )
        path = work_dir / ctx.run_id / RASTER_NAME
        _write_raster_atomic(
            path,
            np.where(valid, data, NODATA),
            transform,
            crs_text,
            {
                "data_origin": DATA_ORIGIN_REAL,
                "source_item": self.scene_id,
                "unit": "degC",
                "product": self.product,
            },
        )
        ctx.set_count("window_pixels", int(data.size))
        ctx.set_count("valid_pixels", count)
        ctx.record_provenance(
            step="lst",
            source_kind="external_dataset",
            source_name=self.product or "GeoTIFF local",
            reference=str(self.path),
            details={"scene_id": self.scene_id, "data_origin": DATA_ORIGIN_REAL, "unit": "degC"},
        )
        return LstRaster(
            lst_id=f"lst-{ctx.run_id}",
            pixel_grid_ref=path,
            crs=crs_text,
            resolution=(transform.a, -transform.e),
            unit="degC",
            nodata_value=NODATA,
            valid_pixel_count=count,
            statistics_available=bool(count),
            lst_min=low,
            lst_mean=mean,
            lst_max=high,
            mask_summary={"masked": int(data.size) - count, "valid": count},
            reference=str(self.path),
            data_origin=DATA_ORIGIN_REAL,
            shape=data.shape,
        )
