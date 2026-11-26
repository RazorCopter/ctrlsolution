#!/bin/sh
# Gate frontend: eslint+prettier, tsc, Vitest, build. Richiede `npm ci` già eseguito (non lo
# esegue qui: in CI va nella cache-restore/install dello stage, non in ogni gate).
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/frontend"

echo "ci/frontend: lint (eslint + prettier)..."
npm run lint

echo "ci/frontend: typecheck..."
npm run typecheck

echo "ci/frontend: Vitest..."
npx vitest run

echo "ci/frontend: build..."
npm run build

echo "ci/frontend: OK"
