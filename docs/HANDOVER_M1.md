# HANDOVER M1 · CTRL Solution (Controlli Solution)

Per chi prosegue con M2. Riferimenti: `00_DISCOVERY.md` (§1.6, §5.2, §5.3, §5.7) e `ISSUE_LOG.md` (IL-004…IL-020).

## Cosa c'è
- **Backend** `backend/` (Django 5.2 + DRF, come SupplyHub). App: `core` (TrackedModel, ruoli, capability, auth, audit, `KpiSettings`), `registry` (Supplier, ChangeOffice, Person), `catalog` (versioni, `ControlKey`, definizioni; seed **2026.1** pubblicato da `post_migrate`), `projects`, `assessments` (sessioni, esiti, evidenze + debiti/Board/chiusura), `imports` (batch + `ImportAnomaly`), `domain/kpi.py` (IAA), `importers/` (parser puro + apply), `api/`.
- **Ruoli** = gruppi Django `solution_architect`, `lead_solution`, `monitoraggio`, `admin`; capability in `core/capabilities.py` (`imports.run`, `users.manage`, `privileges.manage` riservate ad Admin; override a DB come SupplyHub).
- **Frontend** `frontend/` (React/Vite rebrandato): login + sessione scaduta, shell, Panoramica, Progetti, Catalogo, Anagrafiche (sola lettura), Import (anomalie con decisione), Amministrazione (utenti/matrice in sola lettura). **Non toccati** dashboard KPI e PDF.
- `supplier-ledger` letto soltanto (`git status` pulito).

## Come si avvia (Windows, senza Docker)
```powershell
# PostgreSQL portatile dedicato, porta 5434 (dati in C:\dev\pgdata-solution; utente archgate, DB archgate)
C:\dev\pg-download\extract17\pgsql\bin\pg_ctl.exe -D C:\dev\pgdata-solution -l C:\dev\pgdata-solution\server.log -o "-p 5434" start
cd backend; ..\.venv\Scripts\python manage.py migrate
..\.venv\Scripts\python manage.py seed_demo_users          # solo DEBUG: demo.architect|lead|monitoraggio|admin
..\.venv\Scripts\python manage.py import_controlli_xlsx [--dry-run] [--as-of 2026-11-25] [--anomalies-xlsx out.xlsx]
..\.venv\Scripts\python manage.py runserver                # API :8000 ; frontend: cd frontend; npm run dev (:8081)
..\.venv\Scripts\python -m pytest                          # 57 test, ~3 min
```
`.env` locale (non versionato) punta a 127.0.0.1:5434; modello in `.env.example`. L'Excel sta in `doc/` (ignorato da git).

## Regole che il codice già applica
- **R1** IAA solo su sessioni `ESEGUITA` con data ≤ as_of (`domain/kpi.py`); una sessione futura non si salva come eseguita (modello + vincolo DB). **R6** catalogo pubblicato immutabile. **R7** NA richiede motivo.
- **Import (§5.7)**: idempotente per `legacy_sheet_name` + hash dello sheet; esiti **mai corretti** (IMP-09 → solo anomalia); sessioni con data futura → PIANIFICATA (Q3); vuote/segnaposto scartate; `Di Salvo` → Salvatore Angelo Di Salvo (Q1); ufficio/PM vengono dall'ultima sessione, non dall'header; codice progetto `SOL-AAAA-NNN` (Q5, `demand_id` libero). Le decisioni sulle anomalie si riportano al re-import (fingerprint).
- Spec/deviazioni: `ControlDefinition.catalog_version` (non `version`, occupato dal lock ottimistico); `pm_snapshot`/`change_office_snapshot` sono FK; `ControlAssessment` ha anche `due_date` per "Rientro entro…"; IMP-17 extra.

## Insidie
- `TrackedModel.version` = contatore di lock (PATCH con `expected_version`/`If-Match`; 428/409).
- Il test d'import è lento: usa la fixture `imported` solo dove serve.
- Re-import con sheet cambiato **sovrascrive** i dati importati (IL-012): decidere la politica prima di aprire la modifica da UI.
- `seed_demo_users` rifiuta DEBUG=False. Utenti architetti importati senza password (IL-015).

## Prossimi passi (M2)
Wizard censimento, creazione/esecuzione sessioni (copia-avanti R2, diff), matrice, evidenze, debiti/Board/chiusura (R3–R5), editor catalogo + pubblicazione, upload/anteprima/rollback import da UI (IL-008), export Excel, E2E Playwright versionati. Poi M3 KPI (la base IAA è in `domain/kpi.py`; valori attesi nei test `test_iaa_on_db.py`).
