from src.comitato.comitato_azure_retirements_v2.src.domain.execution import (
    RUN_STAGE_TRANSITIONS,
    RunStage,
)
from src.comitato.comitato_azure_retirements_v2.src.publication.model import (
    PUBLICATION_TRANSITIONS,
    PublicationState,
    validate_publication_transition,
)


def test_run_stage_transitions_cover_live_and_replay():
    assert RunStage.RUN_STARTED in RUN_STAGE_TRANSITIONS[RunStage.RUN_STARTED]
    assert RunStage.PUBLISHED in RUN_STAGE_TRANSITIONS[RunStage.PUBLICATION_COMPLETED]


def test_publication_transition_helper_rejects_illegal_transition():
    assert PublicationState.STAGED in PUBLICATION_TRANSITIONS[PublicationState.DRAFT]
    assert (
        validate_publication_transition(
            PublicationState.DRAFT,
            PublicationState.STAGED,
        )
        is True
    )
    assert (
        validate_publication_transition(
            PublicationState.COMMITTED,
            PublicationState.STAGED,
        )
        is False
    )
