from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol, TypeVar

from .acquisition.model import SourceAcquisition
from .domain.evidence import AdvisorEnrichments, ServiceHealthSupplementalEvidence
from .domain.execution import RunContext, RunRequest, Scope
from .domain.platforms import PlatformCatalogSnapshot
from .publication.model import PublicationCandidate, PublicationReceipt

T = TypeVar("T", contravariant=True)


@dataclass(frozen=True, slots=True)
class RuntimeEvent:
    level: str
    event: str
    message: str
    run_id: str
    context: Mapping[str, object] = field(default_factory=dict)


class RunObserver(Protocol):
    def emit(self, event: RuntimeEvent) -> None: ...


class NullRunObserver:
    def emit(self, event: RuntimeEvent) -> None:
        return None


class Validator(Protocol[T]):
    def validate(self, value: T, context: Any) -> Any: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


class RunIdFactory(Protocol):
    def new_id(self) -> str: ...


class AdvisorSource(Protocol):
    def acquire(self, context: RunContext) -> SourceAcquisition: ...


class AdvisorEnrichmentSource(Protocol):
    def enrich(
        self, context: RunContext, recommendations: Any
    ) -> AdvisorEnrichments: ...


class ServiceHealthSource(Protocol):
    def acquire(self, context: RunContext) -> SourceAcquisition: ...


class ResourceGraphSource(Protocol):
    def lookup_subscription_inventory(
        self, context: RunContext
    ) -> tuple[dict[str, Any], ...]: ...

    def lookup_service_health_resources(
        self, context: RunContext
    ) -> tuple[dict[str, Any], ...]: ...

    def lookup_resources(
        self, context: RunContext, resource_ids: tuple[str, ...]
    ) -> tuple[dict[str, Any], ...]: ...


class ServiceHealthEvidenceSource(Protocol):
    def collect(
        self,
        context: RunContext,
        acquisition: SourceAcquisition,
        catalog: Any,
    ) -> ServiceHealthSupplementalEvidence: ...


class CommitteeStore(Protocol):
    def load(self, path: Path) -> dict[str, Any]: ...

    def write(self, path: Path, value: Mapping[str, Any]) -> None: ...

    def write_tsv(self, path: Path, value: Mapping[str, Any]) -> None: ...


class SubscriptionScopeSource(Protocol):
    def resolve(self, request: RunRequest, *, run_id: str = "") -> Scope: ...


class PlatformCatalogSource(Protocol):
    def load(self) -> PlatformCatalogSnapshot: ...


class AtomicPublicationStore(Protocol):
    def publish(self, candidate: PublicationCandidate) -> PublicationReceipt:
        raise NotImplementedError
