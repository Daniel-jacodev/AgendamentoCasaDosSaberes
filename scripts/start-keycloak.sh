#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"

require_env
# O Compose aguarda o banco do Keycloak para que a importação do realm possa começar.
compose up -d keycloak
echo 'Keycloak iniciado. Aguarde a importacao do realm; acompanhe com docker compose logs -f keycloak.'
