# Azure Retirements v2 Local Guide

Use this directory as the owner of the Azure retirement evidence runtime.

- Read [ARCHITECTURE.md](ARCHITECTURE.md) before changing boundaries or state.
- Read [README.md](README.md) for operators and external contracts.
- Read [the Azure retirements rules](../../../docs/domain/azure-retirements/RULES.md)
  before changing classifications or committee dates.
- Preserve canonical namespace
  `src.comitato.comitato_azure_retirements_v2.src`.
- Keep live and replay behavior byte-compatible where the plan requires.
- Run focused tests beside native components before broader validation.
- Run `./validate-code.sh python --group retirements-v2`.
- Run `./validate-code.sh static --leaf python-typecheck`.
- Preserve the protected local retirement enrichment skill.
