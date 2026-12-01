from pathlib import Path

from src.comitato.comitato_azure_retirements_v2.src.contracts.committee import (
    CommitteeMergeAction,
)
from src.comitato.comitato_azure_retirements_v2.src.domain.dates import DateStatus
from src.comitato.comitato_azure_retirements_v2.src.domain.execution import RunStage
from src.comitato.comitato_azure_retirements_v2.src.publication.model import (
    PublicationState,
)


COMPONENT = (
    Path(__file__).resolve().parents[3] / "src/comitato/comitato_azure_retirements_v2"
)
REPOSITORY = COMPONENT.parents[2]
ARCHITECTURE = COMPONENT / "ARCHITECTURE.md"

MARKERS = (
    "ARCHITECTURE-LAYERS",
    "ARCHITECTURE-RUN-STAGES",
    "ARCHITECTURE-PUBLICATION-STATES",
    "ARCHITECTURE-DOMAIN-CLASSIFICATIONS",
)


def test_architecture_document_has_exact_mermaid_markers():
    text = ARCHITECTURE.read_text(encoding="utf-8")
    assert text.count("```mermaid") == 4
    for marker in MARKERS:
        assert text.count(f"<!-- {marker} -->") == 1


def test_architecture_enum_marker_ids_match_real_enums():
    text = ARCHITECTURE.read_text(encoding="utf-8")
    declared = {
        marker: {
            line.strip()
            for line in text.splitlines()
            if line.strip().startswith(marker + "::")
        }
        for marker in MARKERS
    }
    assert {
        value.strip().removeprefix("ARCHITECTURE-RUN-STAGES::")
        for value in declared["ARCHITECTURE-RUN-STAGES"]
    } == {stage.value for stage in RunStage}
    assert {
        value.strip().removeprefix("ARCHITECTURE-PUBLICATION-STATES::")
        for value in declared["ARCHITECTURE-PUBLICATION-STATES"]
    } == {state.value for state in PublicationState}
    assert {
        value.strip().removeprefix("ARCHITECTURE-DOMAIN-CLASSIFICATIONS::")
        for value in declared["ARCHITECTURE-DOMAIN-CLASSIFICATIONS"]
    } == {
        *(status.value for status in DateStatus),
        *(action.value for action in CommitteeMergeAction),
    }


def test_architecture_links_and_navigation_paths_exist():
    assert (COMPONENT / "AGENTS.md").is_file()
    assert (COMPONENT / "README.md").is_file()
    assert (REPOSITORY / "docs/architecture.md").is_file()
