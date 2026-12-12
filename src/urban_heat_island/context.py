"""RunContext e RunRecord (C8, BR4.1, BR4.5, BR4.7, NFR7).

O `run_id` nasce aqui e so aqui. O contexto e passado de forma explicita; nao ha estado global
mutavel alem do registro de valores secretos de `redaction`.
"""

from __future__ import annotations

import logging
import secrets
import sys
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import numpy as np

from urban_heat_island.errors import PipelineStageError
from urban_heat_island.ports import RasterReaderPort, ToolPort
from urban_heat_island.redaction import (
    SensitiveUrl,
    redact_mapping,
    redact_text,
    sanitize_url,
)
from urban_heat_island.resilience import RetryPolicy, TimeoutPolicy, call_with_policy

__all__ = [
    "DependencyStatus",
    "ProvenanceEntry",
    "RetryPolicy",
    "RunContext",
    "RunRecord",
    "TimeoutPolicy",
    "make_run_id",
    "peak_memory_mb",
]

SourceKind = Literal[
    "stac_catalog",
    "landsat_asset",
    "openstreetmap",
    "embedding_model",
    "embedding_database",
    "configuration",
    "local_computation",
]
DependencyKind = Literal[
    "mcp_server", "direct_client", "external_dataset", "external_model", "credential"
]

MEMORY_WARNING_MB = 1536.0


def make_run_id(now: datetime | None = None) -> str:
    """AAAAMMDDTHHMMSSZ-<8 hex> (BR4.1)."""
    moment = now or datetime.now(UTC)
    return f"{moment:%Y%m%dT%H%M%SZ}-{secrets.token_hex(4)}"


def peak_memory_mb() -> float:
    """Pico de memoria residente do processo, em MB (macOS: bytes; Linux: KiB)."""
    import resource

    raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return raw / (1024.0 * 1024.0) if sys.platform == "darwin" else raw / 1024.0


@dataclass(frozen=True)
class ProvenanceEntry:
    entry_id: str
    step: str
    source_kind: SourceKind
    source_name: str
    reference: str
    retrieved_at: datetime
    details: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class DependencyStatus:
    dependency_name: str
    kind: DependencyKind
    available: bool
    validated_at: datetime | None
    detail: str = ""


@dataclass
class RunRecord:
    run_id: str
    effective_config: Mapping[str, object]
    timeout_policy: TimeoutPolicy
    retry_policy: RetryPolicy
    log_path: Path | None = None
    step_timings: dict[str, float] = field(default_factory=dict)
    counts: dict[str, int | float] = field(default_factory=dict)
    provenance_entries: list[ProvenanceEntry] = field(default_factory=list)
    dependency_statuses: dict[str, DependencyStatus] = field(default_factory=dict)


class _RunLogAdapter(logging.LoggerAdapter):  # type: ignore[type-arg]
    """Acrescenta run_id e etapa a cada mensagem (NFR7.1)."""

    def process(self, msg: str, kwargs: Any) -> tuple[str, Any]:
        extra = self.extra or {}
        return f"run_id={extra.get('run_id')} step={extra.get('step')} {msg}", kwargs


