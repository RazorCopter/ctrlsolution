# CI — script vendor-neutral (M5 B3)

Nessun provider CI deciso in questa fase (nessuna decisione presa qui per conto dell'utente):
questi script sono gli **entrypoint riusabili** che un qualunque runner CI (GitHub Actions, Azure
DevOps, GitLab CI, Jenkins, o anche una semplice cron sull'host) può chiamare, oltre a poter
essere eseguiti a mano in locale (`ci/run-all.sh`) per riprodurre il gate di un commit.

## Script

| Script | Cosa fa | Prerequisiti |
|---|---|---|
| `run-backend.sh` | `ruff check` + suite completa (`pytest`) | venv Python con `backend/requirements-dev.txt`, PostgreSQL raggiungibile (stesse `POSTGRES_*` di sviluppo) |
| `run-frontend.sh` | `eslint`+`prettier`, `tsc`, `vitest run`, `vite build` | `npm ci` già eseguito in `frontend/` |
| `run-security.sh` | `pip-audit` (runtime+dev), `pip check`, `npm audit` con politica (vedi sotto) | come sopra + `pip-audit` installato nel venv |
| `run-e2e.sh` | Suite Playwright completa | stack locale di sviluppo avviabile (`e2e_reset`, porte dedicate — vedi README principale) |
| `run-deploy-checks.sh` | Nessuna migrazione mancante, 4 container `healthy`, smoke | stack Docker già `docker compose up` (M5 B2) |
| `run-all.sh` | backend + frontend + security (e2e/deploy-checks opzionali con `--with-e2e`/`--with-deploy-checks`) | unione dei precedenti |

## Politica `npm audit` (IL-051/IL-060)

Un finding CRITICAL/HIGH su una dipendenza **runtime** (in `dependencies`, non
`devDependencies`) fa fallire `run-security.sh`, **a meno che non sia nella allowlist
esplicita** dentro lo script stesso, con il motivo scritto accanto (oggi: `zod`, DoS lato client
per memoria, fix disponibile solo con un major upgrade 3.x→4.x, non eseguito per decisione
esplicita — vedi `docs/ISSUE_LOG.md` IL-051). Un finding solo-dev (vite/vitest/playwright/
postcss/tinypool...) non entra nel bundle servito: viene riportato, non blocca.

## Quando eseguire cosa

| Gate | Ogni commit/PR | Push su `main` | Prima del deploy | Dopo il deploy |
|---|---|---|---|---|
| `run-backend.sh` | ✅ | ✅ | ✅ (sul commit da rilasciare) | – |
| `run-frontend.sh` | ✅ | ✅ | ✅ | – |
| `run-security.sh` | ✅ | ✅ (anche settimanale, per derive silenziose) | ✅ | – |
| `run-e2e.sh` | opzionale (più lento) | ✅ | ✅ | – |
| `run-deploy-checks.sh` | – | – | – | ✅ |

## Esempio minimale (qualunque runner)

```sh
ci/run-all.sh                          # backend + frontend + security
ci/run-all.sh --with-e2e               # + E2E
ci/run-deploy-checks.sh --project-name ctrl-solution   # dopo il deploy
```

Un file di workflow concreto (es. `.github/workflows/ci.yml`) **non è incluso qui
deliberatamente**: finché il provider non è deciso, questi script restano la superficie stabile
da richiamare, senza bloccare la scelta futura.
