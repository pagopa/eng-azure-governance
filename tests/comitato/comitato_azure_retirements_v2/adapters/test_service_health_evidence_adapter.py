from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any

import pytest

from src.comitato.comitato_azure_retirements_v2.src.adapters.azure.service_health_evidence import (
    AzureServiceHealthEvidenceSource,
)
from src.comitato.comitato_azure_retirements_v2.src.acquisition.model import (
    AcquisitionReceipt,
    SourceAcquisition,
)
from src.comitato.comitato_azure_retirements_v2.src.domain.errors import (
    ApplicationError,
)
from src.comitato.comitato_azure_retirements_v2.src.domain.execution import (
    CatalogIdentity,
    DependencyPlan,
    ReportSelector,
    RunContext,
    RunRequest,
    Scope,
)


SUBSCRIPTION_ID = "sub-a"
RESOURCE_ID = (
    "/subscriptions/sub-a/resourceGroups/rg/"
    "providers/Microsoft.Compute/virtualMachines/vm-1"
)


def _context() -> RunContext:
    return RunContext(
        run_id="adapter-health-evidence",
        as_of_date=date(2026, 7, 31),
        created_at=datetime(2026, 7, 31, tzinfo=timezone.utc),
        request=RunRequest(
            ReportSelector.SERVICE_HEALTH,
            (SUBSCRIPTION_ID,),
            date(2026, 7, 31),
        ),
        scope=Scope((SUBSCRIPTION_ID,), mode="explicit"),
        catalog_identity=CatalogIdentity(1, "a" * 64),
        dependency_plan=DependencyPlan(("scope", "catalog", "service-health")),
    )


def _acquisition() -> SourceAcquisition:
    return SourceAcquisition(
        receipt=AcquisitionReceipt("service-health", "2025-05-01", 1, 1, 1, 1, True),
        records=(
            {
                "name": "track-1",
                "subscriptionId": SUBSCRIPTION_ID,
                "properties": {
                    "trackingId": "track-1",
                },
            },
        ),
    )


@dataclass
class _Catalog:
    name: str = "Catalog Subscription"

    def lookup(self, subscription_id: str) -> tuple[str, str] | None:
        return "pagoPA", self.name


@dataclass
class _Graph:
    fail_on: str = ""

    def _call(self, name: str) -> None:
        if self.fail_on == name:
            raise RuntimeError(f"{name} failed")

    def lookup_subscription_inventory(
        self, context: RunContext
    ) -> tuple[dict[str, Any], ...]:
        self._call("subscription_inventory")
        return (
            {
                "subscriptionId": SUBSCRIPTION_ID,
                "subscriptionName": "Live Subscription",
            },
        )

    def lookup_service_health_resources(
        self, context: RunContext
    ) -> tuple[dict[str, Any], ...]:
        self._call("service_health_resources")
        return (
            {
                "id": (
                    "/subscriptions/sub-a/providers/Microsoft.ResourceHealth/"
                    "events/track-1/impactedResources/1"
                ),
                "subscriptionId": SUBSCRIPTION_ID,
                "properties": {
                    "targetResourceId": RESOURCE_ID,
                    "targetResourceType": "Microsoft.Compute/virtualMachines",
                    "targetRegion": "West Europe",
                },
            },
        )

    def lookup_resources(
        self, context: RunContext, resource_ids: tuple[str, ...]
    ) -> tuple[dict[str, Any], ...]:
        self._call("resources")
        return (
            {
                "id": RESOURCE_ID,
                "name": "vm-1",
                "resourceGroup": "rg",
                "subscriptionId": SUBSCRIPTION_ID,
            },
        )


def test_adapter_uses_resource_graph_and_catalog_fallback() -> None:
    graph = _Graph()
    source = AzureServiceHealthEvidenceSource(graph)

    evidence = source.collect(_context(), _acquisition(), _Catalog())

    assert evidence.subscription_inventory[SUBSCRIPTION_ID]["name"] == (
        "Live Subscription"
    )
    assert evidence.subscription_name_sources[SUBSCRIPTION_ID] == (
        "resource_graph_inventory"
    )
    assert evidence.resource_inventory[RESOURCE_ID.casefold()]["name"] == "vm-1"


def test_adapter_falls_back_to_catalog_when_graph_inventory_is_empty() -> None:
    source = AzureServiceHealthEvidenceSource(
        type(
            "_EmptyGraph",
            (),
            {
                "lookup_subscription_inventory": lambda self, context: (),
                "lookup_service_health_resources": lambda self, context: (),
                "lookup_resources": lambda self, context, resource_ids: (),
            },
        )()
    )

    evidence = source.collect(_context(), _acquisition(), _Catalog("UAT-pagoPA"))

    assert evidence.subscription_inventory[SUBSCRIPTION_ID]["name"] == "UAT-pagoPA"
    assert evidence.subscription_name_sources[SUBSCRIPTION_ID] == "platform_catalog"


def test_adapter_translates_graph_failure() -> None:
    source = AzureServiceHealthEvidenceSource(
        _Graph(fail_on="service_health_resources")
    )

    with pytest.raises(
        ApplicationError,
        match="service-health supplemental evidence acquisition failed",
    ):
        source.collect(_context(), _acquisition(), _Catalog())
