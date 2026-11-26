# M4 · Report PDF — Specifica implementata

Fonte: `00_DISCOVERY.md` §5.6 e decisioni Fase 1 di M4 (vedi `STATO_SVILUPPO.md` §4 e `M4_SNAPSHOT.md`).
Principio guida: **i PDF non ricalcolano i KPI**.

```
domain.kpi (compute_dashboard)
  -> domain.kpi_present.present
  -> domain.report_payload (assemblatori)
  -> ReportSnapshot (immutabile, payload JSON canonico + SHA-256)
  -> reports.render.render(snapshot) [ReportLab, zero query]
  -> ReportFile (READY|FAILED, SHA-256, mai sovrascritto)
```

## 1. Snapshot e immutabilità (Blocco 1)

- **Modelli** (`backend/reports/models.py`):
  - `ReportSnapshot` (append-only): `kind` (`PORTFOLIO` | `PROJECT`), `project` (`PROTECT`), `project_code`, `as_of`, `date_from`, `filters`, `options` (`include_project_appendix`, default `true`), `generated_at`, `generated_by_*` (senza FK), `schema_version` (`"1"`), `generator_version` (`"reports-1.0"`), `catalog_versions`, `kpi_params`, `payload`, `payload_sha256`.
  - `ReportFile` (append-only): `snapshot` (`PROTECT`), `status` (`READY` | `FAILED`), `file`, `sha256`, `bytes`, `pages`, `renderer`, `renderer_version`, `error`, `created_at`, `created_by_username`. Un nuovo rendering crea una nuova riga e un nuovo file, senza mai sovrascrivere un file `READY` esistente.
- **Immutabilità**:
  - Applicativa (`ImmutableRecordError` su `save()` di riga esistente, `delete()`, `QuerySet.update/delete/bulk_update`).
  - Database: trigger PostgreSQL `reports_reportsnapshot_immutable` (`BEFORE UPDATE OR DELETE ... FOR EACH ROW`, migrazione `reports.0002`, SQLSTATE `23000`). Limiti noti documentati in `IL-044`.
  - Integrità: JSON canonico deterministico (`reports/canonical.py`, nessun `float`) con `payload_sha256` verificato prima di ogni rendering.

## 2. Renderer PDF (Blocco 2)

- **Package** `backend/reports/render/` (`document.py`, `styles.py`, `components.py`, `charts.py`, `portfolio.py`, `project.py`), interfaccia `render(snapshot) -> RenderResult(bytes, pages, renderer, version)`. Nessun import da `api` o query al database.
- **Asset locali**: font statici Inter (Regular, Medium, SemiBold, Bold + licenza OFL) in `reports/render/assets/fonts/` e logo PNG ad alta risoluzione in `reports/render/assets/logo.png`; nessun riferimento a Helvetica, `/Lang it-IT`, metadati PDF con id snapshot e SHA-256, bookmark, "Pag. X di Y" via doppia passata.
- **Report di portafoglio** (A4 portrait): copertina, indice, sintesi, trend, uffici e ambiti, classifica, heatmap (spezzata per blocchi di controlli), controlli critici, punti d'attenzione, team (solo dati fattuali da `payload["team"]` con dicitura "Carico/presidio, non valutazione", `IL-043`), Appendice A opzionale (schede sintetiche per progetto se `include_project_appendix=true`), Appendice B catalogo, Appendice C metodologia/parametri/note.
- **Scheda progetto** (A4 landscape): anagrafica e KPI, readiness con motivazioni, matrice controlli x sessioni (bozze evidenziate senza KPI, R1), punti aperti, debiti, Board, aging, storico sessioni, evidenze (metadati), checklist R5 con riquadri firma.
- **Report storico (`IL-045`)**: quando `as_of < data di generazione` (`meta.historical = true`), banner dedicato nella prima pagina e nota fissa nel piè di pagina di ogni pagina per segnalare che prossima verifica, Board e checklist di chiusura riflettono lo stato alla generazione (`IL-038`).

## 3. API, permessi, download e UI (Blocco 3)

- **Capability**: `reports.generate` (`CanGenerateReports` / `canGenerateReports`), assegnata a `solution_architect`, `lead_solution`, `monitoraggio`, `admin` senza vincolo di appartenenza al progetto.
- **Endpoint** (`/api/v1/reports`, `backend/api/report_views.py`):
  - `POST /reports`: validazione filtri/periodo condivisa con `kpi_views`, creazione snapshot, rendering sincrono e registrazione `ReportFile`; se il rendering fallisce lo snapshot resta salvo (`status=FAILED`) e l'errore è sanitizzato (`safe_error`).
  - `GET /reports`: elenco paginato a cursore (più recente per primo), filtri (`kind`, `status`, `generated_by`, `project`, `as_of_from`, `as_of_to`, `generated_from`, `generated_to`), annotazione `latest_status` e `frozen_project_name` senza N+1.
  - `GET /reports/:id`: dettaglio completo con verifica integrità (`payload_intact`, `ready_file_intact`) e storico `files`.
  - `GET /reports/:id/download`: consegna l'ultimo `ReportFile` `READY` (o `?file=<id>`) solo dopo verifica SHA-256 e dimensione; header `Content-Type: application/pdf`, `Content-Disposition: attachment; filename="..."` sanitizzato, `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`.
  - `POST /reports/:id/render`: nuovo rendering / retry dallo snapshot esistente senza ricalcolo.
- **Audit**: `report.generated`, `report.rendered`, `report.rendered_again`, `report.failed`, `report.downloaded`, `report.integrity_failed`.
- **UI** (`frontend/src/features/reports/`):
  - Bottone `Genera report PDF` su Panoramica (usa esattamente periodo e filtri correnti, Appendice A inclusa per default).
  - Bottone `Genera scheda PDF` su dettaglio progetto.
  - Pagina `/report` (menu e Command Palette) con filtri, stato (testo + simbolo + colore), download, `Dettagli` (`ReportDetailsDialog` con hash e storico rendering) e `Renderizza di nuovo` / `Riprova rendering`.
