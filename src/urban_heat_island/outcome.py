"""ExecutionOutcome e codigos de saida (BR5.1, BR5.2, BR5.7). Dono: PipelineCli."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Category = Literal[
    "success", "stage_failure", "invalid_usage_or_area", "partial_similarity_incomplete"
]
DetailStatus = Literal[
    "skeleton_completed",
    "islands_detected",
    "no_islands_detected",
    "threshold_unreliable",
    "similarity_incomplete",
    "no_valid_pixels",
    "stage_error",
    "invalid_input",
]

EXIT_SUCCESS = 0
EXIT_STAGE_FAILURE = 1
EXIT_INVALID_USAGE = 2
EXIT_PARTIAL = 3  # reservado a U5 (execucao parcial)

EXIT_CODES: dict[str, int] = {
    "success": EXIT_SUCCESS,
    "stage_failure": EXIT_STAGE_FAILURE,
    "invalid_usage_or_area": EXIT_INVALID_USAGE,
    "partial_similarity_incomplete": EXIT_PARTIAL,
}

# Etapas cujos erros de validacao sao uso invalido (codigo 2) e nao falha de etapa (codigo 1).
INVALID_INPUT_STAGES = frozenset({"config", "startup", "aoi"})


@dataclass(frozen=True)
class ExecutionOutcome:
    category: Category
    detail_status: DetailStatus
    similarity_status: Literal["complete", "incomplete", "not_applicable"] | None = None
    stage: str | None = None

    @property
    def exit_code(self) -> int:
        return EXIT_CODES[self.category]


def decide_outcome(
    *,
    invalid_input: bool = False,
    failed_stage: str | None = None,
    valid_pixel_count: int | None = None,
) -> ExecutionOutcome:
    """Precedencia: invalid_input, stage_error, no_valid_pixels, skeleton_completed (BR5.1)."""
    if invalid_input:
        return ExecutionOutcome("invalid_usage_or_area", "invalid_input", stage=failed_stage)
    if failed_stage is not None:
        return ExecutionOutcome("stage_failure", "stage_error", stage=failed_stage)
    if valid_pixel_count is not None and valid_pixel_count == 0:
        return ExecutionOutcome("stage_failure", "no_valid_pixels", stage="lst")
    return ExecutionOutcome("success", "skeleton_completed")
