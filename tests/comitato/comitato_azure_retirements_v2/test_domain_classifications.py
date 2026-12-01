from src.comitato.comitato_azure_retirements_v2.src.contracts.committee import (
    CommitteeMergeAction,
    classify_committee_merge_action,
)
from src.comitato.comitato_azure_retirements_v2.src.domain.dates import DateStatus


def test_date_status_has_stable_contract_values():
    assert DateStatus.DATA_NOT_AVAILABLE.value == "Data non disponibile"
    assert DateStatus.CONFLICTING_DATES.value == "Date discordanti"
    assert DateStatus.EXPIRED.value == "Scaduta"
    assert DateStatus.UPCOMING.value == "In scadenza"


def test_committee_merge_action_classifies_new_reset_and_unchanged():
    row = {
        "id_elemento": "item-1",
        "descrizione_originale_completa": "Original",
    }
    assert classify_committee_merge_action({}, row) is CommitteeMergeAction.NEW
    assert (
        classify_committee_merge_action(
            {"item-1": {"descrizione_originale_completa": "Original"}},
            row,
        )
        is CommitteeMergeAction.UNCHANGED
    )
    assert (
        classify_committee_merge_action(
            {"item-1": {"descrizione_originale_completa": "Changed"}},
            row,
        )
        is CommitteeMergeAction.RESET_ON_SOURCE_CHANGE
    )
