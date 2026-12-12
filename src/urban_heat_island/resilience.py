"""Politicas de timeout e tentativas (BR4.2, NFR5.3, NFR5.5).

`call_with_policy` envolve uma leitura sem efeito colateral. O relogio e o `sleep` sao
injetaveis para que os testes nao esperem.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass

from urban_heat_island.errors import PipelineStageError, StageErrorCategory, ToolError

_LOG = logging.getLogger("urban_heat_island.resilience")

_STAGE_CATEGORY: dict[str, StageErrorCategory] = {
    "validation": "validation",
    "network": "source_unavailable",
    "authentication": "authentication",
    "upstream": "source_unavailable",
    "unavailable": "source_unavailable",
}


@dataclass(frozen=True)
class TimeoutPolicy:
    call_timeout_seconds: float = 60.0

    def __post_init__(self) -> None:
        if not self.call_timeout_seconds > 0:
            raise ValueError("call_timeout_seconds deve ser maior que 0")


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    initial_delay_seconds: float = 1.0
    growth_factor: float = 2.0
    max_delay_seconds: float = 30.0

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts deve ser maior ou igual a 1")
        if self.initial_delay_seconds < 0:
            raise ValueError("initial_delay_seconds deve ser maior ou igual a 0")
        if self.growth_factor < 1:
            raise ValueError("growth_factor deve ser maior ou igual a 1")
        if self.max_delay_seconds < self.initial_delay_seconds:
            raise ValueError("max_delay_seconds deve ser maior ou igual a initial_delay_seconds")


def backoff_delay(policy: RetryPolicy, attempt: int) -> float:
    """Espera antes da tentativa `attempt + 1`: min(inicial * fator**(n-1), maxima)."""
    return min(
        policy.initial_delay_seconds * policy.growth_factor ** (attempt - 1),
        policy.max_delay_seconds,
    )


def call_with_policy[T](
    op: Callable[[float], T],
    *,
    timeout_policy: TimeoutPolicy,
    retry_policy: RetryPolicy,
    name: str,
    stage: str,
    sleep: Callable[[float], None] = time.sleep,
    on_retry: Callable[[], None] | None = None,
) -> T:
    """Executa `op(timeout)` com tentativas. So `ToolError` repetivel e repetido.

    Esgotadas as tentativas (ou erro nao repetivel), levanta `PipelineStageError` da etapa.
    """
    last: ToolError | None = None
    for attempt in range(1, retry_policy.max_attempts + 1):
        try:
            return op(timeout_policy.call_timeout_seconds)
        except ToolError as exc:
            last = exc
            if not exc.retryable or attempt == retry_policy.max_attempts:
                break
            delay = backoff_delay(retry_policy, attempt)
            _LOG.warning(
                "%s falhou (%s), tentativa %d de %d; nova tentativa em %.1f s",
                name,
                exc.category,
                attempt,
                retry_policy.max_attempts,
                delay,
            )
            if on_retry is not None:
                on_retry()
            sleep(delay)
        except PipelineStageError:
            raise
        except Exception as exc:  # noqa: BLE001 - fronteira: nada escapa sem a etapa nomeada
            raise PipelineStageError(
                stage,
                "internal",
                f"{name}: erro inesperado ({type(exc).__name__})",
                detail={"error": str(exc)},
            ) from None
    assert last is not None
    raise PipelineStageError(
        stage,
        _STAGE_CATEGORY[last.category],
        f"{name}: {last.message}",
        detail={
            "server": last.server,
            "tool": last.tool,
            "tool_error_category": last.category,
            "http_status": "" if last.http_status is None else str(last.http_status),
        },
    ) from None
