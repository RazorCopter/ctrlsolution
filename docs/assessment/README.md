# Assessment Tecnico-Funzionale — CTRL Solution

> Mappa di contesto per orientarsi rapidamente nel codebase e progettare/implementare modifiche evolutive o correttive senza rompere invarianti esistenti.
> Aggiornata allo stato: **M0–M5 CLOSED + v1.1 UI redesign** (commit `8a9d41d`).

## Indice dei documenti

| File | Contenuto | Quando usarlo |
|---|---|---|
| [01_DOMINIO_E_DATI.md](./01_DOMINIO_E_DATI.md) | App Django, modello dati (ER), vincoli DB/trigger, regole R1–R7, KPI A1–A17, RBAC (`roles` × `capabilities`), audit e locking | Prima di toccare modelli, migrazioni, calcoli KPI, permessi o regole di business |
| [02_BACKEND_E_API.md](./02_BACKEND_E_API.md) | Moduli `domain/`, mappa completa endpoint `/api/v1/*`, import/export Excel, pipeline PDF M4, comandi `manage.py` | Quando si aggiungono/modificano endpoint, servizi di dominio, report o import |
| [03_FRONTEND_E_UI.md](./03_FRONTEND_E_UI.md) | Rotte React, mappa `features/` e `components/`, data fetching, permessi UI, design system v1.1, test Vitest/E2E | Quando si modificano schermate, flussi utente, dialoghi, filtri o componenti UI |
| [04_OPERATIONS_E_ESTENDIBILITA.md](./04_OPERATIONS_E_ESTENDIBILITA.md) | Stack Docker/Portainer + NPM, backup/restore, sicurezza, CI, "trappole" da evitare e backlog post-release | Prima di modificare configurazioni, deploy, upload/download, dipendenze o sicurezza |

## Architettura ad alto livello

```mermaid
flowchart LR
    User["Browser Utente"] -->|HTTPS| NPM["Nginx Proxy Manager"]
    NPM -->|rete proxy| Nginx["ctrl-nginx (:8080)"]
    Nginx -->|"/ (SPA)"| FE["ctrl-frontend\nReact 18 + Vite + TS"]
    Nginx -->|"/api/, /health, /admin/, /static/"| BE["ctrl-backend\nDjango 5.2 + DRF + Gunicorn"]
    BE --> DB[("ctrl-db\nPostgreSQL 16/17")]
    BE --> Media["MEDIA_ROOT\n(evidenze, report PDF)"]
```

- **Backend**: Django 5.2 + DRF, `django-simple-history`, `django-filter`, `drf-spectacular` (OpenAPI `/api/v1/schema` e `/api/v1/docs`), `ReportLab` (PDF server-side), `openpyxl` (import/export Excel).
- **Frontend**: React 18 + TypeScript + Vite 5 + Tailwind CSS + Radix UI + TanStack Query + React Router 6 + Recharts + i18next (`it.json`).
- **Database**: PostgreSQL (locale porta `5434`, DB `archgate` / `archgate_e2e`; in produzione container `ctrl-db`).

## Dove mettere mano per tipo di modifica

| Obiettivo | File / aree coinvolte |
|---|---|
| Nuovo campo su Progetto / Sessione / Esito | `backend/projects/models.py` o `assessments/models.py` → migrazione → `domain/` → `api/project_views.py` → `domain/report_payload.py` (se visibile in PDF) → `frontend/src/features/projects/` |
| Modifica a un KPI o filtro dashboard | `backend/domain/kpi.py` (calcolo puro) → `backend/domain/kpi_present.py` (formato JSON) → `api/kpi_views.py` → `frontend/src/features/dashboard/` (i PDF ereditano automaticamente dallo snapshot) |
| Modifica layout o sezione PDF | Solo `backend/reports/render/` (se i dati sono già nello snapshot) oppure `domain/report_payload.py` + incremento `schema_version` se cambia lo schema del payload |
| Nuova capability / modifica permessi | `backend/core/capabilities.py` + `core/permissions.py` → `frontend/src/lib/permissions.ts` → test matrice in `test_m5_security_baseline.py` |
| Nuovo tab o pannello in Amministrazione | `backend/api/admin_views.py` o `system_views.py` → `frontend/src/features/admin/AdminPage.tsx` |
| Modifica regole import Excel | `backend/importers/controlli_parser.py` (puro) + `controlli_apply.py` (persistenza/rollback) |

## Comandi rapidi di verifica (Windows / PowerShell)

```powershell
# PostgreSQL locale (porta 5434)
C:\dev\pg-download\extract17\pgsql\bin\pg_ctl.exe -D C:\dev\pgdata-solution -o "-p 5434" start

# Backend: lint + test (445 test, ~8 min)
cd backend; ..\.venv\Scripts\python -m ruff check .
cd backend; ..\.venv\Scripts\python -m pytest -q -p no:cacheprovider

# Frontend: lint + tipi + unit (56 test) + build + E2E (20 test, ~4 min)
cd frontend; npm run lint; npx tsc -b --noEmit; npx vitest run; npm run build
cd frontend; npm run e2e
```
