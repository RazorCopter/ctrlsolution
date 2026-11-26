#!/bin/sh
# Gate pre/post-deploy: nessuna migrazione mancante, stack sano, smoke applicativo. Non costruisce
# né avvia nulla da solo: assume lo stack già `docker compose up` (vedi deploy/README.md) e un
# compose project/file coerenti con quelli passati qui.
#
# Uso:
#   ci/run-deploy-checks.sh [--project-name ctrl-solution] [--compose-file docker-compose.yml]
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PROJECT_NAME="ctrl-solution"
COMPOSE_FILE="docker-compose.yml"
while [ $# -gt 0 ]; do
    case "$1" in
        --project-name) PROJECT_NAME="$2"; shift 2 ;;
        --compose-file) COMPOSE_FILE="$2"; shift 2 ;;
        *) echo "Argomento non riconosciuto: $1" >&2; exit 2 ;;
    esac
done

compose() {
    docker compose -p "$PROJECT_NAME" -f "$ROOT/$COMPOSE_FILE" "$@"
}

echo "ci/deploy: nessuna migrazione mancante (makemigrations --check --dry-run)..."
compose exec -T backend python manage.py makemigrations --check --dry-run

echo "ci/deploy: tutti i container healthy..."
UNHEALTHY=$(compose ps --format '{{.Name}} {{.Health}}' | grep -v 'healthy$' || true)
if [ -n "$UNHEALTHY" ]; then
    echo "ci/deploy: FALLITO - container non healthy:" >&2
    echo "$UNHEALTHY" >&2
    exit 1
fi

echo "ci/deploy: smoke..."
"$ROOT/deploy/scripts/smoke.sh" --project-name "$PROJECT_NAME" --compose-file "$ROOT/$COMPOSE_FILE"

echo "ci/deploy: OK"
