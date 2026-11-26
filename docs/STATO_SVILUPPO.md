# STATO SVILUPPO - Controlli Solution

> File di ripresa del lavoro. **Aggiornarlo alla fine di ogni task/blocco** (riga di stato, commit, test, prossimo passo).
> Ultimo aggiornamento: 2026-11-26 - M4 CHIUSA e APPROVATA (B1 `204eed2`, B2 `eb3e66d`, B3 `3ce8979`, B4 `eebae17`); avviata M5 Fase 1 (hardening/deploy assessment).

## 1. Come riprendere in 2 minuti

1. Leggi la sezione 3 (dove siamo) e la sezione 6 (prossimo passo).
2. Ambiente (Windows / PowerShell):
   - PostgreSQL portatile (porta 5434): `C:\dev\pg-download\extract17\pgsql\bin\pg_ctl.exe -D C:\dev\pgdata-solution -o "-p 5434" start`
   - venv: `C:\dev\solution-controls\.venv`
   - Backend test: `cd backend; ..\.venv\Scripts\python -m pytest -q -p no:cacheprovider` (~8 min, 311 test)
   - Solo M4: `... -m pytest -q -p no:cacheprovider tests/test_m4_snapshot.py tests/test_m4_snapshot_real.py tests/test_m4_render.py tests/test_m4_render_db.py tests/test_m4_render_real.py`
   - Anteprima PDF (sviluppo): `python scripts/render_preview.py <payload.json> --png --out <cartella>` (richiede pymupdf, solo dev)
   - Lint: `cd backend; ..\.venv\Scripts\python -m ruff check .`
   - Frontend: `npm run lint`, `npx tsc -b --noEmit`, `npx vitest run`, `npm run e2e` (Edge, DB `archgate_e2e`, backend 8100, Vite 8181)
   - Utenti demo: `demo.architect|lead|monitoraggio|admin`, password `ArchGate-Demo-2026!`
   - L'Excel reale `doc/ControlliSolution_2026.xlsx` e' gitignored: i test marcati `xlsx` si saltano se manca.
3. Verifica lo stato: `git status` (deve essere pulito) e `git log --oneline -5`.

## 2. Stack e regole di lavoro

- Backend Django 5.2 + DRF, Postgres; frontend React/Vite/TS; testo utente in italiano.
- Lavoro per milestone e per blocchi: Fase 1 (analisi) -> decisioni -> blocchi; commit atomico per blocco; `git status` pulito; test a ogni blocco; problemi non bloccanti in `docs/ISSUE_LOG.md`; niente over-engineering; niente lavoro della milestone successiva.
- Recap finale di ogni blocco: cosa fatto, test, valori, issue, hash commit, % completamento, proposta blocco successivo.
- Principio M4: i PDF NON ricalcolano KPI. Pipeline: `dominio KPI (compute_dashboard / present) -> ReportSnapshot (immutabile) -> view model -> renderer PDF`.

## 3. Stato per milestone

| Milestone | Stato | Commit chiave | Note |
|---|---|---|---|
| M0 Discovery | CHIUSA | - | `docs/00_DISCOVERY.md` |
| M1 Import + dominio base | CHIUSA | - | `docs/HANDOVER_M1.md` |
| M2a/M2b Censimento, sessioni, governance, chiusura, import UI | CHIUSA | `e2aa748` (IL-030) | `docs/HANDOVER_M2.md`, `HANDOVER_M2a.md` |
| M3 KPI e dashboard | CHIUSA (approvata) | `6f67708` B1, `4652561` B2, `b16fb06` B3, `cf1ca00` B4, `85fb172` chiusura | `docs/M3_KPI.md`, `docs/HANDOVER_M3.md` |
| M4 Report PDF | CHIUSA (APPROVATA) | B1 `204eed2`, B2 `eb3e66d`, B3 `3ce8979`, B4 `eebae17` | `docs/M4_REPORT.md`, `docs/M4_SNAPSHOT.md`, `docs/HANDOVER_M4.md` |
| M5 Hardening / deploy / code | IN CORSO | - | Fase 1 (assessment) avviata; nessun codice applicativo/infra ancora; queue, retention, deploy (IL-020) |

## 4. M4 - Report PDF: tracker dei task

Decisioni approvate (Fase 1) - non riaprire:

