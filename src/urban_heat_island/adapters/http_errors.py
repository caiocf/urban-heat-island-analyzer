"""Classificacao de erros HTTP e de GDAL em `ToolError` (reliability-design.md)."""

from __future__ import annotations

import re

import httpx

from urban_heat_island.errors import ToolError, ToolErrorCategory

_UPSTREAM_STATUS = frozenset({429, 500, 502, 503, 504})
_HTTP_CODE_RE = re.compile(r"(?i)HTTP\s+(?:response\s+)?code(?:\s+on\s+\S+?)?\s*[:=]?\s*(\d{3})\b")
_STATUS_ONLY_RE = re.compile(r"\b(?:status|code)\s*[:=]?\s*(\d{3})\b", re.IGNORECASE)


def category_for_status(status: int) -> ToolErrorCategory:
    """401/403: autenticacao; 429/5xx: upstream; 400/404 e demais 4xx: validacao."""
    if status in (401, 403):
        return "authentication"
    if status in _UPSTREAM_STATUS or status >= 500:
        return "upstream"
    return "validation"


def tool_error_from_status(
    status: int, message: str, *, server: str = "", tool: str = ""
) -> ToolError:
    return ToolError(
        category_for_status(status),
        f"HTTP {status}: {message}",
        server=server,
        tool=tool,
        http_status=status,
    )


def tool_error_from_httpx(exc: httpx.HTTPError, *, server: str = "", tool: str = "") -> ToolError:
    """Tempo esgotado, conexao recusada e demais falhas de transporte: `network`."""
    return ToolError("network", f"{type(exc).__name__}: {exc}", server=server, tool=tool)


def extract_http_status(message: str) -> int | None:
    """Extrai o codigo HTTP do texto livre do GDAL (por exemplo, 'HTTP response code: 503')."""
    for pattern in (_HTTP_CODE_RE, _STATUS_ONLY_RE):
        match = pattern.search(message)
        if match:
            return int(match.group(1))
    return None


def tool_error_from_gdal(
    message: str, *, server: str = "raster_gdal", tool: str = "read_window"
) -> ToolError:
    """O GDAL nao devolve codigo HTTP estruturado: extrai do texto; sem codigo, `network`."""
    status = extract_http_status(message)
    if status is not None:
        return tool_error_from_status(status, message, server=server, tool=tool)
    lowered = message.lower()
    if "too small to be a valid tiff" in lowered or "not recognized as" in lowered:
        return ToolError(
            "unavailable", f"o ativo nao e um raster valido: {message}", server=server, tool=tool
        )
    return ToolError("network", message, server=server, tool=tool)
