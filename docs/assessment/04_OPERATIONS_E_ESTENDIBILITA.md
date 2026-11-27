# 04 · Operations, Sicurezza e Guida alle Modifiche

## 1. Infrastruttura di produzione e Deploy (`deploy/`, `docker-compose.yml`)

- **4 container isolati**:
  - `ctrl-nginx` (unico container sulla rete esterna `proxy`, raggiunto da Nginx Proxy Manager su `:8080`, nessuna porta pubblicata sull'host; inoltra `X-Forwarded-Proto`).
  - `ctrl-frontend` (`nginx-unprivileged`, bundle statico Vite, same-origin `/api/v1`).
  - `ctrl-backend` (Python 3.13-slim, `requirements-lock.txt` runtime-only, uid `10001`, Gunicorn `--workers 3 --threads 2 --timeout 120`, `entrypoint.sh` attende PG → `migrate` → `bootstrap_roles` → `collectstatic`).
  - `ctrl-db` (PostgreSQL 16, solo rete privata interna).
- **Dati persistenti** (fuori dal repo, sotto `CTRL_DATA_DIR`): `pgdata/`, `media/`, `backups/plain/`.
- **Sicurezza produzione** (`backend/config/settings/prod.py`):
  - Fail-fast se mancano `DJANGO_ALLOWED_HOSTS` o `CSRF_TRUSTED_ORIGINS`.
  - `COOKIE_SECURE=True`, `SECURE_SSL_REDIRECT=True`, `SECURE_HSTS_PRELOAD=False`, `CORS_ALLOW_CREDENTIALS=False`.
  - **Nessuna location `/media/` su Nginx**: evidenze e PDF sono serviti solo da endpoint Django autenticati con `X-Content-Type-Options: nosniff` e `Cache-Control: private, no-store`.
  - Django Admin `/admin/` non esposto pubblicamente e inaccessibile agli utenti applicativi (`is_staff=False`).

## 2. Backup, Ripristino e CI

- **Due livelli di backup**:
  1. *Applicativo* (UI `Amministrazione → Database & Backup` / `manage.py backup`): dump + `MEDIA_ROOT` + manifest + SHA-256 in chiaro, verificabile da UI; **nessun endpoint esegue restore**.
  2. *Operativo cifrato* (`deploy/scripts/backup.sh` / `restore.sh` sull'host Docker): cifratura GPG/age (chiave mai nel container), retention 14 giornalieri + 3 mensili, doppia conferma `--backup`/`--confirm-restore`.
- **CI vendor-neutral** (`ci/`): `run-backend.sh`, `run-frontend.sh`, `run-security.sh`, `run-e2e.sh`, `run-deploy-checks.sh`, `run-all.sh`.

## 3. Vincoli e "trappole" da non rompere nelle modifiche future

1. **Mai ricalcolare KPI nel renderer PDF**: `reports/render/` deve leggere solo `ReportSnapshot.payload` con **0 query DB**. Se serve un nuovo dato nel PDF, va aggiunto in `domain/report_payload.py` (senza usare `float`: il JSON canonico `reports/canonical.py` rifiuta i `float` con `TypeError`).
2. **Immutabilità `ReportSnapshot`**: non fare mai `UPDATE` o `DELETE` su `ReportSnapshot` (bloccati sia in ORM sia da trigger PostgreSQL). Qualsiasi `hard_delete` di un `Project` con report fallirà per `PROTECT`: usare l'archiviazione (`archive_project`).
3. **Eliminazione `Project` (cascade + PROTECT)**: `ControlAssessment.project_control` è `PROTECT`, quindi prima di `project.delete()` vanno cancellati gli esiti (pattern già implementato in `domain/project_admin.py`).
4. **Locking ottimistico**: ogni nuova action `PATCH`/`DELETE` su un `TrackedModel` deve supportare `expected_version`/`If-Match` (via `OptimisticLockMixin`) e il frontend deve inviare la `version` corrente.
5. **Re-import Excel (`IL-012`)**: ogni modifica da UI a un progetto deve impostare `managed_in_app = True` per evitare che un futuro re-import sovrascriva il lavoro fatto in app.
6. **Capability riservate**: non rendere mai delegabili via override le 5 capability in `RESERVED_CAPABILITIES` (`imports.run`, `users.manage`, `privileges.manage`, `projects.delete`, `backups.manage`).
7. **Dipendenze bloccate**: se si aggiungono pacchetti Python, rigenerare `backend/requirements-lock.txt` (runtime) e `backend/requirements-dev-lock.txt` (dev) e verificare `pip check` + `pip-audit`.
8. **Accessibilità**: gli E2E eseguono `axe-core` (`wcag2a`, `wcag2aa`) sulle schermate principali; rispettare semantica HTML (`<dl>` per `<dt>/<dd>`, label esplicite, contrasto, stati mai affidati al solo colore).

## 4. Backlog post-release e evoluzioni note (`docs/ISSUE_LOG.md`)

Nessun blocker aperto. Principali spunti già tracciati per evoluzioni future:
- **Funzionali (categoria B)**:
  - `IL-025`: endpoint anteprima IAA dedicato in tempo reale durante la compilazione sessione.
  - `IL-029`: migrazione volontaria di un progetto verso una nuova versione di catalogo.
  - `IL-032`: export Excel con filtro periodo.
  - `IL-060`: retention automatica dello `snapshot` dei vecchi `ImportBatch`.
- **Architetturali / Decisioni future (categoria D)**:
  - `IL-051` / `IL-061`: major upgrade `zod` e `react-router-dom` 7.x (al momento non applicati per policy).
  - SSO / Microsoft Entra ID (supererebbe la gestione password manuale `IL-055`).
  - Coda asincrona per report PDF: al momento non necessaria (benchmark reale ~5s su 15 progetti; soglia di rivalutazione >15s).
