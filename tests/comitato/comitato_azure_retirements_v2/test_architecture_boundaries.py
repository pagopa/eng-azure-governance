from __future__ import annotations

import ast
from pathlib import Path

COMPONENT_ROOT = (
    Path(__file__).resolve().parents[3] / "src/comitato/comitato_azure_retirements_v2"
)
SRC_ROOT = COMPONENT_ROOT / "src"
CANONICAL_PREFIX = "src.comitato.comitato_azure_retirements_v2.src"


def _module_name(path: Path) -> str:
    relative = path.relative_to(SRC_ROOT).with_suffix("")
    parts = relative.parts
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join((CANONICAL_PREFIX, *parts))


def _resolved_from_import(
    source_module: str,
    source_path: Path,
    node: ast.ImportFrom,
) -> str:
    if node.level == 0:
        if node.module:
            return node.module
        return ""

    package_parts = source_module.split(".")
    if source_path.name != "__init__.py":
        package_parts = package_parts[:-1]
    ascend = node.level - 1
    if ascend:
        package_parts = package_parts[:-ascend]
    if node.module:
        package_parts.extend(node.module.split("."))
    return ".".join(package_parts)


def _target_module(alias: str, source_module: str, source_path: Path) -> str:
    if alias.startswith(CANONICAL_PREFIX):
        return alias
    if source_path.name == "__init__.py":
        package = source_module
    else:
        package = source_module.rpartition(".")[0]
    if alias.startswith("."):
        return ""
    return ".".join(filter(None, (package, alias)))


def _layer(module: str) -> str:
    prefix = CANONICAL_PREFIX + "."
    if not module.startswith(prefix):
        return ""
    remainder = module[len(prefix) :]
    return remainder.split(".", 1)[0]


def test_layer_boundaries_for_domain_and_reports() -> None:
    violations: list[str] = []
    forbidden_domain_targets = {
        "acquisition",
        "adapters",
        "application",
        "contracts",
        "publication",
        "reports",
    }

    for path in sorted(SRC_ROOT.rglob("*.py")):
        source_module = _module_name(path)
        source_layer = _layer(source_module)
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

        for node in ast.walk(tree):
            targets: list[tuple[int, str]] = []
            if isinstance(node, ast.Import):
                targets.extend((node.lineno, alias.name) for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                base = _resolved_from_import(source_module, path, node)
                if base:
                    targets.append((node.lineno, base))
                else:
                    targets.extend(
                        (node.lineno, alias.name)
                        for alias in node.names
                        if alias.name != "*"
                    )

            for line, target in targets:
                resolved = (
                    target
                    if target.startswith(CANONICAL_PREFIX)
                    else _target_module(target, source_module, path)
                )
                target_layer = _layer(resolved)

                if (
                    source_layer == "domain"
                    and target_layer in forbidden_domain_targets
                ):
                    violations.append(
                        f"{path.relative_to(COMPONENT_ROOT)}:{line}: "
                        f"{source_module} -> {resolved} "
                        "(domain must not import other layers)"
                    )
                elif source_layer == "reports" and target_layer == "application":
                    violations.append(
                        f"{path.relative_to(COMPONENT_ROOT)}:{line}: "
                        f"{source_module} -> {resolved} "
                        "(reports must not import application)"
                    )
                elif (
                    source_layer == "application"
                    and path.name != "composition.py"
                    and target_layer == "adapters"
                ):
                    violations.append(
                        f"{path.relative_to(COMPONENT_ROOT)}:{line}: "
                        f"{source_module} -> {resolved} "
                        "(application except composition must not import adapters)"
                    )
                elif source_layer == "contracts" and target_layer in {
                    "adapters",
                    "application",
                    "publication",
                    "reports",
                }:
                    violations.append(
                        f"{path.relative_to(COMPONENT_ROOT)}:{line}: "
                        f"{source_module} -> {resolved} "
                        "(contracts must not import adapters, application, publication, or reports)"
                    )

    assert not violations, "\n".join(violations)


def test_shared_error_reexports_keep_class_identity() -> None:
    from src.comitato.comitato_azure_retirements_v2.src.adapters.azure.advisor_enrichment import (
        AdvisorEnrichmentError as ReexportedAdvisorEnrichmentError,
    )
    from src.comitato.comitato_azure_retirements_v2.src.application.orchestration_errors import (
        ApplicationError as ReexportedApplicationError,
    )
    from src.comitato.comitato_azure_retirements_v2.src.application.orchestration_errors import (
        ContractValidationError as ReexportedContractValidationError,
    )
    from src.comitato.comitato_azure_retirements_v2.src.application.orchestration_errors import (
        PlatformCoverageError as ReexportedPlatformCoverageError,
    )
    from src.comitato.comitato_azure_retirements_v2.src.domain.errors import (
        AdvisorEnrichmentError,
        ApplicationError,
        ContractValidationError,
        PlatformCoverageError,
    )

    assert ReexportedApplicationError is ApplicationError
    assert ReexportedPlatformCoverageError is PlatformCoverageError
    assert ReexportedContractValidationError is ContractValidationError
    assert ReexportedAdvisorEnrichmentError is AdvisorEnrichmentError
