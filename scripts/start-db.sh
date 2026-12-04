#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"

require_env
# Espera o banco aceitar conexões para que a API possa preparar as tabelas.
compose up -d --wait db
