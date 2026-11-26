#!/bin/sh
# Orchestratore locale dei gate (M5 B3): utile per riprodurre in un colpo il gate di un commit/PR
# senza un provider CI. E2E e deploy-checks sono esclusi di default (più lenti/con prerequisiti
# infrastrutturali): passare --with-e2e / --with-deploy-checks per includerli.
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WITH_E2E=0
WITH_DEPLOY=0
for arg in "$@"; do
    case "$arg" in
        --with-e2e) WITH_E2E=1 ;;
        --with-deploy-checks) WITH_DEPLOY=1 ;;
    esac
done

"$ROOT/ci/run-backend.sh"
"$ROOT/ci/run-frontend.sh"
"$ROOT/ci/run-security.sh"
[ "$WITH_E2E" = "1" ] && "$ROOT/ci/run-e2e.sh"
[ "$WITH_DEPLOY" = "1" ] && "$ROOT/ci/run-deploy-checks.sh"

echo "ci: tutti i gate richiesti sono OK"
