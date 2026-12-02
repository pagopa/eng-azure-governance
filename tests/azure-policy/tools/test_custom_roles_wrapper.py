import os
import re
import subprocess
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[3]
WRAPPER = REPOSITORY / "src/custom-roles/terraform.sh"
ORG_SUBSCRIPTION_VARS = (
    REPOSITORY / "src/custom-roles/env/org/terraform.tfvars"
)
ASSIGNMENTS_ORG_SOURCE = (
    REPOSITORY / "src/azure-policy/04_policy_assignments/01_pagopa.tf"
)
UUID_PATTERN = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)


def write_stub(bin_dir: Path, name: str) -> None:
    stub = bin_dir / name
    stub.write_text(
        "#!/usr/bin/env bash\n"
        "printf '%s\\n' \"$0 $*\" >> \"$COMMAND_LOG\"\n"
        'if [[ "$(basename "$0")" == "az" && "$*" == *"account show"* ]]; then\n'
        '  printf "%s\\n" "00000000-0000-0000-0000-000000000000"\n'
        "fi\n",
        encoding="utf-8",
    )
    stub.chmod(0o755)


def run_wrapper(
    tmp_path: Path, *arguments: str
) -> tuple[subprocess.CompletedProcess, list[str]]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(parents=True)
    write_stub(bin_dir, "az")
    write_stub(bin_dir, "terraform")
    log = tmp_path / "commands.log"
    environment = os.environ | {
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "COMMAND_LOG": str(log),
    }
    completed = subprocess.run(
        [str(WRAPPER), *arguments],
        cwd=WRAPPER.parent,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    commands = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return completed, commands


def test_wrapper_rejects_missing_or_invalid_environment_before_external_commands(
    tmp_path,
):
    for arguments in (("plan",), ("plan", "missing")):
        completed, commands = run_wrapper(tmp_path / "_".join(arguments), *arguments)

        assert completed.returncode != 0
        assert commands == []


def test_init_uses_backend_config_once_and_preserves_arguments(tmp_path):
    completed, commands = run_wrapper(
        tmp_path, "init", "org", "-upgrade", "-input=false"
    )

    assert completed.returncode == 0, completed.stderr
    assert len([command for command in commands if "terraform init" in command]) == 1
    assert (
        "terraform init -reconfigure -backend-config=./env/org/backend.tfvars "
        "-upgrade -input=false"
    ) in commands[-1]
    assert "az account set -s ORG" in commands[0]


def test_plan_uses_environment_var_file_without_tf_var_export(tmp_path):
    completed, commands = run_wrapper(
        tmp_path, "plan", "org", "-detailed-exitcode", "-lock=false"
    )

    assert completed.returncode == 0, completed.stderr
    assert len(commands) == 3
    assert (
        "terraform init -reconfigure -backend-config=./env/org/backend.tfvars"
        in commands[1]
    )
    assert (
        "terraform plan -var-file=./env/org/terraform.tfvars -compact-warnings "
        "-detailed-exitcode -lock=false"
    ) in commands[2]
    assert "TF_VAR_subscription_id" not in WRAPPER.read_text(encoding="utf-8")


def test_org_subscription_id_is_explicit_and_matches_policy_assignment_target():
    configured_ids = set(
        UUID_PATTERN.findall(ORG_SUBSCRIPTION_VARS.read_text(encoding="utf-8"))
    )
    assignment_ids = set(
        UUID_PATTERN.findall(ASSIGNMENTS_ORG_SOURCE.read_text(encoding="utf-8"))
    )

    assert len(configured_ids) == 1
    assert configured_ids == assignment_ids
    assert "subscription_id = null" not in ORG_SUBSCRIPTION_VARS.read_text(
        encoding="utf-8"
    )
