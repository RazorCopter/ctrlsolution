#!/bin/sh
# Gate backend: ruff + suite completa. Vendor-neutral (M5 B3): nessuna sintassi specifica di un
# provider CI, chiamabile da qualunque runner che abbia un venv Python e PostgreSQL disponibili
# (vedi ci/README.md per i prerequisiti esatti: PostgreSQL raggiungibile con le stesse variabili
# POSTGRES_* usate in sviluppo/deploy).
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="${PYTHON:-$ROOT/.venv/Scripts/python}"
command -v "$PYTHON" >/dev/null 2>&1 || PYTHON="python"

echo "ci/backend: ruff..."
(cd "$ROOT/backend" && "$PYTHON" -m ruff check .)

echo "ci/backend: suite completa (pytest)..."
(cd "$ROOT/backend" && "$PYTHON" -m pytest -q -p no:cacheprovider)

echo "ci/backend: OK"
