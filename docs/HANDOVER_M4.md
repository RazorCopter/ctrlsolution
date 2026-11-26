# HANDOVER M4 · Report PDF · CTRL Solution

Per chi prosegue con M5 (hardening, code/worker asincroni, retention, deploy). Riferimenti: `M4_REPORT.md` (specifica implementata), `M4_SNAPSHOT.md` (payload canonico), `ISSUE_LOG.md` (`IL-042`…`IL-050`), `HANDOVER_M3.md`.

## Cosa c'è

- **Snapshot e immutabilità (B1, `204eed2`)**: app `backend/reports/` (`ReportSnapshot`, `ReportFile`, `canonical.py` senza `float`, trigger PostgreSQL `reports_reportsnapshot_immutable` in migrazione `0002`), assemblatori in `domain/report_payload.py`, servizi in `domain/reports.py`.
- **Renderer PDF (B2, `eb3e66d`)**: package `backend/reports/render/` (ReportLab, zero query al DB, nessun import dalle API, asset locali Inter + logo PNG in `reports/render/assets/`), report di portafoglio (con Appendice A opzionale, default inclusa) e scheda progetto A4 landscape, avvertenza `IL-045` per report storici, sezione Team fattuale (`IL-043`).
- **API, permessi e UI (B3, `3ce8979`)**: `ReportViewSet` (`/api/v1/reports`: `POST`, `GET`, `GET /:id`, `GET /:id/download` con verifica SHA-256, `POST /:id/render` per retry/nuovo rendering), capability `reports.generate` (Architect, Lead, Monitoraggio, Admin), audit completo (`report.generated`, `report.rendered`, `report.rendered_again`, `report.failed`, `report.downloaded`, `report.integrity_failed`), bottoni su Panoramica e Dettaglio progetto, pagina `/report` con filtri, dettagli/integrità e retry.
- **E2E e chiusura (B4)**: `frontend/e2e/reports.spec.ts` (portafoglio da Panoramica con filtri, scheda progetto, pagina `/report` con filtri/dettaglio/retry/download verificato e controlli accessibilità axe-core) e documentazione `docs/M4_REPORT.md`.

## Come si verifica

```powershell
cd backend;  ..\.venv\Scripts\python -m ruff check .
cd backend;  ..\.venv\Scripts\python -m pytest -q -p no:cacheprovider   # 349 test (~9 min)
cd frontend; npm run lint; npx tsc -b --noEmit; npx vitest run         # 48 test Vitest
cd frontend; npm run build
cd frontend; npm run e2e                                               # 18 test Playwright (~4 min)
```

## Da sapere per M5

- La generazione dei PDF è sincrona (`POST /reports` e `POST /reports/:id/render`): in M5 valutare l'eventuale spostamento su coda/worker se il portafoglio cresce (`IL-048`, `IL-020`), mantenendo intatta la separazione `ReportSnapshot -> ReportFile`.
- `ReportSnapshot` e `ReportFile` sono append-only: eventuali politiche di retention/archiviazione in M5 dovranno tener conto del trigger PostgreSQL `reports_reportsnapshot_immutable` (`IL-044`).
- Dipendenze runtime vs dev (`IL-050`): `reportlab>=5.1,<6` è runtime; `pypdf` e `pymupdf` sono solo dev.
- Issue aperte preesistenti / note M4: `IL-029`, `IL-031`..`IL-033`, `IL-035`, `IL-037`..`IL-041`, `IL-044`, `IL-046`..`IL-048`, `IL-050`.
