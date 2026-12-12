"""Modulo unico de conversao de coordenadas (D4, BR3.7).

Toda conversao WGS84 <-> projetado do projeto passa por aqui (bbox, pontos e geometrias). A ordem
dos eixos e sempre (x, y) = (longitude, latitude) em WGS84, via `always_xy=True`.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache

import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry.base import BaseGeometry

WGS84 = "EPSG:4326"
BBOX_DENSIFY_POINTS = 21


def utm_epsg_for(lon: float, lat: float) -> int:
    """EPSG da zona UTM (WGS84) que contem o ponto: 326NN no norte, 327NN no sul."""
    zone = min(60, max(1, int((lon + 180.0) // 6.0) + 1))
    return (32600 if lat >= 0 else 32700) + zone


@lru_cache(maxsize=32)
def _transformer(src: str, dst: str) -> Transformer:
    return Transformer.from_crs(src, dst, always_xy=True)


def transform_point(x: float, y: float, src: str, dst: str) -> tuple[float, float]:
    out_x, out_y = _transformer(src, dst).transform(x, y)
    return float(out_x), float(out_y)


def transform_points(
    xs: Sequence[float] | np.ndarray, ys: Sequence[float] | np.ndarray, src: str, dst: str
) -> tuple[np.ndarray, np.ndarray]:
    out_x, out_y = _transformer(src, dst).transform(np.asarray(xs), np.asarray(ys))
    return np.asarray(out_x, dtype=float), np.asarray(out_y, dtype=float)


def transform_bbox(
    bbox: tuple[float, float, float, float], src: str, dst: str
) -> tuple[float, float, float, float]:
    """Envelope da bbox transformada, com as bordas densificadas (a bordas curvam ao projetar)."""
    west, south, east, north = bbox
    t = np.linspace(0.0, 1.0, BBOX_DENSIFY_POINTS)
    xs = np.concatenate(
        [west + (east - west) * t, np.full_like(t, east), east - (east - west) * t]
        + [np.full_like(t, west)]
    )
    ys = np.concatenate(
        [np.full_like(t, south), south + (north - south) * t, np.full_like(t, north)]
        + [north - (north - south) * t]
    )
    out_x, out_y = transform_points(xs, ys, src, dst)
    return (
        float(out_x.min()),
        float(out_y.min()),
        float(out_x.max()),
        float(out_y.max()),
    )


def transform_geometry(geometry: BaseGeometry, src: str, dst: str) -> BaseGeometry:
    transformer = _transformer(src, dst)

    def _apply(coords: np.ndarray) -> np.ndarray:
        out_x, out_y = transformer.transform(coords[:, 0], coords[:, 1])
        return np.column_stack([out_x, out_y])

    return shapely.transform(geometry, _apply)
