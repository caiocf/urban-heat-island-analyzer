"""AreaOfInterest: resolve e valida a area antes de qualquer acesso a rede (BR1.1 a BR1.4)."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import shapely
from shapely.geometry import Polygon, box, mapping, shape
from shapely.geometry.base import BaseGeometry

from urban_heat_island.config import AppConfig, AreaOrigin
from urban_heat_island.errors import PipelineStageError

STAGE = "aoi"
DECIMALS = 6
AREA_ID_LENGTH = 12
ANTIMERIDIAN_JUMP = 180.0
_REMEDIATION = (
    "Corrija a area (--bbox, --geojson ou a secao [area] da configuracao) e execute de novo."
)


@dataclass(frozen=True)
class DateWindow:
    """Intervalo fechado de datas UTC, com os dois extremos incluidos."""

    start: date
    end: date

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError("end deve ser maior ou igual a start")


@dataclass(frozen=True)
class AreaDefinition:
    """Area de interesse validada, imutavel (entities.md)."""

    area_id: str
    geometry: Mapping[str, Any]
    bbox: tuple[float, float, float, float]
    origin: AreaOrigin

    def shape(self) -> BaseGeometry:
        return shape(self.geometry)


def _fail(field: str, reason: str) -> PipelineStageError:
    return PipelineStageError(
        STAGE,
        "validation",
        f"{field}: {reason}",
        detail={"field": field},
        remediation=_REMEDIATION,
    )


def _check_lon_lat(lon: float, lat: float, lon_name: str, lat_name: str) -> None:
    if not math.isfinite(lon):
        raise _fail(lon_name, "valor nao finito")
    if not math.isfinite(lat):
        raise _fail(lat_name, "valor nao finito")
    if not -180.0 <= lon <= 180.0:
        raise _fail(lon_name, f"{lon} fora do intervalo de -180 a 180")
    if not -90.0 <= lat <= 90.0:
        raise _fail(lat_name, f"{lat} fora do intervalo de -90 a 90")


def _finish(polygon_like: BaseGeometry, origin: AreaOrigin) -> AreaDefinition:
    """Normaliza (6 casas, aneis canonicos), recalcula a validade e gera o area_id (BR1.4)."""
    rounded = shapely.set_precision(polygon_like, 10.0**-DECIMALS)
    normalized = shapely.normalize(rounded)
    if normalized.is_empty or not normalized.is_valid:
        raise _fail("geojson", "a geometria fica invalida ou vazia com 6 casas decimais")
    geometry = json.loads(json.dumps(mapping(normalized)))
    digest = hashlib.sha256(
        json.dumps(geometry, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    west, south, east, north = (round(float(v), DECIMALS) for v in normalized.bounds)
    return AreaDefinition(digest[:AREA_ID_LENGTH], geometry, (west, south, east, north), origin)


def area_from_bbox(values: Sequence[float], origin: AreaOrigin = "cli_bbox") -> AreaDefinition:
    """BR1.3 para bbox: oeste, sul, leste, norte em graus WGS84."""
    if len(values) != 4:
        raise _fail("bbox", "informe quatro numeros (oeste sul leste norte)")
    west, south, east, north = (float(v) for v in values)
    _check_lon_lat(west, south, "longitude oeste", "latitude sul")
    _check_lon_lat(east, north, "longitude leste", "latitude norte")
    if west >= east:
        raise _fail(
            "longitude oeste",
            f"{west} deve ser menor que a longitude leste {east} "
            "(areas que cruzam o antimeridiano nao sao suportadas)",
        )
    if south >= north:
        raise _fail("latitude sul", f"{south} deve ser menor que a latitude norte {north}")
    return _finish(box(west, south, east, north), origin)


def _geometry_dict(document: Any) -> Mapping[str, Any]:
    if not isinstance(document, dict):
        raise _fail("geojson", "o arquivo deve conter um objeto GeoJSON")
    kind = document.get("type")
    if kind == "Feature":
        inner = document.get("geometry")
        if not isinstance(inner, dict):
            raise _fail("geojson", "Feature sem geometria")
        return inner
    if kind == "FeatureCollection":
        features = document.get("features")
        if not isinstance(features, list) or len(features) != 1:
            raise _fail("geojson", "FeatureCollection deve ter exatamente uma geometria")
        return _geometry_dict(features[0])
    return document


def _check_ring(ring: Any, name: str) -> list[tuple[float, float]]:
    if not isinstance(ring, list) or len(ring) < 4:
        raise _fail(name, "anel com menos de 4 posicoes")
    points: list[tuple[float, float]] = []
    for position in ring:
        if not isinstance(position, list | tuple) or len(position) < 2:
            raise _fail(name, "posicao invalida (esperado longitude e latitude)")
        try:
            lon, lat = float(position[0]), float(position[1])
        except (TypeError, ValueError):
            raise _fail(name, "coordenada nao numerica") from None
        _check_lon_lat(lon, lat, f"{name} longitude", f"{name} latitude")
        points.append((lon, lat))
    if points[0] != points[-1]:
        raise _fail(name, "anel aberto (a primeira e a ultima posicao devem ser iguais)")
    if any(abs(b[0] - a[0]) > ANTIMERIDIAN_JUMP for a, b in zip(points, points[1:], strict=False)):
        raise _fail(name, "a geometria cruza o antimeridiano, nao suportado")
    return points


def area_from_geojson(document: Any, origin: AreaOrigin = "cli_geojson") -> AreaDefinition:
    """BR1.3 para GeoJSON: Polygon ou MultiPolygon (Feature e FeatureCollection de uma so)."""
    geometry = _geometry_dict(document)
    kind = geometry.get("type")
    if kind not in ("Polygon", "MultiPolygon"):
        raise _fail("geojson", f"tipo de geometria nao suportado: {kind!r} (use Polygon)")
    coordinates = geometry.get("coordinates")
    if not isinstance(coordinates, list) or not coordinates:
        raise _fail("geojson", "geometria vazia")
    polygons = [coordinates] if kind == "Polygon" else coordinates
    parts: list[Polygon] = []
    for p_index, rings in enumerate(polygons):
        if not isinstance(rings, list) or not rings:
            raise _fail("geojson", "poligono sem aneis")
        checked = [_check_ring(r, f"geojson anel {p_index}.{i}") for i, r in enumerate(rings)]
        polygon = Polygon(checked[0], checked[1:])
        if polygon.is_empty or not polygon.is_valid:
            raise _fail("geojson", "geometria invalida (por exemplo, anel autointersectado)")
        parts.append(polygon)
    combined: BaseGeometry = parts[0] if len(parts) == 1 else shapely.MultiPolygon(parts)
    if not combined.is_valid:
        raise _fail("geojson", "geometria invalida (poligonos sobrepostos ou autointersectados)")
    return _finish(combined, origin)


def area_from_geojson_file(path: Path, origin: AreaOrigin = "cli_geojson") -> AreaDefinition:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise _fail("geojson", f"arquivo nao encontrado: {path}") from None
    except (OSError, ValueError) as exc:
        raise _fail("geojson", f"arquivo ilegivel ou JSON invalido ({path}): {exc}") from None
    return area_from_geojson(document, origin)


def resolve_area(config: AppConfig) -> AreaDefinition:
    """BR1.1 e BR1.2: a area vem da CLI, da configuracao ou do padrao (Denver)."""
    if config.area_geojson is not None:
        return area_from_geojson_file(config.area_geojson, config.area_origin)
    assert config.area_bbox is not None  # load_config sempre define bbox ou geojson
    return area_from_bbox(config.area_bbox, config.area_origin)
