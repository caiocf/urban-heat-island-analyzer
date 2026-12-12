"""Fonte vetorial por MCP `geo-vector`, ferramenta `vector_features` (BR6.1, ADR-003).

SUPOSICOES NAO VALIDADAS (validacao real adiada, ADR-011): os nomes das camadas do `geo-vector`
(`LAYER_FILTERS`), a forma da resposta e o texto da recusa por limite. As respostas usadas nos
testes sao gravadas em `tests/fixtures/osm/`, nunca obtidas nesta geracao.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any, Final

from urban_heat_island.constants import DATA_ORIGIN_REAL
from urban_heat_island.errors import ToolError
from urban_heat_island.ports import FeatureBatch, ToolPort, VectorLayerName

SERVER_NAME: Final = "geo-vector"
TOOL_NAME: Final = "vector_features"
LAYER_FILTERS: Final[dict[str, list[str]]] = {"land_use": ["landuse"], "building": ["building"]}
ATTRIBUTION: Final = "Dados do OpenStreetMap, © colaboradores do OpenStreetMap (ODbL)."

_OSM_ID_RE = re.compile(r"^(node|way|relation)[/:_-]?(\d+)$", re.IGNORECASE)
_LIMIT_HINTS: Final = ("max_features", "too many", "exceed", "more than", "narrower")


def is_limit_refusal(message: str) -> bool:
    """So a recusa do servidor por excesso de feicoes conta como limite (BR6.2)."""
    lowered = message.lower()
    if "feature" not in lowered or "max_area" in lowered or "area_km2" in lowered:
        return False
    return any(hint in lowered for hint in _LIMIT_HINTS)


def normalize_feature(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Garante `properties` e, quando a fonte informa, `osm_type` e `osm_id` como texto."""
    properties = dict(raw.get("properties") or {})
    osm_type, osm_id = properties.get("osm_type"), properties.get("osm_id")
    if osm_type is None or osm_id is None:
        match = _OSM_ID_RE.match(str(raw.get("id", "")))
        if match:
            osm_type, osm_id = match.group(1).lower(), match.group(2)
    if osm_type is not None and osm_id is not None:
        properties["osm_type"], properties["osm_id"] = str(osm_type), str(osm_id)
    return {"type": "Feature", "geometry": raw.get("geometry"), "properties": properties}


class VectorMcpSource:
    """Implementa `VectorSourcePort` sobre o `ToolPort` (cliente MCP)."""

    data_origin = DATA_ORIGIN_REAL
    source_name = SERVER_NAME
    reference = f"mcp://{SERVER_NAME}/{TOOL_NAME}"
    source_notes = (ATTRIBUTION,)

    def __init__(self, tools: ToolPort) -> None:
        self._tools = tools

    def fetch(
        self, bbox: tuple[float, float, float, float], layer: VectorLayerName, max_features: int
    ) -> FeatureBatch:
        arguments = {
            "bbox": list(bbox),
            "layers": LAYER_FILTERS[layer],
            "max_features": max_features,
        }
        try:
            payload = self._tools.call(SERVER_NAME, TOOL_NAME, arguments)
        except ToolError as exc:
            if exc.category == "validation" and is_limit_refusal(exc.message):
                return FeatureBatch((), True)
            raise
        return FeatureBatch(tuple(self._features(payload)), False)

    @staticmethod
    def _features(payload: Mapping[str, Any]) -> list[dict[str, Any]]:
        container: Any = payload.get("features")
        if container is None and isinstance(payload.get("feature_collection"), Mapping):
            container = payload["feature_collection"].get("features")
        if not isinstance(container, list):
            raise ToolError(
                "unavailable",
                "resposta do geo-vector sem a lista 'features'",
                server=SERVER_NAME,
                tool=TOOL_NAME,
            )
        out: list[dict[str, Any]] = []
        for item in container:
            if not isinstance(item, Mapping):
                raise ToolError(
                    "unavailable",
                    "resposta do geo-vector com feicao invalida",
                    server=SERVER_NAME,
                    tool=TOOL_NAME,
                )
            out.append(normalize_feature(item))
        return out