1. Renderer **ReportLab**, lato server, da snapshot; separazione netta snapshot -> renderer (il renderer deve essere sostituibile senza toccare dominio/API).
2. Scheda progetto **A4 landscape**.
3. Appendice A portafoglio opzionale, **default inclusa**: `include_project_appendix=true`, congelata nello snapshot.
4. Immutabilita': controllo applicativo + **trigger PostgreSQL** (minimale, testato). `ReportSnapshot` non aggiornabile/cancellabile. Un `ReportFile` READY non si sovrascrive: un rerender crea un nuovo `ReportFile`.
5. Permessi: `reports.generate` a Architect, Lead, Monitoraggio, Admin; nessun vincolo di appartenenza al progetto; generazione e download **auditati**.
6. Sezione Team **inclusa**, solo dati fattuali, dicitura "carico/presidio, non valutazione", nessun ranking qualitativo delle persone.
7. `as_of` storico ammesso (IL-038): avvertenza esplicita nel report per prossima verifica/Board = stato alla generazione.
8. Generazione sincrona (queue -> M5 solo se serve).
9. Font Inter locali e logo nel repository.
10. Niente tagged PDF (testo selezionabile, lingua e metadata, bookmark, stati con testo/simbolo oltre al colore).

Determinismo: requisito primario = snapshot immutabile + `payload_sha256` + `sha256` del PDF in `ReportFile`. Rigenerazione byte-identica desiderabile e da verificare, **non bloccante**.

| Blocco | Contenuto | Stato | Commit |
|---|---|---|---|
| Fase 1 | Analisi, decisioni | FATTO | - |
| **B1** Dominio e snapshot | ampliamenti dominio, assemblatori portafoglio e scheda progetto, `ReportSnapshot`/`ReportFile`, JSON canonico + `payload_sha256`, versioni schema/generatore, trigger immutabilita', test | FATTO, APPROVATO (279 test) | `204eed2` |
| B2 Renderer | ReportLab, font Inter, logo PNG, stili, grafici, indice, bookmark, header/footer; test rendering e riconciliazione testo PDF; controllo visivo | FATTO, APPROVATO (311 test backend) | `eb3e66d` |
| B3 API + UI | `POST /reports`, `GET /reports`, `GET /reports/:id`, `GET /reports/:id/download`, `POST /reports/:id/render` (retry); bottoni su dashboard e progetto; pagina Report; audit | FATTO, APPROVATO (118 test M4 backend, 48 test frontend) | `3ce8979` |
| B4 E2E + chiusura | E2E, `HANDOVER_M4.md`, `docs/M4_REPORT.md`, suite completa | FATTO, in attesa di approvazione (349 test backend, 48 Vitest, 18 E2E) | `git log --grep "M4 B4"` |

Checklist B1 (spuntare man mano):