class RunContext:
    """Contexto de execucao: registro, politicas, portas, redacao, etapas e procedencia."""

    def __init__(
        self,
        *,
        config: Mapping[str, object],
        timeout_policy: TimeoutPolicy | None = None,
        retry_policy: RetryPolicy | None = None,
        tools: ToolPort | None = None,
        raster: RasterReaderPort | None = None,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._monotonic = monotonic
        self._sleep = sleep
        self._now = now
        self._started = monotonic()
        self._current_step = "init"
        self.config: Mapping[str, object] = redact_mapping(config)
        self.timeout_policy = timeout_policy or TimeoutPolicy()
        self.retry_policy = retry_policy or RetryPolicy()
        self.tools = tools
        self.raster = raster
        self.record = RunRecord(
            run_id=make_run_id(now()),
            effective_config=self.config,
            timeout_policy=self.timeout_policy,
            retry_policy=self.retry_policy,
        )
        self._provenance_seq = 0
        self._log = _RunLogAdapter(
            logging.getLogger("urban_heat_island"), {"run_id": self.record.run_id, "step": "init"}
        )

    # --- identificacao e log -------------------------------------------------------------

    @property
    def run_id(self) -> str:
        return self.record.run_id

    @property
    def logger(self) -> logging.LoggerAdapter:  # type: ignore[type-arg]
        return self._log

    def now(self) -> datetime:
        return self._now()

    def total_duration_seconds(self) -> float:
        return max(0.0, self._monotonic() - self._started)

    # --- etapas e contagens --------------------------------------------------------------

    @contextmanager
    def step(self, name: str) -> Iterator[None]:
        """Mede a duracao monotonica da etapa; registra mesmo quando a etapa falha."""
        previous = self._current_step
        self._current_step = name
        self._log.extra = {"run_id": self.run_id, "step": name}  # type: ignore[assignment]
        start = self._monotonic()
        self._log.info("etapa iniciada")
        try:
            yield
        finally:
            duration = max(0.0, self._monotonic() - start)
            self.record.step_timings[name] = self.record.step_timings.get(name, 0.0) + duration
            self._log.info("etapa concluida em %.2f s", duration)
            self._current_step = previous
            self._log.extra = {"run_id": self.run_id, "step": previous}  # type: ignore[assignment]

    def set_count(self, name: str, value: int | float) -> None:
        self.record.counts[name] = value

    def add_count(self, name: str, amount: int = 1) -> None:
        self.record.counts[name] = int(self.record.counts.get(name, 0)) + amount

    def record_peak_memory(self) -> float:
        peak = round(peak_memory_mb(), 1)
        self.record.counts["peak_memory_mb"] = peak
        if peak > MEMORY_WARNING_MB:
            self._log.warning("pico de memoria %.1f MB acima de %.0f MB", peak, MEMORY_WARNING_MB)
        else:
            self._log.info("pico de memoria %.1f MB", peak)
        return peak

    # --- procedencia e dependencias ------------------------------------------------------

    def record_provenance(
        self,
        *,
        step: str,
        source_kind: SourceKind,
        source_name: str,
        reference: str | SensitiveUrl,
        details: Mapping[str, object] | None = None,
    ) -> ProvenanceEntry:
        """Registra uma fonte externa ou um calculo local, sempre sanitizado (BR4.7)."""
        self._provenance_seq += 1
        text = reference.reveal() if isinstance(reference, SensitiveUrl) else str(reference)
        clean_ref = sanitize_url(text) if "://" in text else redact_text(text)
        entry = ProvenanceEntry(
            entry_id=f"{self.run_id}-p{self._provenance_seq:03d}",
            step=step,
            source_kind=source_kind,
            source_name=redact_text(source_name),
            reference=clean_ref,
            retrieved_at=self._now(),
            details={k: str(v) for k, v in redact_mapping(details or {}).items()},
        )
        self.record.provenance_entries.append(entry)
        return entry

    def record_dependency_status(
        self, name: str, kind: DependencyKind, available: bool, detail: str = ""
    ) -> DependencyStatus:
        status = DependencyStatus(
            dependency_name=name,
            kind=kind,
            available=available,
            validated_at=self._now(),
            detail=redact_text(detail),
        )
        self.record.dependency_statuses[name] = status
        level = logging.INFO if available else logging.WARNING
        self._log.log(level, "dependencia %s disponivel=%s %s", name, available, status.detail)
        return status

    def dependency_status(self, name: str) -> DependencyStatus:
        known = self.record.dependency_statuses.get(name)
        if known is not None:
            return known
        return DependencyStatus(name, "external_dataset", False, None, "nao validada")

    # --- chamadas externas com a politica unica -----------------------------------------

    def call_tool(
        self, server: str, tool: str, arguments: Mapping[str, object], *, stage: str
    ) -> Mapping[str, Any]:
        if self.tools is None:
            raise PipelineStageError(stage, "internal", "porta de ferramentas nao configurada")
        tools = self.tools
        return call_with_policy(
            lambda _timeout: tools.call(server, tool, arguments),
            timeout_policy=self.timeout_policy,
            retry_policy=self.retry_policy,
            name=f"{server}.{tool}",
            stage=stage,
            sleep=self._sleep,
        )

    def read_window(
        self,
        href: SensitiveUrl,
        window: Mapping[str, int | float],
        bands: Sequence[int],
        *,
        stage: str,
    ) -> np.ndarray:
        raster = self._require_raster(stage)
        return call_with_policy(
            lambda _timeout: raster.read_window(href, window, bands),
            timeout_policy=self.timeout_policy,
            retry_policy=self.retry_policy,
            name=f"read_window {sanitize_url(href.reveal())}",
            stage=stage,
            sleep=self._sleep,
        )

    def fetch_text(self, href: SensitiveUrl, *, stage: str) -> str:
        raster = self._require_raster(stage)
        return call_with_policy(
            lambda _timeout: raster.fetch_text(href),
            timeout_policy=self.timeout_policy,
            retry_policy=self.retry_policy,
            name=f"fetch_text {sanitize_url(href.reveal())}",
            stage=stage,
            sleep=self._sleep,
        )

    def _require_raster(self, stage: str) -> RasterReaderPort:
        if self.raster is None:
            raise PipelineStageError(
                stage, "internal", "porta de leitura de raster nao configurada"
            )
        return self.raster
