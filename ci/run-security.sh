#!/bin/sh
# Gate supply-chain: pip-audit (runtime + dev) e npm audit, con una politica esplicita invece di
# un gate binario pass/fail indifferenziato (M5 B3, IL-051/IL-060).
#
# Politica (vedi docs/M5_ASSESSMENT.md per il dettaglio):
#   - pip-audit: QUALUNQUE finding (runtime o dev) fa fallire il gate. Il progetto ha oggi zero
#     dipendenze Python vulnerabili note: una regressione deve essere visibile subito.
#   - npm audit: un finding CRITICAL/HIGH su una dipendenza RUNTIME (quelle in `dependencies`,
#     non `devDependencies`) fa fallire il gate. Un finding solo-dev (vite/vitest/playwright/
#     postcss/tinypool...) viene riportato ma non blocca: non entra nel bundle servito.
#     Eccezioni esplicite documentate (rischio accettato, non applicabile concretamente) vanno
#     elencate in ALLOWLIST sotto con il motivo, non silenziate incondizionatamente.
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="${PYTHON:-$ROOT/.venv/Scripts/python}"
command -v "$PYTHON" >/dev/null 2>&1 || PYTHON="python"

# Nome del pacchetto npm RUNTIME per cui un finding HIGH/CRITICAL è accettato come rischio
# residuo documentato (non applicabile concretamente in questo contesto): aggiornare solo dopo
# una decisione esplicita, non qui dentro silenziosamente.
# zod <4.6.6: DoS per memoria su collezioni enormi (CWE-770). Qui valida solo nel browser form
# data lato client; l'enforcement reale (dimensione payload, tipi) è lato Django. Il fix
# richiede un major (3.x -> 4.x): non eseguito in M5 B3 per decisione esplicita (IL-051).
NPM_RUNTIME_ALLOWLIST="zod"

echo "ci/security: pip-audit (runtime)..."
"$PYTHON" -m pip_audit -r "$ROOT/backend/requirements.txt" --desc 2>&1 | tee /tmp/pip-audit-runtime.log || true
if ! grep -q "No known vulnerabilities found" /tmp/pip-audit-runtime.log; then
    echo "ci/security: FALLITO - vulnerabilità note nelle dipendenze Python di runtime." >&2
    exit 1
fi

echo "ci/security: pip-audit (dev)..."
"$PYTHON" -m pip_audit -r "$ROOT/backend/requirements-dev.txt" --desc 2>&1 | tee /tmp/pip-audit-dev.log || true
if ! grep -q "No known vulnerabilities found" /tmp/pip-audit-dev.log; then
    echo "ci/security: FALLITO - vulnerabilità note nelle dipendenze Python di sviluppo." >&2
    exit 1
fi

echo "ci/security: pip check..."
"$PYTHON" -m pip check

echo "ci/security: npm audit..."
cd "$ROOT/frontend"
AUDIT_JSON=$(npm audit --json || true)
node -e "
const allow = new Set('$NPM_RUNTIME_ALLOWLIST'.split(',').map(s => s.trim()).filter(Boolean));
const data = JSON.parse(process.argv[1]);
const pkg = require('./package.json');
const runtime = new Set(Object.keys(pkg.dependencies || {}));
let blocking = [];
for (const [name, v] of Object.entries(data.vulnerabilities || {})) {
    if (!['high', 'critical'].includes(v.severity)) continue;
    const isRuntime = runtime.has(name);
    const allowed = allow.has(name);
    console.log(\`\${v.severity.toUpperCase()}\t\${name}\trisk=\${isRuntime ? 'runtime' : 'dev'}\${allowed ? ' (allowlisted)' : ''}\`);
    if (isRuntime && !allowed) blocking.push(name);
}
if (blocking.length) {
    console.error('ci/security: FALLITO - HIGH/CRITICAL non in allowlist su dipendenze runtime:', blocking.join(', '));
    process.exit(1);
}
" "$AUDIT_JSON"

echo "ci/security: OK (vedi sopra per i finding dev-only riportati, non bloccanti)"
