#!/usr/bin/env bash

set -euo pipefail

usage() {
  echo "Usage: ./terraform.sh {init|plan|apply|destroy} org [args]" >&2
}

action="${1:-}"
environment="${2:-}"

case "${action}" in
  init|plan|apply|destroy) ;;
  *)
    usage
    exit 1
    ;;
esac

if [[ -z "${environment}" || "${environment}" != "org" || ! -d "./env/${environment}" ]]; then
  echo "Error: environment must be 'org' and exist under ./env." >&2
  usage
  exit 1
fi

backend_ini="./env/${environment}/backend.ini"
backend_config="./env/${environment}/backend.tfvars"
terraform_vars="./env/${environment}/terraform.tfvars"

for required_file in "${backend_ini}" "${backend_config}" "${terraform_vars}"; do
  if [[ ! -f "${required_file}" ]]; then
    echo "Error: required file ${required_file} was not found." >&2
    exit 1
  fi
done

shift 2

# shellcheck source=/dev/null
source "${backend_ini}"
if [[ -z "${subscription:-}" ]]; then
  echo "Error: subscription is not set in ${backend_ini}." >&2
  exit 1
fi

az account set -s "${subscription}"

if [[ "${action}" == "init" ]]; then
  terraform init -reconfigure -backend-config="${backend_config}" "$@"
  exit 0
fi

terraform init -reconfigure -backend-config="${backend_config}"
terraform "${action}" -var-file="${terraform_vars}" -compact-warnings "$@"