- [x] Fix test M3 dipendenti dall'orologio (IL-042: debiti importati con `created_at` = oggi)
- [x] `present()` spostata in `domain/kpi_present.py` (API invariata)
- [x] Ampliamenti dominio: bloccanti per ufficio, debiti aperti/scaduti (elenco), Board in attesa (elenco), progetti senza go-live
- [x] App `reports`: `ReportSnapshot`, `ReportFile`, migrazioni
- [x] Trigger PostgreSQL di immutabilita' + controllo applicativo
- [x] JSON canonico + `payload_sha256` + `schema_version`/`generator_version`
- [x] Assemblatore portafoglio
- [x] Assemblatore scheda progetto
- [x] Servizio `create_snapshot` / `verify_snapshot` / registrazione `ReportFile` + audit
- [x] Test sintetici (immutabilita', hash, casi limite)
- [x] Test riconciliazione `payload["dashboard"]` == API M3 e valori reali (marker `xlsx`)
- [x] ruff pulito, suite completa verde, commit atomico, `git status` pulito

Checklist B2:

- [x] Package `backend/reports/render/` (`document`, `styles`, `components`, `charts`, `portfolio`, `project`) e interfaccia `render(snapshot) -> RenderResult(bytes, pages, renderer, version)`; nessuna query, nessun import dalle API
- [x] Asset locali: font Inter Regular/Medium/SemiBold/Bold + licenza OFL in `reports/render/assets/fonts/`; logo PNG ad alta risoluzione (3360x756, generato dall'SVG con il browser) in `reports/render/assets/logo.png`
- [x] Report portafoglio: copertina, indice, sintesi, trend, uffici e ambiti, classifica, heatmap (si spezza in blocchi di controlli), controlli critici, punti d'attenzione, team, Appendice A opzionale (solo da `meta.options`), Appendice B catalogo, Appendice C metodologia/parametri/note
- [x] Scheda progetto: anagrafica e KPI, readiness con motivazioni, matrice controlli x sessioni (blocchi se molte sessioni), bozze senza KPI, punti aperti, debiti, Board, aging, storico sessioni, evidenze (metadati), checklist R5 con riquadri firma
- [x] IL-045: banner nella prima pagina (sintesi / scheda) + nota fissa nel piè di pagina di ogni pagina quando `meta.historical`
- [x] Team solo da `payload["team"]` con dicitura "Carico/presidio, non valutazione" (test: nessun nome da `dashboard.by_architect`)
- [x] "Pag. X di Y" via passata aggiuntiva (nessun canvas differito: segnalibri e indice corretti), metadati (titolo, autore, soggetto, parole chiave con id snapshot e SHA-256, `/Lang it-IT`), font incorporati (nessun riferimento a Helvetica)
- [x] Test: 21 sintetici (`test_m4_render.py`), 4 su snapshot DB con zero query (`test_m4_render_db.py`), 6 sul dataset reale (`test_m4_render_real.py`); copertura del renderer 95-99%
- [x] Controllo visivo di portafoglio reale e schede Profittability / Target Market / Bonifici / Segnaletico + caso estremo sintetico (48 progetti x 34 controlli); correzioni applicate
- [x] IL-042 chiusa nell'importer (data apertura debito = `as_of` dell'import); fix del logo nel login (IL-049)
- [x] (B3) API, UI, download, audit del download
- [x] (B4) E2E, documentazione finale, suite completa

Checklist B3:

- [x] Dominio `domain/reports.py`: `render_snapshot`, `read_verified`, `verify_report_file`, `safe_error`, `ensure_snapshot_intact`, audit (`report.generated`, `report.rendered`, `report.rendered_again`, `report.failed`, `report.integrity_failed`)
- [x] API `ReportViewSet` (`backend/api/report_views.py`, `/api/v1/reports`): `POST` (portafoglio con stessi filtri del cruscotto / scheda progetto, sincrono), `GET` (elenco paginato a cursore + filtri + annotazione `latest_status` senza N+1), `GET /:id` (dettaglio + integrita'), `GET /:id/download` (sicuro con verifica SHA-256, `nosniff`, `no-store`, filename sanitizzato, audit `report.downloaded`), `POST /:id/render` (retry/nuovo rendering dallo snapshot immutabile)
- [x] Permessi: `CanGenerateReports` (`reports.generate`) su backend e `canGenerateReports` su frontend
- [x] Frontend `features/reports/`: `PortfolioReportButton` su Panoramica, `ProjectReportButton` su dettaglio progetto, `GenerateReportDialog` (riepilogo filtri, avvertenza storico IL-045, stato esito e retry), `ReportsPage` (`/report`, menu e Command Palette, filtri, download, dettaglio `ReportDetailsDialog`, retry rendering)
- [x] Test B3: 38 test API (`backend/tests/test_m4_api.py`), 31 test frontend (`lib.test.ts`, `ReportsPage.test.tsx`, `ReportButtons.test.tsx`), `ruff`, `eslint`/`prettier`, `tsc`, `vite build` verdi

Asset e dipendenze: `reportlab>=5.1,<6` (runtime); `pypdf`, `pymupdf` (solo dev: test e anteprima). Dettagli e rifiniture rimaste: IL-046..IL-050.

Decisioni B2: font Inter statici da rsms/inter v4.0 (OFL); logo = PNG (il testo dell'SVG usa Nunito, non incorporabile semplicemente); bozze indicate da intestazione grigia + bordo tratteggiato + esiti tra parentesi; ranking dei progetti senza la colonna architetto (le persone compaiono solo nel Team, nella scheda progetto e nell'Appendice A come attributo del progetto); rigenerazione dallo stesso snapshot risultata byte-identica (non e' un gate).

## 5. Decisioni di dominio consolidate (non riaprire)

- IL-016 chiusa: Fabio Rossi e' una persona distinta.
- IL-028/IL-036: R4 solo su Non conforme (NC). "Aperto" per readiness NON BLOCCANTI = NC + DR, con split NC/DR sempre mostrato. R5 piu' severa (DR blocca la chiusura).
- IL-030: decisioni Board solo con `board.decide` (Lead, Admin); l'architetto chiede l'escalation (`board.record`); modifica con motivo >= 5 caratteri e audit `board.decision_changed`.
- M3 A1-A17 (`docs/M3_KPI.md`, IL-034): bloccanti aperti = NC+DR; go-live mancante = ARANCIONE mai rosso; aging solo da NC; critici = (NC+DR)/applicabili; `to` = `as_of` per gli indicatori di stato, `from` solo per trend/effort/flussi; preset 30/90/365/ytd/custom.

Valori di riferimento (Excel reale, as_of 2026-11-25): IAA banca 65,91% (pooled 56,21%, ponderato 67,35%); uffici Data&BI 76,13 / Gestione Canali 72,62 / Canali Diretti IT 66,67 / Rete di Vendita IT 53,33; bloccanti 33 = 2 NC + 31 DR su 9 progetti; DOC-01 11/12, DOC-02 10/12; aging 14 episodi (12 aperti), media 86,2, mediana 68,0; copertura 14/15 = 93,3% (12 senza prossima verifica); 15/15 senza go-live (15 ARANCIONE, 0 ROSSO); completezza 74,67%; trend 66,67 -> 64,00 -> 64,09 -> 65,91; 27 sessioni eseguite; 0 evidenze nel dataset reale.

## 6. Prossimo passo

**M4 CHIUSA e APPROVATA** (B4 approvato dall'utente il 2026-11-26; commit finali B1 `204eed2`,
B2 `eb3e66d`, B3 `3ce8979`, B4 `eebae17`). **M5 Fase 1 APPROVATA** (decisioni definitive in
`docs/M5_ASSESSMENT.md` §16). **M5 B1 (production/security baseline) completato**, in attesa di
approvazione: vedi §9 sotto per il dettaglio. Prossimo: **M5 B2** (deploy systemd/nginx +
backup/restore cifrato, dopo l'approvazione di B1).

## 7. Issue aperte (dettaglio in `docs/ISSUE_LOG.md`)

Aperte: IL-029, IL-031, IL-032, IL-033 (Playwright non clicca i link di download: rilevante per l'E2E dei report), IL-035, IL-037..IL-041, IL-051 (npm audit: `react-router-dom`/`zod` HIGH runtime, decisione richiesta). M4: IL-042 e IL-049 chiuse; IL-043/IL-045 rispettate dal renderer; IL-044 (limiti del trigger), IL-046 (apostrofo raddoppiato in alcune note importate), IL-047 (rifiniture estetiche), IL-048 (prestazioni) sono note. IL-038: prossima verifica e Board non ricostruibili storicamente (stato alla generazione). M5 B1: IL-018 e IL-050 chiusi, IL-052 chiusa.

## 8. Storico aggiornamenti

| Data | Evento |
|---|---|
| 2026-11-26 | Creato il file; M4 Fase 1 approvata; avviato M4 B1 |
| 2026-11-26 | M4 B1 completato e approvato: app `reports`, assemblatori, trigger, 48 test nuovi (279 totali), `docs/M4_SNAPSHOT.md` (`204eed2`) |
| 2026-11-26 | B2 APPROVATO; avviato M4 B3 |
| 2026-11-26 | M4 B2 completato: renderer ReportLab (portafoglio 28 pagine, schede 5-6 pagine sul dataset reale), 31 test nuovi (311 totali), IL-042 chiusa nell'importer, fix logo login |
| 2026-11-26 | M4 B3 completato: API `/api/v1/reports` (generazione sincrona, elenco, dettaglio, download verificato, retry render, audit) e UI (bottoni su Panoramica/Progetto, pagina `/report`, dialoghi); 38 test API + 31 test frontend nuovi |
| 2026-11-26 | B3 APPROVATO (`3ce8979`); M4 B4 completato: 3 test E2E report (`reports.spec.ts`), `docs/M4_REPORT.md`, `docs/HANDOVER_M4.md`, suite completa verde (349 backend, 48 Vitest, 18 E2E) |
| 2026-11-26 | B4 APPROVATO (`eebae17`); **M4 CHIUSA**. Avviata M5 Fase 1 (hardening/deploy assessment, nessun codice ancora) |
| 2026-11-26 | M5 Fase 1 APPROVATA (decisioni definitive su HSTS/RPO-RTO/backup/retention/admin/CI/queue); M5 B1 completato: config prod verificata da test, upload evidenze rafforzato, dependency lock, pip-audit/npm audit, 54 test nuovi, suite completa verde, in attesa di approvazione |

## 9. M5 - Hardening/Deploy: tracker dei blocchi

Fase 1 (assessment) approvata: decisioni definitive in `docs/M5_ASSESSMENT.md` §16 (no HSTS
preload, RPO 24h/RTO 4h target pre-prod, backup cifrato obbligatorio, retention baseline, Django
admin mantenuto ma non esposto pubblicamente, CI vendor-neutral, antimalware fuori scope, no
queue/worker con soglia di rivalutazione >15s). Piano a blocchi in `M5_ASSESSMENT.md` §13.

| Blocco | Contenuto | Stato |
|---|---|---|
| Fase 1 | Assessment hardening/deploy | FATTO, APPROVATO | 
| **B1** Production/security baseline | config prod verificata da test, utenti demo, login throttle, upload/download evidenze, error disclosure, matrice permessi, Django admin, dependency lock, pip-audit/npm audit | FATTO, in attesa di approvazione |
| B2 Deploy + backup/restore | systemd + nginx, script di deploy, backup cifrato DB+MEDIA_ROOT, restore verificato | DA FARE |
| B3 CI/observability/performance/retention | pipeline CI, benchmark, retention scritta, comando di riepilogo operativo | DA FARE |
| B4 Full verification + release | gate finale M5, `docs/HANDOVER_M5.md` | DA FARE |

Checklist B1:

- [x] `backend/config/settings/prod.py`: `ALLOWED_HOSTS`/`CSRF_TRUSTED_ORIGINS` obbligatori (fail-fast), `SECURE_HSTS_PRELOAD=False` fisso, `CORS_ALLOW_CREDENTIALS=False`, `MAX_UPLOAD_BYTES` allineato a 10MB, `ALLOWED_UPLOAD_EXTENSIONS` corretto a `[".xlsx"]` (IL-052)
- [x] `seed_demo_users`: rimosso `--force` (nessun bypass possibile di `DEBUG=False`)
- [x] Login throttle: 4 test deterministici (rate isolata via monkeypatch della classe DRF, nessuna attesa reale)
- [x] Upload evidenze: rifiuto file vuoto e nome >200 caratteri aggiunti; whitelist estensioni e limite dimensione già presenti, ora testati (9 test)
- [x] Download evidenze: `X-Content-Type-Options: nosniff` aggiunto (come i report M4); verificata autenticazione obbligatoria e assenza di `static()`/`serve()` pubblico su `MEDIA_ROOT`
- [x] Error disclosure: verificato nessun leak (stack trace, path, SQL) su 400/403/404, tutti via `problem_detail_handler`
- [x] Matrice di regressione permessi: 13 capability sensibili x 3 ruoli (parametrizzata) + test che le capability riservate non sono assegnabili via override
- [x] Django admin: verificato che nessun ruolo applicativo implica `is_staff`/`is_superuser`
- [x] Dependency lock: `backend/requirements-lock.txt` (runtime, 26 pkg) e `backend/requirements-dev-lock.txt` (runtime+dev, 50 pkg), generati da venv isolato pulito; `pip check` ok; `package-lock.json` frontend già riproducibile (`npm ci`)
- [x] `pip-audit` su runtime e dev: nessuna vulnerabilità nota; `npm audit`: 22 avvisi classificati in IL-051 (critical/high solo dev tranne `react-router-dom`/`zod`, decisione richiesta, nessun aggiornamento eseguito)
- [x] 54 nuovi test (`test_m5_production_settings.py` 10, `test_m5_security_baseline.py` 44), tutti in `backend/tests/`; `ruff check .` pulito; suite completa verde; frontend non toccato (nessun nuovo test UI necessario)

Asset nuovi: `backend/config/settings/prod.py` (modificato), `backend/core/management/commands/seed_demo_users.py` (modificato), `backend/api/project_views.py` (hardening evidenze, modificato), `backend/requirements-lock.txt`, `backend/requirements-dev-lock.txt`, `backend/tests/test_m5_production_settings.py`, `backend/tests/test_m5_security_baseline.py`.
