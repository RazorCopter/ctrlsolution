# HANDOVER M5 — Hardening, Deploy, Amministrazione

M5 è chiusa. CTRL Solution è pronto per il rilascio: questo documento è il riferimento operativo
(non duplica il dettaglio già in `docs/M5_ASSESSMENT.md` e `docs/ISSUE_LOG.md`).

## 1. Architettura di produzione

Stack a 4 container Docker (vedi `docker-compose.yml`, `deploy/README.md`):

```
Internet --TLS--> Nginx Proxy Manager (esterno, già operativo) --rete "proxy"--> ctrl-nginx
                                                                                      |
                                                                     rete interna "default"
                                                                      /              \
                                                              ctrl-frontend      ctrl-backend --- ctrl-db
                                                               (Vite build,       (Django/Gunicorn,  (Postgres 16,
                                                                servito da         DRF, ReportLab)    volume dati)
                                                                nginx statico)
```

- Solo `ctrl-nginx` è sulla rete esterna `proxy`; nessuna porta pubblicata sull'host.
- `ctrl-db` non è raggiungibile fuori dalla rete privata dello stack.
- Backend: Django 5.2 + DRF, `config.settings.prod`, Gunicorn (`--timeout 120`).
- Dati persistenti sotto `CTRL_DATA_DIR` (host, fuori dal repository): `pgdata/`, `media/`,
  `backups/plain` (scratch cifratura, svuotato a fine backup).
- `static_data` è un volume Docker interno (rigenerato da `collectstatic` a ogni avvio): non fa
  parte del backup applicativo.

## 2. Deploy su Portainer

