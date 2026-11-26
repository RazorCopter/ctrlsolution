#!/bin/sh
# Smoke test operativo minimo di CTRL Solution, eseguibile dall'host (M5 B2 §32). Verifica che
# lo stack risponda, non sostituisce i test funzionali completi (login reale, generazione report,
# ecc. - vedi deploy/README.md "Test funzionale nello stack containerizzato").
#
# Uso: deploy/scripts/smoke.sh [--project-name ctrl-solution] [--compose-file docker-compose.yml]
#      [--base-url http://localhost:8080]
#
# Nessuna credenziale nel repository: lo smoke autenticato (opzionale) legge
# SMOKE_USERNAME/SMOKE_PASSWORD dall'ambiente, se presenti, e si limita a verificare che la
# sessione/login risponda in modo coerente (non assume utenti demo in produzione, M5 B1).
set -eu

PROJECT_NAME="ctrl-solution"
COMPOSE_FILE="docker-compose.yml"
BASE_URL=""
while [ $# -gt 0 ]; do
    case "$1" in
        --project-name) PROJECT_NAME="$2"; shift 2 ;;
        --compose-file) COMPOSE_FILE="$2"; shift 2 ;;
        --base-url) BASE_URL="$2"; shift 2 ;;
        *) echo "Argomento non riconosciuto: $1" >&2; exit 2 ;;
    esac
done

compose() {
    docker compose -p "$PROJECT_NAME" -f "$COMPOSE_FILE" "$@"
}

fail=0

echo "smoke: ctrl-nginx /healthz (dentro la rete dello stack)..."
if ! compose exec -T nginx wget -q -O /dev/null http://127.0.0.1:8080/healthz; then
    echo "smoke: FALLITO - ctrl-nginx /healthz" >&2
    fail=1
fi

# Con SECURE_SSL_REDIRECT=True (baseline di produzione, M5 B2 esposizione HTTPS) Django
# risponde 301 a chi non dichiara X-Forwarded-Proto: https — esattamente il comportamento
# corretto. Qui si simula l'intestazione che Nginx Proxy Manager invia davvero (verificato
# su Docker Engine reale), non un modo per bypassare il redirect.
echo "smoke: ctrl-backend /health (via ctrl-nginx)..."
if ! compose exec -T nginx wget -q -O - --header='X-Forwarded-Proto: https' http://127.0.0.1:8080/health | grep -q '"status": *"ok"'; then
    echo "smoke: FALLITO - /health non riporta status ok" >&2
    fail=1
fi

echo "smoke: endpoint di sessione raggiungibile (401 atteso senza cookie, non 5xx)..."
STATUS=$(compose exec -T nginx wget -q -O /dev/null -S --header='X-Forwarded-Proto: https' http://127.0.0.1:8080/api/v1/auth/session 2>&1 | awk '/HTTP\// {print $2; exit}')
if [ "${STATUS:-}" != "401" ] && [ "${STATUS:-}" != "403" ]; then
    echo "smoke: ATTENZIONE - /api/v1/auth/session ha risposto '$STATUS' (atteso 401/403 senza sessione)" >&2
    fail=1
fi

if [ -n "${SMOKE_USERNAME:-}" ] && [ -n "${SMOKE_PASSWORD:-}" ] && [ -n "$BASE_URL" ]; then
    echo "smoke: login autenticato opzionale verso $BASE_URL..."
    LOGIN_STATUS=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE_URL/api/v1/auth/login" \
        -H 'Content-Type: application/json' \
        -d "{\"username\": \"${SMOKE_USERNAME}\", \"password\": \"${SMOKE_PASSWORD}\"}" || echo "000")
    if [ "$LOGIN_STATUS" != "200" ]; then
        echo "smoke: FALLITO - login autenticato ha risposto $LOGIN_STATUS" >&2
        fail=1
    fi
else
    echo "smoke: SMOKE_USERNAME/SMOKE_PASSWORD/--base-url non impostati, salto il login autenticato."
fi

if [ "$fail" -ne 0 ]; then
    echo "smoke: UNO O PIU' CONTROLLI FALLITI." >&2
    exit 1
fi
echo "smoke: tutti i controlli superati."
