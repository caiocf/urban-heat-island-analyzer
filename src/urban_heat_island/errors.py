"""Tipos de erro do pipeline (C8, BR4.2, BR4.8)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from urban_heat_island.redaction import redact_mapping, redact_text

ToolErrorCategory = Literal["validation", "network", "authentication", "upstream", "unavailable"]
StageErrorCategory = Literal[
    "validation", "source_unavailable", "authentication", "data_unavailable", "internal"
]

RETRYABLE_TOOL_CATEGORIES: frozenset[str] = frozenset({"network", "upstream", "unavailable"})


class ToolError(Exception):
    """Falha de uma chamada externa, com categoria e nome do servidor e da ferramenta."""

    def __init__(
        self,
        category: ToolErrorCategory,
        message: str,
        *,
        server: str = "",
        tool: str = "",
        http_status: int | None = None,
    ) -> None:
        self.category: ToolErrorCategory = category
        self.message = redact_text(message)
        self.server = server
        self.tool = tool
        self.http_status = http_status
        super().__init__(self.message)

    @property
    def retryable(self) -> bool:
        return self.category in RETRYABLE_TOOL_CATEGORIES


class PipelineStageError(Exception):
    """Falha de etapa: mensagem, detalhe e acao sugerida sempre sanitizados."""

    def __init__(
        self,
        stage: str,
        category: StageErrorCategory,
        message: str,
        *,
        detail: Mapping[str, object] | None = None,
        remediation: str = "",
    ) -> None:
        self.stage = stage
        self.category: StageErrorCategory = category
        self.message = redact_text(message)
        self.detail: dict[str, str] = {
            key: str(value) for key, value in redact_mapping(detail or {}).items()
        }
        self.remediation = redact_text(remediation)
        super().__init__(f"[{stage}] {self.message}")