1. Stack Portainer dedicato (nome `ctrl-solution`, mai riusare/modificare altri stack esistenti
   sull'host — es. SupplyHub).
2. Copiare `deploy/.env.example` → `.env` nella cartella dello stack, compilare
   `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `POSTGRES_PASSWORD`,
   `CTRL_DATA_DIR` (path host dedicato, es. `/srv/ctrl-solution`).
3. `docker compose build && docker compose up -d`; attendere i 4 container `healthy`
   (`docker compose ps`).
4. **Verificato realmente** su Azure Ubuntu VM (IL-053): build, avvio da DB vuoto, isolamento di
   rete, persistenza, disaster restore, rifiuto di backup manomessi, upgrade/redeploy, restart
   automatico. Non ripetuto in M5 B4 per costruzione del blocco (nessuna modifica a quest'area);
   resta il riferimento per qualunque futura verifica reale.

## 3. Nginx Proxy Manager

- Proxy Host NPM → `ctrl-nginx:8080` (rete Docker `proxy`), TLS gestito da NPM.
- `DJANGO_ALLOWED_HOSTS`/`CSRF_TRUSTED_ORIGINS` devono includere l'hostname pubblico reale
  **prima** di collegare NPM, altrimenti Django rifiuta Host/Origin (IL-056).
- Esposizione HTTPS reale raggiunta e verificata su
  `ctrl-solution.italynorth.cloudapp.azure.com` (IL-056).

## 4. Backup e ripristino

Due livelli distinti, da non confondere:

| | Backup **applicativo** | Backup **operativo cifrato** |
|---|---|---|
| Dove | Pagina Amministrazione → Database & Backup (web) | `deploy/scripts/backup.sh` (operatore, host Docker) |
| Contenuto | DB (dump) + MEDIA_ROOT + manifest + SHA-256, **in chiaro** | Lo stesso, **cifrato** (GPG/age) |
| Chiave | Nessuna | Solo dell'operatore, **mai nel container web** |
| Chi lo avvia | Qualunque Admin, da browser | Solo l'operatore, da shell sull'host |
| Verifica integrità | "Verifica integrità" in UI (SHA-256, mai un restore) | Verifica manuale dell'operatore |
| Ripristino | **Mai da qui**: solo "Prepara ripristino" (informazioni + comando) | `deploy/scripts/restore.sh --backup <id> --confirm-restore <id>` |
| Retention | Gestita dalla procedura operativa | 14 giornalieri + 3 mensili (operativa, non dalla UI) |

Il ripristino reale **non è mai raggiungibile da una richiesta HTTP**: richiede l'arresto
controllato dell'applicazione ed è eseguito dall'operatore sull'host Docker.

## 5. Reset ambiente (solo test/dev)

`python manage.py reset_test_environment --confirm <nome-db>`:

- **Mai raggiungibile da HTTP** (nessuna rotta registrata).
- Due cancelli indipendenti: `ALLOW_TEST_RESET=true` **e** settings module ≠
  `config.settings.prod`. Nessuna delle due variabili è presente nel deploy di produzione
  (`docker-compose.yml`/`deploy/.env.example`): il reset è strutturalmente impossibile in un
  deploy reale, non solo per configurazione.
- Backup preventivo verificato obbligatorio; elimina solo dati applicativi (progetti e cascata,
  anagrafiche, import); **non bypassa mai `ReportSnapshot.PROTECT`** — un progetto con un report
  generato resta protetto e viene segnalato, non forzato; bootstrap dei ruoli dopo.
- In produzione la card "Reset ambiente" mostra solo "non disponibile in questo ambiente",
  nessun comando esposto.

## 6. Health e osservabilità

- `GET /health`: DB + MEDIA_ROOT.
- `manage.py status_report` (M5 B3): riepilogo operativo da riga di comando.
- Logging strutturato separato dall'audit applicativo (`AdminAuditEvent`, mai segreti).
- Pagina Amministrazione → Database & Backup: stato DB/MEDIA_ROOT/report/import a colpo d'occhio,
  mai segreti (password DB, `SECRET_KEY`, chiave di cifratura, path assoluti sensibili).

## 7. Accessi e ruoli

- Ruoli: `solution_architect`, `lead_solution`, `monitoraggio`, `admin`. Capability con default
  per ruolo e override da DB; `imports.run`, `users.manage`, `privileges.manage`,
  `backups.manage` riservate ad Admin.
- Amministrazione → Accessi: gestione utenti da UI (M5 B2.2 Blocco A). Nessun SSO/Entra ID in
  M5 (fuori scope, IL-055): cambio password iniziale resta procedura manuale (ORM/shell),
  comunicata fuori banda.
- Amministrazione → Progetti/Anagrafiche: archiviazione/eliminazione progetto (Admin), CRUD
  anagrafiche (`registry.manage`).

## 8. Test e CI

- Backend: 445 test (`pytest`), `ruff` pulito.
- Frontend: 56 test (Vitest), `eslint`+`prettier`, `tsc -b --noEmit`, build Vite.
- E2E: 20 scenari Playwright (DB dedicato `archgate_e2e`, mai quello di sviluppo o la VM Azure).
- CI vendor-neutral in `ci/` (`run-backend.sh`, `run-frontend.sh`, `run-security.sh`,
  `run-e2e.sh`, `run-deploy-checks.sh`, `run-all.sh`): nessun file di provider committato,
  eseguibile da qualunque runner.
- Security: `pip check`/`pip-audit` puliti; `npm audit` con due residui documentati e non
  bloccanti (`zod` IL-051, `react-router`/`react-router-dom` IL-061), entrambi richiedono un
  major upgrade non eseguito per policy.

## 9. Manutenzione

- Aggiornamenti dipendenze: solo fix mirati e compatibili (non major) finché non viene presa una
  decisione esplicita su `zod`/`react-router` 7.x (IL-051/IL-061).
- Backup operativo cifrato: retention 14 giornalieri + 3 mensili, gestita dalla procedura
  (`deploy/scripts/backup.sh`), non dalla UI.
- Retention `ImportBatch`/evidenze: proposta non implementata (IL-060), non urgente.

## 10. Issue residue (nessun blocker)

Nessuna voce di categoria **A** (blocker release) aperta. Residue in `docs/ISSUE_LOG.md`:

- **B (backlog post-release)**: IL-025 (endpoint anteprima IAA dedicato), IL-029 (migrazione
  volontaria catalogo), IL-032 (export Excel senza filtro periodo), IL-060 (retention
  `ImportBatch`).
- **C (dati/processo)**: IL-035/IL-037/IL-039/IL-040/IL-041 (KPI/dashboard su dataset reale
  limitato), IL-038 (storico `as_of`), IL-046 (apostrofi nei dati importati), IL-055 (cambio
  password manuale fino a SSO).
- **D (decisione futura)**: IL-051 (`zod` major), IL-061 (`react-router` major), SSO/Entra ID,
  Portal, coda per i report (confermata non necessaria sotto i 15s reali).

## 11. Deploy finale — istruzioni

Il codice è release-ready ma **non è stato deployato sulla VM Azure in M5 B4** (vincolo
esplicito del blocco). Per il deploy definitivo:

1. `git pull` sull'host (o `git archive` + trasferimento, come già fatto per la verifica di
   M5 B2) nella cartella dello stack Portainer esistente (`~/ctrl-solution/app` o equivalente).
2. `docker compose build` (immagini nuove, invalidazione cache sui layer cambiati).
3. `docker compose up -d` (rolling: Postgres non viene ricreato, solo backend/frontend/nginx).
4. Verificare i 4 container `healthy`, poi uno smoke rapido (`/health`, login, una pagina
   Amministrazione → Database & Backup).
5. **Raccomandato prima del passo 2**: un backup operativo cifrato (`deploy/scripts/backup.sh`),
   anche se i dati attuali sulla VM sono dichiaratamente fittizi — diventa necessario non appena
   verranno importati dati reali.

Decisione di procedere con questo deploy: **da prendere separatamente**, non implicita in questa
chiusura di M5.
