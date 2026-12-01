from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import yaml

from src.comitato.comitato_azure_retirements_v2.src.adapters.filesystem.committee_yaml import (
    write_tsv,
)
from src.comitato.comitato_azure_retirements_v2.src.contracts.committee import merge
from tests.comitato.comitato_azure_retirements_v2.acceptance.harness import (
    load_scenario,
    read_workbook_rows,
    run_scenario,
)


FIXTURES = Path(__file__).parent.parent / "fixtures"
REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
COMPONENT_ROOT = REPOSITORY_ROOT / "src/comitato/comitato_azure_retirements_v2"


def _live_support_bundle(tmp_path: Path) -> tuple[Path, dict[str, bytes]]:
    result = run_scenario(
        load_scenario(FIXTURES / "s01_explicitly_correlated"),
        tmp_path / "exports",
        support_destination=tmp_path / "support",
    )
    assert result.exit_status == 0
    bundle = tmp_path / "replay-bundle"
    bundle.mkdir()
    for relative, data in result.support_tree.items():
        target = bundle / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return bundle, result.current_tree


def test_canonical_committee_merge_and_tsv_writer_protect_editorial_contract(
    tmp_path: Path,
) -> None:
    rows = [
        {
            "id_elemento": "item-skill-contract",
            "descrizione_originale_completa": (
                "Azure Functions support for .NET 8\nends in\tMarch"
            ),
            "link_fonti": (
                "https://learn.microsoft.com/azure/azure-functions/update"
                "; https://portal.azure.com/resource"
            ),
        }
    ]

    merged_rows, document = merge({}, rows)

    assert len(merged_rows) == 1
    record = dict(merged_rows[0].values)
    assert record["comitato_descrizione"] == ""
    assert record["comitato_retirement_date"] == ""
    assert document["item-skill-contract"]["comitato_fonti"] == []
    assert document["item-skill-contract"]["link_fonti"] == [
        "https://learn.microsoft.com/azure/azure-functions/update"
    ]

    document["item-skill-contract"]["comitato_descrizione"] = (
        "Azure Functions - supporto per .NET 8 in ritiro"
    )
    document["item-skill-contract"]["comitato_fonti"] = [
        {
            "titolo": "Aggiornare Azure Functions",
            "url": "https://learn.microsoft.com/azure/azure-functions/update",
        }
    ]
    tsv_path = tmp_path / "comitato_editoriale.yaml"
    write_tsv(tsv_path, document)

    tsv = tsv_path.with_suffix(".tsv").read_text(encoding="utf-8")
    assert "item-skill-contract" in tsv
    assert "comitato_fonti" in tsv
    assert "Azure Functions - supporto per .NET 8 in ritiro" in tsv
    assert "Microsoft Learn" not in tsv


def test_offline_launcher_replay_refresh_is_published_and_preserves_yaml(
    tmp_path: Path,
) -> None:
    bundle, live_exports = _live_support_bundle(tmp_path)
    slide = live_exports["03_azure_retirements_slide.xlsx"]
    workbook = read_workbook_rows(slide)
    header = workbook[0]
    item_id = dict(zip(header, workbook[1], strict=True))["id_elemento"]
    original_description = dict(zip(header, workbook[1], strict=True))[
        "descrizione_originale_completa"
    ]

    committee_yaml_path = tmp_path / "comitato_editoriale.yaml"
    committee_document = {
        item_id: {
            "comitato_descrizione": "Azure Storage - migrazione S01 pianificata",
            "comitato_fonti": [
                {
                    "titolo": "Microsoft Storage",
                    "url": "https://learn.microsoft.com/azure/storage",
                }
            ],
            "comitato_retirement_date": "03/31/2027",
            "descrizione_originale_completa": original_description,
            "link_fonti": [],
            "retirement_date": [],
        }
    }
    committee_yaml_path.write_text(
        yaml.safe_dump(
            committee_document,
            allow_unicode=True,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    original_yaml = committee_yaml_path.read_bytes()
    output_root = tmp_path / "published"

    completed = subprocess.run(
        [
            str(COMPONENT_ROOT / ".venv/bin/python"),
            str(COMPONENT_ROOT / "comitato-azure-retirements-v2.py"),
            "--replay-bundle",
            str(bundle),
            "--refresh-committee",
            "--committee-yaml",
            str(committee_yaml_path),
            "--output-path",
            str(output_root),
            "--output-format",
            "json",
            "--no-debug-log",
        ],
        cwd=REPOSITORY_ROOT,
        env={**os.environ, "PYTHONPATH": str(REPOSITORY_ROOT)},
        capture_output=True,
        check=False,
        text=False,
    )

    assert completed.returncode == 0, completed.stderr.decode("utf-8")
    payload = json.loads(completed.stdout.decode("utf-8").strip())
    assert payload["status"] == "published"
    assert payload["exit_status"] == 0
    assert committee_yaml_path.read_bytes() == original_yaml
