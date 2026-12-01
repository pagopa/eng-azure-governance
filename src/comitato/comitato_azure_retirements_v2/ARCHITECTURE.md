# Azure Retirements v2 Architecture

This document is the local architecture reference for
`src/comitato/comitato_azure_retirements_v2`. It complements
`README.md`, `AGENTS.md`, and `docs/domain/azure-retirements/RULES.md`.

## Layer dependencies

```mermaid
flowchart LR
    accTitle: Azure Retirements v2 layer dependencies
    accDescr: Domain and contracts stay independent while adapters feed application and report layers.
    CLI["CLI"] --> application["Application"]
    composition["Composition root"] --> application
    composition --> adapters["Adapters"]
    application --> domain["Domain"]
    application --> contracts["Contracts"]
    application --> reports["Reports"]
    adapters --> domain
    reports --> contracts
    contracts --> domain
```

<!-- ARCHITECTURE-LAYERS -->

## Run lifecycle

<!-- ARCHITECTURE-RUN-STAGES -->

```mermaid
stateDiagram-v2
    accTitle: Azure Retirements v2 run lifecycle
    accDescr: Live and replay runs preserve the same stage order and stop on failure.
    [*] --> run_started
    run_started --> scope_resolved
    scope_resolved --> catalog_loaded
    catalog_loaded --> acquisition_started
    acquisition_started --> acquisition_completed
    acquisition_completed --> artifacts_prepared
    artifacts_prepared --> publication_started
    publication_started --> publication_completed
    publication_completed --> published
    published --> [*]
    scope_resolved --> failed
    catalog_loaded --> failed
    acquisition_started --> failed
    acquisition_completed --> failed
    artifacts_prepared --> failed
    publication_started --> failed
    failed --> [*]
```

ARCHITECTURE-RUN-STAGES::run_started
ARCHITECTURE-RUN-STAGES::scope_resolved
ARCHITECTURE-RUN-STAGES::catalog_loaded
ARCHITECTURE-RUN-STAGES::acquisition_started
ARCHITECTURE-RUN-STAGES::acquisition_completed
ARCHITECTURE-RUN-STAGES::artifacts_prepared
ARCHITECTURE-RUN-STAGES::publication_started
ARCHITECTURE-RUN-STAGES::publication_completed
ARCHITECTURE-RUN-STAGES::published
ARCHITECTURE-RUN-STAGES::failed

## Publication transaction

<!-- ARCHITECTURE-PUBLICATION-STATES -->

```mermaid
stateDiagram-v2
    accTitle: Atomic monthly publication and rollback
    accDescr: Logical publication state tracks export and support swaps while per-directory flags preserve rollback.
    [*] --> draft
    draft --> staged
    staged --> swapped_exports
    swapped_exports --> swapped_support
    swapped_support --> committed
    staged --> rolled_back
    swapped_exports --> rolled_back
    swapped_support --> rolled_back
    committed --> cleanup_warning
    rolled_back --> cleanup_warning
    cleanup_warning --> [*]
```

ARCHITECTURE-PUBLICATION-STATES::draft
ARCHITECTURE-PUBLICATION-STATES::staged
ARCHITECTURE-PUBLICATION-STATES::swapped_exports
ARCHITECTURE-PUBLICATION-STATES::swapped_support
ARCHITECTURE-PUBLICATION-STATES::committed
ARCHITECTURE-PUBLICATION-STATES::rolled_back
ARCHITECTURE-PUBLICATION-STATES::cleanup_warning

## Domain and editorial decisions

<!-- ARCHITECTURE-DOMAIN-CLASSIFICATIONS -->

```mermaid
stateDiagram-v2
    accTitle: Retirement date and committee editorial decisions
    accDescr: Date classification and committee merge decisions remain separate state models.
    [*] --> date_without_value
    date_without_value --> data_not_available
    date_without_value --> conflicting_dates
    date_without_value --> expired
    date_without_value --> upcoming
    [*] --> committee_action
    committee_action --> NEW
    committee_action --> UNCHANGED
    committee_action --> RESET_ON_SOURCE_CHANGE
    committee_action --> DROPPED
```

ARCHITECTURE-DOMAIN-CLASSIFICATIONS::Data non disponibile
ARCHITECTURE-DOMAIN-CLASSIFICATIONS::Date discordanti
ARCHITECTURE-DOMAIN-CLASSIFICATIONS::Scaduta
ARCHITECTURE-DOMAIN-CLASSIFICATIONS::In scadenza
ARCHITECTURE-DOMAIN-CLASSIFICATIONS::NEW
ARCHITECTURE-DOMAIN-CLASSIFICATIONS::UNCHANGED
ARCHITECTURE-DOMAIN-CLASSIFICATIONS::RESET_ON_SOURCE_CHANGE
ARCHITECTURE-DOMAIN-CLASSIFICATIONS::DROPPED

## Replay path

Live staging creates `publication-manifest.json` and
`saved-acquisition-inputs.json`. Replay reads the manifest, validates the saved
input hash, reconstructs catalog and acquisition evidence, and reuses the shared
post-acquisition pipeline. It may refresh the committee only through the
explicit `--refresh-committee` path.

## Navigation map

| Typical change | Canonical symbol / file | Rule or contract | Offline test |
| --- | --- | --- | --- |
| Normalize one source | `prepare_advisor_report` / `prepare_service_health_report` | RET-001 through RET-006 | `tests/comitato/comitato_azure_retirements_v2/reports/` |
| Change aggregation | `build_aggregate` / `contracts/aggregate_v1.py` | Aggregate TSV contract | `tests/comitato/comitato_azure_retirements_v2/contracts/test_aggregate_v1.py` |
| Change publication | `FilesystemAtomicPublicationStore` / `adapters/filesystem/publication.py` | Atomic replacement and rollback | `tests/comitato/comitato_azure_retirements_v2/adapters/test_filesystem_publication.py` |
| Change committee merge | `merge` / `contracts/committee.py` | Editorial source-change rules | `tests/comitato/comitato_azure_retirements_v2/contracts/test_committee.py` |
| Change replay | `run_replay` / `application/replay.py` | Integrity-checked saved inputs | `acceptance/test_reproducibility_oracle.py` |
