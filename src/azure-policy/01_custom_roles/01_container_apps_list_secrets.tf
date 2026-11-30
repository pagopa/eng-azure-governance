resource "azurerm_role_definition" "container_app_secrets" {
  name        = "PagoPA Container Apps List Secrets"
  scope       = data.azurerm_management_group.pagopa.id
  description = "List-only access to Container App secrets"

  permissions {
    actions = [
      "Microsoft.App/jobs/listSecrets/action",
      "Microsoft.App/containerApps/listSecrets/action"
    ]
  }
}
