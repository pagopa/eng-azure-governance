from __future__ import annotations

import json
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Callable, Mapping

from ..contracts.model import EncodedArtifact
from ..domain.diagnostics import Diagnostic
from ..domain.execution import RunContext
from ..reports.catalog import SelectedReportClosure


class PublicationState(StrEnum):
    DRAFT = "draft"
    STAGED = "staged"
    SWAPPED_EXPORTS = "swapped_exports"
    SWAPPED_SUPPORT = "swapped_support"
    COMMITTED = "committed"
    ROLLED_BACK = "rolled_back"
    CLEANUP_WARNING = "cleanup_warning"


PUBLICATION_TRANSITIONS: dict[PublicationState, frozenset[PublicationState]] = {
    PublicationState.DRAFT: frozenset({PublicationState.STAGED}),
    PublicationState.STAGED: frozenset(
        {PublicationState.SWAPPED_EXPORTS, PublicationState.ROLLED_BACK}
    ),
    PublicationState.SWAPPED_EXPORTS: frozenset(
        {PublicationState.SWAPPED_SUPPORT, PublicationState.ROLLED_BACK}
    ),
    PublicationState.SWAPPED_SUPPORT: frozenset(
        {PublicationState.COMMITTED, PublicationState.ROLLED_BACK}
    ),
    PublicationState.COMMITTED: frozenset({PublicationState.CLEANUP_WARNING}),
    PublicationState.ROLLED_BACK: frozenset({PublicationState.CLEANUP_WARNING}),
    PublicationState.CLEANUP_WARNING: frozenset(),
}


def validate_publication_transition(
    current: PublicationState,
    target: PublicationState,
) -> bool:
    return target in PUBLICATION_TRANSITIONS[current]


@dataclass(frozen=True, slots=True)
class PublicationCandidate:
    context: RunContext
    report_closure: SelectedReportClosure
    artifacts: tuple[EncodedArtifact, ...]
    acquisitions: tuple[Any, ...]
    slide_selection: Any = None
    manifest_metadata: Mapping[str, Any] | None = None
    saved_inputs: Mapping[str, Any] | None = None
    after_switch: Callable[[], None] | None = None


@dataclass(frozen=True, slots=True)
class PublicationReceipt:
    generation: str
    current_reference: str


class PublicationError(RuntimeError):
    """A candidate cannot be safely published."""

    def __init__(
        self,
        message: str | Diagnostic,
        diagnostics: tuple[Diagnostic, ...] = (),
    ) -> None:
        if isinstance(message, Diagnostic):
            diagnostics = (message,)
            message = message.message
        self.diagnostics = tuple(diagnostics)
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class PublicationManifest:
    payload: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return self.payload

    def to_bytes(self) -> bytes:
        return (
            json.dumps(
                self.payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            )
            + "\n"
        ).encode("utf-8")


@dataclass(frozen=True, slots=True)
class RunResult:
    exit_status: int
    context: RunContext
    candidate: PublicationCandidate
    publication_receipt: PublicationReceipt
