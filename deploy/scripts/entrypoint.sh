#!/bin/sh
# Entrypoint del container backend (M5 B2): corregge i permessi dei bind mount da host, attende
# PostgreSQL, applica le migrazioni, crea i gruppi/ruolo (idempotente) e genera gli static, poi
# esegue il comando passato (gunicorn in produzione) come utente non privilegiato. Bootstrap
# idempotente: una singola replica backend (nessuna concorrenza sulle migrazioni in M5 - vedi
# deploy/README.md).
#
# Gira come root SOLO per il passaggio di chown sotto: un bind mount da host (es. MEDIA_ROOT su
# CTRL_DATA_DIR/media) arriva come root:root, non scrivibile dall'utente applicativo "app"
# (uid 10001) — verificato su Docker Engine reale in M5 B2 (senza questo passaggio /health resta
# 503 per sempre). Tutto il resto, migrazioni comprese, gira già come "app" via `gosu`.
set -eu

: "${POSTGRES_HOST:=db}"
: "${POSTGRES_PORT:=5432}"
: "${MEDIA_ROOT:=/app/media}"
: "${BACKUP_DIR:=}"

# /srv/backups-plain è sempre montato da docker-compose.yml (scratch per `manage.py backup`,
# vedi deploy/scripts/backup.sh), anche quando BACKUP_DIR non è impostato nell'ambiente: va
# corretto comunque, altrimenti `docker compose exec -e BACKUP_DIR=... backend manage.py backup`
# fallirebbe più tardi per lo stesso motivo del bind mount di MEDIA_ROOT.
for dir in "$MEDIA_ROOT" "$BACKUP_DIR" /srv/backups-plain; do
    if [ -n "$dir" ]; then
        # `|| true`: un bind mount montato :ro (es. il backup decifrato letto da restore.sh)
        # non va mai scritto qui, e il tentativo deve essere innocuo, non un errore fatale
        # (verificato su Docker Engine reale: senza `|| true` un mount :ro interrompeva il
        # restore con `set -eu`, che qui resta attivo per ogni altro comando).
        mkdir -p "$dir" 2>/dev/null || true
        chown -R app:app "$dir" 2>/dev/null || true
    fi
done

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

# `manage.py restore` carica un dump SQL completo (schema + dati, incluso il trigger di
# immutabilità dei report): se qui si applicassero prima le migrazioni normali, lo schema
# esisterebbe già e il restore del dump fallirebbe su ogni oggetto già creato (es. "function
# ... already exists") — verificato su Docker Engine reale in M5 B2. Il restore si aspetta un
# database vuoto (schema droppato dall'orchestratore, `deploy/scripts/restore.sh`), quindi qui si
# saltano migrate/bootstrap/collectstatic solo per questo comando specifico.
case " $* " in
    *" manage.py restore "*)
        echo "entrypoint: comando di restore rilevato, salto migrate/bootstrap/collectstatic (il dump li contiene già)."
        ;;
    *)
        gosu app python manage.py migrate --noinput
        gosu app python manage.py bootstrap_roles
        gosu app python manage.py collectstatic --noinput
        ;;
esac

echo "entrypoint: avvio (come app, uid 10001) -> $*"
exec gosu app "$@"
