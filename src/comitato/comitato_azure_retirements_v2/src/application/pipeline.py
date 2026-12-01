from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

from ..acquisition.model import SourceAcquisition
from ..contracts import AGGREGATE_V1, SLIDES_V1
from ..contracts.aggregate_v1 import build_aggregate
from ..contracts.committee import merge as merge_committee
from ..contracts.model import Artifact, EncodedArtifact
from ..contracts.slides_projection import SlideSelection, select_slides
from ..domain.errors import ApplicationError, ContractValidationError
from ..domain.errors import PlatformCoverageError
from ..domain.execution import ReportSelector, RunContext
from ..domain.platforms import PlatformCatalogSnapshot
from ..ports import CommitteeStore
from ..reports.catalog import SelectedReportClosure
from ..reports.model import PreparedRawReport


class _FallbackCommitteeStore:
    def load(self, path: Path) -> dict[str, Any]:
        if not path.exists():
            return {}
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}


FALLBACK_COMMITTEE_STORE = _FallbackCommitteeStore()


def validate_catalog_coverage(
    subscription_ids: tuple[str, ...],
    acquisitions: list[SourceAcquisition],
    catalog: Any,
    *,
    report: str,
    run_id: str,
) -> None:
    records = tuple(
        record for acquisition in acquisitions for record in acquisition.records
    )
    if callable(getattr(catalog, "lookup", None)):
        from ..domain.coverage import validate_platform_coverage

        result = validate_platform_coverage(
            subscription_ids,
            records,
            catalog,
            report=report,
            run_id=run_id,
        )
        if not result.is_valid:
            raise PlatformCoverageError(result.diagnostics)
        return

    covered = set(getattr(catalog, "subscription_ids", ()))
    required = set(subscription_ids)
    for record in records:
        raw_id = str(
            record.get("subscription_id", "")
            if isinstance(record, Mapping)
            else getattr(record, "subscription_id", "")
        )
        if raw_id:
            required.add(raw_id)
    missing = sorted(required - covered)
    if missing:
        from ..domain.coverage import validate_platform_coverage

        raise PlatformCoverageError(
            tuple(
                validate_platform_coverage(
                    (item,),
                    (),
                    PlatformCatalogSnapshot(1, "0" * 64, ()),
                    report=report,
                    run_id=run_id,
                ).diagnostics[0]
                for item in missing
            )
        )


def prepare_artifacts(
    context: RunContext,
    acquisitions: list[SourceAcquisition],
    prepared_by_selector: dict[ReportSelector, PreparedRawReport],
    report_closure: SelectedReportClosure,
    catalog: Any,
    committee_yaml_path: Path | None = None,
    committee_store: CommitteeStore | None = None,
) -> tuple[
    tuple[EncodedArtifact, ...],
    SlideSelection | None,
]:
    by_source = {
        acquisition.receipt.source: acquisition for acquisition in acquisitions
    }
    selected: list[EncodedArtifact] = []
    slide_selection: SlideSelection | None = None
    aggregate: Artifact | None = None

    if report_closure.publishes(ReportSelector.ADVISOR):
        selected.extend(prepared_by_selector[ReportSelector.ADVISOR].artifacts)
    if report_closure.publishes(ReportSelector.SERVICE_HEALTH):
        selected.extend(prepared_by_selector[ReportSelector.SERVICE_HEALTH].artifacts)
    if report_closure.requires(ReportSelector.AGGREGATE):
        aggregate = AGGREGATE_V1.empty_artifact(context)
        if any(acquisition.records for acquisition in acquisitions):
            if not isinstance(catalog, PlatformCatalogSnapshot):
                raise ApplicationError(
                    "aggregate requires a validated platform catalog snapshot"
                )

            def records_for(source: str) -> object:
                acquisition = by_source.get(source)
                if acquisition is not None:
                    return acquisition
                return ()

            aggregate_records = build_aggregate(
                records_for("advisor"),
                records_for("service-health"),
                context=context,
                catalog=catalog,
            )
            aggregate = Artifact(
                contract=aggregate.contract,
                schema_version=aggregate.schema_version,
                run_id=aggregate.run_id,
                records=aggregate_records,
            )
            checked = AGGREGATE_V1.validate(aggregate, context)
            if not checked.is_valid:
                raise ContractValidationError(
                    checked.diagnostics,
                    "invalid aggregate contract",
                )
        if report_closure.publishes(ReportSelector.AGGREGATE):
            selected.append(AGGREGATE_V1.encode(aggregate))

    if report_closure.publishes(ReportSelector.SLIDES):
        if aggregate is None:
            raise ApplicationError("slides requires an aggregate artifact")
        projected = select_slides(aggregate, context)
        if not projected.is_valid or projected.value is None:
            raise ContractValidationError(
                projected.diagnostics,
                "invalid slide contract",
            )
        slide_selection = projected.value
        assert slide_selection is not None
        if committee_yaml_path is not None:
            store = committee_store or FALLBACK_COMMITTEE_STORE
            previous = store.load(committee_yaml_path)
            merged_rows, committee_document = merge_committee(
                previous,
                slide_selection.artifact.records,
            )
            slide_selection = SlideSelection(
                artifact=Artifact(
                    contract=slide_selection.artifact.contract,
                    schema_version=slide_selection.artifact.schema_version,
                    run_id=slide_selection.artifact.run_id,
                    records=merged_rows,
                ),
                excluded_by_reason=slide_selection.excluded_by_reason,
                committee_document=committee_document,
            )
            checked = SLIDES_V1.validate(slide_selection.artifact, context)
            if not checked.is_valid:
                raise ContractValidationError(
                    checked.diagnostics,
                    "invalid slide contract",
                )
        selected.append(SLIDES_V1.encode(slide_selection.artifact))

    return tuple(selected), slide_selection


__all__ = ["prepare_artifacts", "validate_catalog_coverage"]
