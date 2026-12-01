from __future__ import annotations

from src.comitato.comitato_azure_retirements_v2.src.application.pipeline import (
    validate_catalog_coverage,
)


class _Catalog:
    subscription_ids = ("sub-a",)


def test_pipeline_validates_known_catalog_subscription() -> None:
    validate_catalog_coverage(
        ("sub-a",),
        (),
        _Catalog(),
        report="advisor",
        run_id="pipeline-test",
    )
