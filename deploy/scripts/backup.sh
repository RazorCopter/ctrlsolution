#!/bin/sh
# Backup cifrato di CTRL Solution (DB + MEDIA_ROOT), eseguibile dall'host Ubuntu (M5 B2 §23-27).
#
# Flusso: `docker compose exec backend python manage.py backup` produce db.sql.gz + media.tar.gz
# + manifest.json in chiaro in una cartella temporanea dentro il container backend (montata su
# CTRL_DATA_DIR/backups/plain sull'host); qui si cifra ogni file con age (preferito) o GPG,
# si rimuove il plaintext (anche in caso di errore, via trap) e si applica la retention
# (14 giornalieri + 3 mensili, decisione M5 approvata).
#
# Uso:
#   deploy/scripts/backup.sh [--project-name ctrl-solution] [--compose-file docker-compose.yml]
#
# Richiede: BACKUP_RECIPIENT (chiave pubblica age, es. "age1...") OPPURE BACKUP_GPG_RECIPIENT
# (key id/email GPG) nell'ambiente. Nessuna chiave privata deve stare su questo host accanto
# ai backup: la decifratura avviene solo con la chiave privata conservata separatamente
# (vedi deploy/README.md "Backup e restore").
set -eu

PROJECT_NAME="ctrl-solution"
COMPOSE_FILE="docker-compose.yml"
while [ $# -gt 0 ]; do
    case "$1" in
        --project-name) PROJECT_NAME="$2"; shift 2 ;;
        --compose-file) COMPOSE_FILE="$2"; shift 2 ;;
        *) echo "Argomento non riconosciuto: $1" >&2; exit 2 ;;
    esac
done

CTRL_DATA_DIR="${CTRL_DATA_DIR:-./.docker-data}"
PLAIN_DIR="${CTRL_DATA_DIR}/backups/plain"
ENCRYPTED_DIR="${CTRL_DATA_DIR}/backups/encrypted"
mkdir -p "$PLAIN_DIR" "$ENCRYPTED_DIR"

compose() {
    docker compose -p "$PROJECT_NAME" -f "$COMPOSE_FILE" "$@"
}

echo "backup: eseguo manage.py backup dentro ctrl-backend..."
# BACKUP_DIR dentro il container e' la stessa cartella di PLAIN_DIR sull'host: il backend monta
# CTRL_DATA_DIR/backups/plain come /srv/backups-plain (solo per questa operazione, non un volume
# permanente del servizio - vedi deploy/README.md se si preferisce renderlo tale). L'entrypoint
# ha già reso /srv/backups-plain scrivibile solo per l'utente applicativo "app" (uid 10001): qui
# si esegue il backup con quell'utente, poi si riporta la proprietà dei file all'utente host che
# ha lanciato questo script, altrimenti il cleanup del plaintext sotto fallirebbe silenziosamente
# (bug reale trovato e corretto in M5 B2, verificato su Docker Engine reale: senza questo passo i
# file restano root:root o app:app e `rm` da un utente host non privilegiato non riesce a
# rimuoverli).
compose exec -T -e BACKUP_DIR=/srv/backups-plain backend \
    sh -c "python manage.py backup --output-dir=/srv/backups-plain" \
    || { echo "backup: manage.py backup fallito." >&2; exit 1; }
compose exec -T --user root backend chown -R "$(id -u):$(id -g)" /srv/backups-plain \
    || { echo "backup: impossibile correggere la proprietà del plaintext." >&2; exit 1; }

# L'ultima cartella creata sotto PLAIN_DIR e' il backup appena fatto.
RUN_DIR=$(find "$PLAIN_DIR" -maxdepth 1 -mindepth 1 -type d | sort | tail -n 1)
if [ -z "$RUN_DIR" ]; then
    echo "backup: nessuna cartella di backup trovata in $PLAIN_DIR." >&2
    exit 1
fi
BACKUP_ID=$(basename "$RUN_DIR")
echo "backup: $BACKUP_ID generato in $RUN_DIR"

cleanup() {
    rm -rf "$RUN_DIR"
}
trap cleanup EXIT INT TERM

ENC_RUN_DIR="${ENCRYPTED_DIR}/${BACKUP_ID}"
mkdir -p "$ENC_RUN_DIR"
cp "$RUN_DIR/manifest.json" "$ENC_RUN_DIR/manifest.json"

encrypt_one() {
    src="$1"
    dst="$2"
    if [ -n "${BACKUP_RECIPIENT:-}" ] && command -v age >/dev/null 2>&1; then
        age -r "$BACKUP_RECIPIENT" -o "$dst" "$src"
    elif [ -n "${BACKUP_GPG_RECIPIENT:-}" ] && command -v gpg >/dev/null 2>&1; then
        gpg --batch --yes --trust-model always -r "$BACKUP_GPG_RECIPIENT" --output "$dst" --encrypt "$src"
    else
        echo "backup: nessun destinatario di cifratura configurato (BACKUP_RECIPIENT per age" \
             "o BACKUP_GPG_RECIPIENT per GPG) o nessuno dei due strumenti installato." >&2
        echo "backup: la cifratura e' OBBLIGATORIA (decisione M5): backup NON completato." >&2
        return 1
    fi
}

echo "backup: cifro db.sql.gz e media.tar.gz..."
encrypt_one "$RUN_DIR/db.sql.gz" "$ENC_RUN_DIR/db.sql.gz.enc"
encrypt_one "$RUN_DIR/media.tar.gz" "$ENC_RUN_DIR/media.tar.gz.enc"

echo "backup: $BACKUP_ID cifrato in $ENC_RUN_DIR"

# --- Retention: 14 giornalieri + 3 mensili (decisione M5 approvata) ---
# "Mensile" = il primo backup del mese (per backup_id, ordine lessicografico = cronologico).
# Non si cancella mai l'unico backup rimasto.
echo "backup: applico la retention (14 giornalieri + 3 mensili)..."
ALL_IDS=$(find "$ENCRYPTED_DIR" -maxdepth 1 -mindepth 1 -type d -printf '%f\n' | sort)
TOTAL=$(printf '%s\n' "$ALL_IDS" | wc -l)
if [ "$TOTAL" -le 1 ]; then
    echo "backup: un solo backup presente, nessuna retention da applicare."
else
    MONTHLY_KEEP=$(printf '%s\n' "$ALL_IDS" | awk '{m=substr($0,1,6); if (m!=last) {print; last=m}}' | tail -n 3)
    DAILY_KEEP=$(printf '%s\n' "$ALL_IDS" | tail -n 14)
    KEEP=$(printf '%s\n%s\n' "$DAILY_KEEP" "$MONTHLY_KEEP" | sort -u)
    for id in $ALL_IDS; do
        if ! printf '%s\n' "$KEEP" | grep -qx "$id"; then
            echo "backup: rimuovo backup fuori retention: $id"
            rm -rf "${ENCRYPTED_DIR}/${id}"
        fi
    done
fi

echo "backup: completato ($BACKUP_ID)."
