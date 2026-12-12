"""Cliente MCP proprio (SDK `mcp`, transporte stdio) para `ToolPort` (ADR-003, C11).

Cada chamada abre o servidor local, chama a ferramenta e o encerra: simples e sem estado
compartilhado entre chamadas (o processo faz poucas chamadas).
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from urban_heat_island.config import McpServerSpec
from urban_heat_island.errors import PipelineStageError, ToolError


class McpToolClient:
    def __init__(
        self,
        servers: Mapping[str, McpServerSpec],
        *,
        timeout_seconds: float = 60.0,
        stage: str = "scene-selection",
        unconfigured_remediation: str | None = None,
    ) -> None:
        self._servers = dict(servers)
        self._timeout = timeout_seconds
        self._stage = stage
        self._unconfigured_remediation = unconfigured_remediation

    def call(self, server: str, tool: str, arguments: Mapping[str, object]) -> Mapping[str, Any]:
        spec = self._servers.get(server)
        if spec is None:
            raise PipelineStageError(
                self._stage,
                "validation",
                f"servidor MCP '{server}' nao esta configurado",
                remediation=self._unconfigured_remediation
                or (
                    f"Configure [mcp.{server}] com 'command' e 'args' no arquivo TOML, "
                    'ou escolha o cliente direto com [backend] stac = "direct".'
                ),
            )
        try:
            return asyncio.run(
                asyncio.wait_for(self._call(server, spec, tool, arguments), self._timeout)
            )
        except TimeoutError:
            raise ToolError(
                "network", f"tempo esgotado ({self._timeout:.0f} s)", server=server, tool=tool
            ) from None
        except ToolError:
            raise
        except OSError as exc:
            raise ToolError(
                "unavailable", f"servidor MCP nao iniciou: {exc}", server=server, tool=tool
            ) from None
        except Exception as exc:  # noqa: BLE001 - fronteira com o SDK: tudo vira ToolError
            raise ToolError(
                "unavailable",
                f"falha no cliente MCP ({type(exc).__name__}): {exc}",
                server=server,
                tool=tool,
            ) from None

    async def _call(
        self, server: str, spec: McpServerSpec, tool: str, arguments: Mapping[str, object]
    ) -> Mapping[str, Any]:
        params = StdioServerParameters(command=spec.command, args=list(spec.args))
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as client:
                await client.initialize()
                result = await client.call_tool(tool, dict(arguments))
        return parse_tool_result(result, server=server, tool=tool)


def parse_tool_result(result: Any, *, server: str, tool: str) -> Mapping[str, Any]:
    """Converte `CallToolResult` em mapeamento; erro do servidor vira `ToolError`."""
    text_parts = [
        getattr(block, "text", "")
        for block in (getattr(result, "content", None) or [])
        if hasattr(block, "text")
    ]
    if getattr(result, "is_error", False) or getattr(result, "isError", False):
        message = " ".join(text_parts) or "erro sem mensagem"
        lowered = message.lower()
        category = "validation" if "validation" in lowered else "unavailable"
        raise ToolError(category, message, server=server, tool=tool)  # type: ignore[arg-type]
    structured = getattr(result, "structured_content", None) or getattr(
        result, "structuredContent", None
    )
    if isinstance(structured, Mapping):
        payload = (
            structured.get("result", structured) if set(structured) == {"result"} else structured
        )
        if isinstance(payload, Mapping):
            return payload
    for text in text_parts:
        try:
            parsed = json.loads(text)
        except ValueError:
            continue
        if isinstance(parsed, Mapping):
            return parsed
    raise ToolError("unavailable", "resposta MCP sem objeto JSON", server=server, tool=tool)
