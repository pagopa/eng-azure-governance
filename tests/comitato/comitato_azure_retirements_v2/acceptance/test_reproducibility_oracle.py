from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from src.comitato.comitato_azure_retirements_v2.src.application import replay
from src.comitato.comitato_azure_retirements_v2.src.config import RuntimeConfig
from src.comitato.comitato_azure_retirements_v2.src.domain.execution import (
    ReportSelector,
    RunRequest,
)
from src.comitato.comitato_azure_retirements_v2.src.reports.catalog import (
    DEFAULT_REPORT_CATALOG,
)
from tests.comitato.comitato_azure_retirements_v2.acceptance.harness import (
    load_scenario,
    read_workbook_rows,
    run_scenario,
)


FIXTURES = Path(__file__).parent.parent / "fixtures"
SCENARIO = "s01_explicitly_correlated"


class ReplayStore:
    candidate: Any = None

    def publish(self, candidate: Any) -> Any:
        self.candidate = candidate
        return type(
            "ReplayReceipt",
            (),
            {"generation": "2026/07", "current_reference": "2026/07"},
        )()


def _replay_application(store: ReplayStore) -> Any:
    return type(
        "ReplayApplication",
        (),
        {
            "report_catalog": DEFAULT_REPORT_CATALOG,
            "publication_store": store,
        },
    )()


def _live_run(tmp_path: Path, name: str):
    return run_scenario(
        load_scenario(FIXTURES / SCENARIO),
        tmp_path / name,
        support_destination=tmp_path / f"{name}-support",
    )


def _copy_support_bundle(tmp_path: Path, result: Any, name: str) -> Path:
    bundle = tmp_path / name
    bundle.mkdir()
    for relative, data in result.support_tree.items():
        target = bundle / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return bundle


def _workbook_rows(data: bytes) -> tuple[tuple[str, ...], ...]:
    return read_workbook_rows(data)


def _replay_config(
    bundle: Path,
    tmp_path: Path,
    *,
    refresh_committee: bool = False,
    committee_yaml_path: Path | None = None,
) -> RuntimeConfig:
    return RuntimeConfig(
        request=RunRequest(
            selector=ReportSelector.ALL,
            as_of_date=None,
        ),
        replay_bundle_path=bundle,
        refresh_committee=refresh_committee,
        output_path=tmp_path / "replay-output",
        committee_yaml_path=committee_yaml_path
        or tmp_path / "committee-editoriale.yaml",
    )


def test_same_live_run_is_byte_stable_and_xlsx_semantically_stable(
    tmp_path: Path,
) -> None:
    first = _live_run(tmp_path, "live-a")
    second = _live_run(tmp_path, "live-b")

    assert first.exit_status == 0
    assert second.exit_status == 0
    assert first.stderr_jsonl == b""
    assert second.stderr_jsonl == b""

    assert set(first.current_tree) == set(second.current_tree)
    for name in first.current_tree:
        if name.endswith(".xlsx"):
            assert _workbook_rows(first.current_tree[name]) == _workbook_rows(
                second.current_tree[name]
            )
        else:
            assert first.current_tree[name] == second.current_tree[name]
    assert first.support_tree == second.support_tree


def test_live_to_replay_preserves_non_slide_artifacts(
    tmp_path: Path,
) -> None:
    live = _live_run(tmp_path, "live")
    bundle = _copy_support_bundle(tmp_path, live, "replay-bundle")
    store = ReplayStore()

    result = replay.run_replay(
        _replay_config(bundle, tmp_path),
        _replay_application(store),
    )

    assert result.exit_status == 0
    replay_artifacts = {
        item.logical_path: item.data for item in store.candidate.artifacts
    }
    for name, data in live.current_tree.items():
        assert name in replay_artifacts
        if name.endswith(".xlsx"):
            assert _workbook_rows(data) == _workbook_rows(replay_artifacts[name])
        else:
            assert data == replay_artifacts[name]


def test_replay_refresh_committee_changes_only_expected_slide_columns(
    tmp_path: Path,
) -> None:
    live = _live_run(tmp_path, "live")
    bundle = _copy_support_bundle(tmp_path, live, "refresh-bundle")
    original_slide = live.current_tree["03_azure_retirements_slide.xlsx"]
    original_rows = _workbook_rows(original_slide)
    header = original_rows[0]
    item_id_index = header.index("id_elemento")
    original_description_index = header.index("descrizione_originale_completa")
    item_id = original_rows[1][item_id_index]
    original_description = original_rows[1][original_description_index]

    committee_yaml_path = tmp_path / "committee.yaml"
    committee_yaml_path.write_text(
        yaml.safe_dump(
            {
                item_id: {
                    "comitato_descrizione": (
                        "Azure Storage - migrare S01 prima della scadenza"
                        "\n\nSuggerimento: pianificare il passaggio."
                    ),
                    "comitato_fonti": [
                        {
                            "titolo": "Microsoft Learn",
                            "url": "https://learn.microsoft.com/azure/storage",
                        }
                    ],
                    "comitato_retirement_date": "03/31/2027",
                    "descrizione_originale_completa": original_description,
                    "link_fonti": [],
                    "retirement_date": [],
                }
            },
            allow_unicode=True,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    store = ReplayStore()
    replay.run_replay(
        _replay_config(
            bundle,
            tmp_path,
            refresh_committee=True,
            committee_yaml_path=committee_yaml_path,
        ),
        _replay_application(store),
    )
    replay_artifacts = {
        item.logical_path: item.data for item in store.candidate.artifacts
    }

    for name, data in live.current_tree.items():
        if name == "03_azure_retirements_slide.xlsx":
            continue
        assert replay_artifacts[name] == data

    refreshed_rows = _workbook_rows(replay_artifacts["03_azure_retirements_slide.xlsx"])
    refreshed_header = refreshed_rows[0]
    row = dict(zip(refreshed_header, refreshed_rows[1], strict=True))
    assert row["comitato_descrizione"] == (
        "Azure Storage - migrare S01 prima della scadenza"
        "\n\nSuggerimento: pianificare il passaggio."
    )
    assert row["comitato_retirement_date"] == "31/03/2027"
    assert row["descrizione_originale_completa"] == original_description


@pytest.mark.parametrize(
    "damage",
    ("missing_saved_inputs", "tampered_saved_inputs", "unsafe_saved_inputs_path"),
)
def test_replay_rejects_corrupted_staging_sidecars_deterministically(
    tmp_path: Path,
    damage: str,
) -> None:
    live = _live_run(tmp_path, "live")
    bundle = _copy_support_bundle(tmp_path, live, f"corrupt-{damage}")
    manifest_path = bundle / "publication-manifest.json"
    saved_inputs_path = bundle / "saved-acquisition-inputs.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    if damage == "missing_saved_inputs":
        saved_inputs_path.unlink()
    elif damage == "tampered_saved_inputs":
        saved_inputs = json.loads(saved_inputs_path.read_text(encoding="utf-8"))
        saved_inputs["schema_version"] = 999
        saved_inputs_path.write_text(
            json.dumps(saved_inputs, ensure_ascii=False, sort_keys=True),
            encoding="utf-8",
        )
    else:
        manifest["saved_inputs_path"] = "../outside/saved-acquisition-inputs.json"
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, sort_keys=True),
            encoding="utf-8",
        )

    store = ReplayStore()
    with pytest.raises(ValueError, match="replay bundle"):
        replay.run_replay(
            _replay_config(bundle, tmp_path),
            _replay_application(store),
        )
