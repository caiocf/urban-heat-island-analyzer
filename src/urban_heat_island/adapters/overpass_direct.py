"""Fonte vetorial direta pela Overpass API (httpx), so por configuracao explicita (BR6.1, ADR-004).

SUPOSICOES NAO VALIDADAS (validacao real adiada, ADR-011): o formato das respostas reais da
Overpass e os limites do servidor publico. Os testes usam respostas gravadas em
`tests/fixtures/osm/`. A consulta e somente leitura (Overpass QL, `out geom`).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

import httpx
from shapely.geometry import LineString, Point, Polygon, mapping
from shapely.geometry.base import BaseGeometry
from shapely.ops import polygonize, unary_union

from urban_heat_island.adapters.http_errors import tool_error_from_httpx, tool_error_from_status
from urban_heat_island.adapters.vector_mcp import ATTRIBUTION
from urban_heat_island.constants import DATA_ORIGIN_REAL
from urban_heat_island.errors import ToolError
from urban_heat_island.ports import FeatureBatch, VectorLayerName

SERVER_NAME: Final = "overpass"
USER_AGENT: Final = "urban-heat-island-analyzer/0.1 (estudo local)"
LAND_USE_KEYS: Final = ("landuse", "leisure", "natural", "amenity")
BUILDING_KEYS: Final = ("building",)
_MIN_RING_POSITIONS: Final = 4


def build_query(
    bbox: tuple[float, float, float, float],
    layer: VectorLayerName,
    max_features: int,
    timeout_seconds: float,
) -> str:
    """Consulta Overpass QL: a Overpass usa a ordem (sul, oeste, norte, leste)."""
    west, south, east, north = bbox
    keys = LAND_USE_KEYS if layer == "land_use" else BUILDING_KEYS
    area = f"({south},{west},{north},{east})"
    clauses = "".join(f'  way["{key}"]{area};\n  relation["{key}"]{area};\n' for key in keys)
    return (
        f"[out:json][timeout:{max(1, int(timeout_seconds))}];\n(\n{clauses});\n"
        f"out geom {max_features + 1};"
    )


def _line(points: Any) -> list[tuple[float, float]]:
    return [(float(p["lon"]), float(p["lat"])) for p in points]


def _way_geometry(points: Any) -> BaseGeometry | None:
    coords = _line(points)
    if len(coords) >= _MIN_RING_POSITIONS and coords[0] == coords[-1]:
        return Polygon(coords)
    if len(coords) >= 2:
        return LineString(coords)
    return Point(coords[0]) if coords else None


def _relation_geometry(members: Any) -> BaseGeometry | None:
    outer: list[LineString] = []
    inner: list[LineString] = []
    for member in members:
        points = member.get("geometry")
        if member.get("type") != "way" or not points or len(points) < 2:
            continue
        (inner if member.get("role") == "inner" else outer).append(LineString(_line(points)))
    outer_polygons = list(polygonize(unary_union(outer))) if outer else []
    if not outer_polygons:
        return None
    result: BaseGeometry = unary_union(outer_polygons)
    if inner:
        result = result.difference(unary_union(list(polygonize(unary_union(inner)))))
    return result


def element_to_feature(element: Mapping[str, Any]) -> dict[str, Any]:
    """Converte um elemento Overpass (`way` ou `relation`) em feicao GeoJSON WGS84."""
    kind, identifier = str(element.get("type", "")), element.get("id")
    if kind not in ("way", "relation") or identifier is None:
        raise ToolError(
            "unavailable", "elemento Overpass invalido", server=SERVER_NAME, tool="interpreter"
        )
    try:
        geometry = (
            _way_geometry(element.get("geometry") or [])
            if kind == "way"
            else _relation_geometry(element.get("members") or [])
        )
    except (KeyError, TypeError, ValueError):
        raise ToolError(
            "unavailable",
            "geometria Overpass invalida",
            server=SERVER_NAME,
            tool="interpreter",
        ) from None
    properties: dict[str, Any] = dict(element.get("tags") or {})
    properties["osm_type"], properties["osm_id"] = kind, str(identifier)
    return {
        "type": "Feature",
        "geometry": None if geometry is None else dict(mapping(geometry)),
        "properties": properties,
    }


class OverpassDirectSource:
    """Implementa `VectorSourcePort` sobre a Overpass API."""

    data_origin = DATA_ORIGIN_REAL
    source_name = SERVER_NAME
    source_notes = (ATTRIBUTION,)

    def __init__(
        self,
        url: str,
        *,
        timeout_seconds: float = 60.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._url = url
        self._timeout = timeout_seconds
        self._transport = transport
        self.reference = url

    def fetch(
        self, bbox: tuple[float, float, float, float], layer: VectorLayerName, max_features: int
    ) -> FeatureBatch:
        query = build_query(bbox, layer, max_features, self._timeout)
        payload = self._post(query)
        remark = str(payload.get("remark", ""))
        if "error" in remark.lower():
            raise ToolError(
                "upstream", f"Overpass: {remark}", server=SERVER_NAME, tool="interpreter"
            )
        elements = payload.get("elements")
        if not isinstance(elements, list):
            raise ToolError(
                "unavailable",
                "resposta da Overpass sem a lista 'elements'",
                server=SERVER_NAME,
                tool="interpreter",
            )
        if len(elements) > max_features:
            return FeatureBatch((), True)
        return FeatureBatch(tuple(element_to_feature(e) for e in elements), False)

    def _post(self, query: str) -> Mapping[str, Any]:
        try:
            with httpx.Client(
                timeout=self._timeout, transport=self._transport, headers={"User-Agent": USER_AGENT}
            ) as client:
                response = client.post(self._url, data={"data": query})
        except httpx.HTTPError as exc:
            raise tool_error_from_httpx(exc, server=SERVER_NAME, tool="interpreter") from None
        if response.status_code >= 400:
            raise tool_error_from_status(
                response.status_code, response.reason_phrase, server=SERVER_NAME, tool="interpreter"
            )
        try:
            payload = response.json()
        except ValueError:
            raise ToolError(
                "unavailable",
                "resposta da Overpass nao e JSON valido",
                server=SERVER_NAME,
                tool="interpreter",
            ) from None
        if not isinstance(payload, dict):
            raise ToolError(
                "unavailable",
                "resposta da Overpass inesperada",
                server=SERVER_NAME,
                tool="interpreter",
            )
        return payload
