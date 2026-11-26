#!/bin/sh
# Gate E2E: suite Playwright completa, sul DB dedicato `archgate_e2e` (mai quello di sviluppo,
# `manage.py e2e_reset` lo ricrea). Più lento del resto: in CI va su PR verso main e su main,
# non su ogni commit (vedi ci/README.md).
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/frontend"

echo "ci/e2e: Playwright..."
npm run e2e

echo "ci/e2e: OK"
