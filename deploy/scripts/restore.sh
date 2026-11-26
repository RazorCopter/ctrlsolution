#!/bin/sh
# Ripristino di un backup cifrato di CTRL Solution (M5 B2 §28-29). Operazione DISTRUTTIVA:
# sovrascrive il database e MEDIA_ROOT correnti dello stack indicato. Richiede una doppia
# conferma esplicita del backup_id, per non poter essere lanciato per errore con argomenti
# copiati da un'altra riga.
#
# Uso:
#   deploy/scripts/restore.sh --backup <backup_id> --confirm-restore <backup_id> \
#       [--project-name ctrl-solution] [--compose-file docker-compose.yml]
#
# Richiede BACKUP_IDENTITY (percorso alla chiave privata age) o BACKUP_GPG_PASSPHRASE/la chiave
# privata GPG già importata nel portachiavi di chi esegue lo script - la chiave privata NON vive
# in questo repository né sull'host accanto ai backup (vedi deploy/README.md).
set -eu

PROJECT_NAME="ctrl-solution"
COMPOSE_FILE="docker-compose.yml"
BACKUP_ID=""
CONFIRM_ID=""
while [ $# -gt 0 ]; do
    case "$1" in
        --backup) BACKUP_ID="$2"; shift 2 ;;
        --confirm-restore) CONFIRM_ID="$2"; shift 2 ;;
        --project-name) PROJECT_NAME="$2"; shift 2 ;;
        --compose-file) COMPOSE_FILE="$2"; shift 2 ;;
        *) echo "Argomento non riconosciuto: $1" >&2; exit 2 ;;
    esac
done

if [ -z "$BACKUP_ID" ] || [ -z "$CONFIRM_ID" ] || [ "$BACKUP_ID" != "$CONFIRM_ID" ]; then
    echo "restore: servono --backup <id> E --confirm-restore <id> con lo STESSO id." >&2
    echo "restore: operazione distruttiva, nessuna via indiretta per confermarla." >&2
    exit 2
fi

CTRL_DATA_DIR="${CTRL_DATA_DIR:-./.docker-data}"
ENCRYPTED_DIR="${CTRL_DATA_DIR}/backups/encrypted/${BACKUP_ID}"
if [ ! -d "$ENCRYPTED_DIR" ]; then
    echo "restore: backup $BACKUP_ID non trovato in $ENCRYPTED_DIR" >&2
    exit 1
fi

compose() {
    docker compose -p "$PROJECT_NAME" -f "$COMPOSE_FILE" "$@"
}

PLAIN_DIR="${CTRL_DATA_DIR}/backups/restore-tmp/${BACKUP_ID}"
mkdir -p "$PLAIN_DIR"
cleanup() {
    echo "restore: pulizia dei file in chiaro temporanei..."
    rm -rf "$PLAIN_DIR"
}
trap cleanup EXIT INT TERM

cp "$ENCRYPTED_DIR/manifest.json" "$PLAIN_DIR/manifest.json"

decrypt_one() {
    src="$1"
    dst="$2"
    if [ -n "${BACKUP_IDENTITY:-}" ] && command -v age >/dev/null 2>&1; then
        age -d -i "$BACKUP_IDENTITY" -o "$dst" "$src"
    elif command -v gpg >/dev/null 2>&1; then
        gpg --batch --yes --output "$dst" --decrypt "$src"
    else
        echo "restore: nessuno strumento di decifratura disponibile (age con BACKUP_IDENTITY, o gpg)." >&2
        return 1
    fi
}

echo "restore: decifro il backup $BACKUP_ID..."
decrypt_one "$ENCRYPTED_DIR/db.sql.gz.enc" "$PLAIN_DIR/db.sql.gz"
decrypt_one "$ENCRYPTED_DIR/media.tar.gz.enc" "$PLAIN_DIR/media.tar.gz"

echo "restore: FERMO lo stack applicativo (backend/frontend/nginx; il database resta attivo)..."
compose stop backend frontend nginx

DB_SERVICE_RUNNING=$(compose ps -q db || true)
if [ -z "$DB_SERVICE_RUNNING" ]; then
    echo "restore: il servizio db non risulta attivo, lo avvio e attendo che sia pronto..."
    compose up -d db
    compose exec -T db sh -c 'until pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"; do sleep 1; done'
fi

echo "restore: svuoto lo schema del database CTRL (solo ctrl-db, mai altri stack) perché"
echo "         manage.py restore applica un dump completo (schema+dati): se lo schema esistesse"
echo "         già (dalle migrazioni applicate ai precedenti avvii) il restore del dump fallirebbe"
echo "         su ogni oggetto duplicato (trigger, tabelle) - verificato su Docker Engine reale."
compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 \
    -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"'

echo "restore: eseguo manage.py restore dentro un container backend temporaneo..."
compose run --rm \
    -e BACKUP_DIR=/srv/backups-plain \
    -v "$(cd "$PLAIN_DIR" && pwd):/srv/backups-plain/${BACKUP_ID}:ro" \
    backend \
    python manage.py restore "/srv/backups-plain/${BACKUP_ID}" --confirm

echo "restore: riavvio lo stack applicativo..."
compose up -d backend frontend nginx

echo "restore: attendo che backend sia healthy..."
ATTEMPTS=0
until [ "$(compose ps backend --format '{{.Health}}' 2>/dev/null)" = "healthy" ]; do
    ATTEMPTS=$((ATTEMPTS + 1))
    if [ "$ATTEMPTS" -ge 60 ]; then
        echo "restore: backend non è diventato healthy in tempo utile." >&2
        exit 1
    fi
    sleep 2
done

echo "restore: smoke test..."
"$(dirname "$0")/smoke.sh" --project-name "$PROJECT_NAME" --compose-file "$COMPOSE_FILE"

echo "restore: $BACKUP_ID ripristinato con successo."
