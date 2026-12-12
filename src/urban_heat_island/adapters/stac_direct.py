"""Cliente STAC direto (httpx), usado so por configuracao explicita (ADR-003, BR4.4).

Implementa `ToolPort` com a mesma forma de resposta do servidor MCP `geo-stac`:
`{"items": [...], "sources": [...], "partial": bool}`. A busca no LandsatLook e publica e nao
envia credenciais.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import httpx

from urban_heat_island.adapters.http_errors import tool_error_from_httpx, tool_error_from_status
from urban_heat_island.errors import ToolError

SERVER_NAME = "stac-direct"
SEARCH_TOOLS = frozenset({"stac_search", "stac_search_multi"})


class StacDirectClient:
    def __init__(
        self,
        base_url: str,
        *,
        timeout_seconds: float = 60.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds
        self._transport = transport

    def call(self, server: str, tool: str, arguments: Mapping[str, object]) -> Mapping[str, Any]:
        if tool in SEARCH_TOOLS:
            return self._search(tool, arguments)
        if tool == "list_collections":
            payload = self._request("GET", "/collections", tool)
            return {"collections": payload.get("collections", [])}
        raise ToolError(
            "validation",
            f"ferramenta nao suportada pelo cliente direto: {tool}",
            server=SERVER_NAME,
            tool=tool,
        )

    def _search(self, tool: str, arguments: Mapping[str, object]) -> Mapping[str, Any]:
        bbox = arguments.get("bbox")
        window = arguments.get("datetime_range")
        if not isinstance(bbox, list | tuple) or len(bbox) != 4:
            raise ToolError("validation", "bbox invalido", server=SERVER_NAME, tool=tool)
        if not isinstance(window, list | tuple) or len(window) != 2:
            raise ToolError("validation", "datetime_range invalido", server=SERVER_NAME, tool=tool)
        body: dict[str, Any] = {
            "bbox": list(bbox),
            "datetime": f"{window[0]}/{window[1]}",
            "limit": int(arguments.get("limit", 100)),  # type: ignore[call-overload]
        }
        collections = arguments.get("collections")
        if collections:
            body["collections"] = list(collections)  # type: ignore[call-overload]
        payload = self._request("POST", "/search", tool, json=body)
        features = payload.get("features")
        if not isinstance(features, list):
            raise ToolError(
                "unavailable",
                "resposta do catalogo sem a lista 'features'",
                server=SERVER_NAME,
                tool=tool,
            )
        return {
            "items": features,
            "sources": [
                {"name": "usgs", "url": self._base_url, "status": "ok", "count": len(features)}
            ],
            "partial": False,
        }

    def _request(self, method: str, path: str, tool: str, **kwargs: Any) -> Mapping[str, Any]:
        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                response = client.request(method, f"{self._base_url}{path}", **kwargs)
        except httpx.HTTPError as exc:
            raise tool_error_from_httpx(exc, server=SERVER_NAME, tool=tool) from None
        if response.status_code >= 400:
            raise tool_error_from_status(
                response.status_code, response.reason_phrase, server=SERVER_NAME, tool=tool
            )
        try:
            payload = response.json()
        except ValueError:
            raise ToolError(
                "unavailable",
                "resposta do catalogo nao e JSON valido",
                server=SERVER_NAME,
                tool=tool,
            ) from None
        if not isinstance(payload, dict):
            raise ToolError(
                "unavailable", "resposta do catalogo inesperada", server=SERVER_NAME, tool=tool
            )
        return payload
