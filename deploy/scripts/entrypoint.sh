#!/bin/sh
# Entrypoint del container backend (M5 B2): attende PostgreSQL, applica le migrazioni, crea i
# gruppi/ruolo (idempotente) e genera gli static, poi esegue il comando passato (gunicorn in
# produzione). Bootstrap idempotente: una singola replica backend (nessuna concorrenza sulle
# migrazioni in M5 - vedi deploy/README.md).
set -eu

: "${POSTGRES_HOST:=db}"
: "${POSTGRES_PORT:=5432}"

echo "entrypoint: attendo PostgreSQL su ${POSTGRES_HOST}:${POSTGRES_PORT}..."
attempt=0
max_attempts=60
until python - <<'PYEOF'
import os
import socket

host = os.environ.get("POSTGRES_HOST", "db")
port = int(os.environ.get("POSTGRES_PORT", "5432"))
with socket.create_connection((host, port), timeout=2):
    pass
PYEOF
do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge "$max_attempts" ]; then
        echo "entrypoint: PostgreSQL non raggiungibile dopo ${max_attempts} tentativi, abbandono." >&2
        exit 1
    fi
    sleep 2
done
echo "entrypoint: PostgreSQL raggiungibile."

python manage.py migrate --noinput
python manage.py bootstrap_roles
python manage.py collectstatic --noinput

echo "entrypoint: avvio -> $*"
exec "$@"
