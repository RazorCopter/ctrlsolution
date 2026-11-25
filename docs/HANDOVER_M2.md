# HANDOVER M2 (M2a + M2b) · CTRL Solution

Per chi prosegue con M3. Riferimenti: `00_DISCOVERY.md` (§5.3 R1–R7, §5.5), `HANDOVER_M2a.md`, `ISSUE_LOG.md`. **M2a/M2b approvate e CLOSED.**

## Decisioni finali (post-approvazione)
- **IL-016** chiusa: Fabio Rossi è una persona distinta (nessuna modifica).
- **IL-028** confermata: R4 vale per *Non conforme*; i *Da revisionare* non fanno scattare R4 ma bloccano la chiusura (R5). Per i NON BLOCCANTI R4 accetta debito **o** data di rientro; R5 (più restrittivo) richiede il debito.
- **IL-030** (implementata): la decisione del Board si registra/modifica solo con `board.decide` (Lead, Admin); l'architetto richiede l'escalation (`board.record`). Modifica di una decisione presa = motivo obbligatorio + audit prima/dopo.
- Restano in ISSUE_LOG, senza bloccare M3: IL-029, IL-031, IL-032, IL-033.

## Cosa aggiunge M2b
- **IL-022/023/024**: evidenze aggiungibili su sessioni eseguite, rimozione solo Lead con motivo + audit; applicabilità dal progetto (NA con motivo, vale dalla sessione pianificata, storico intatto); «Pianifica verifiche» massiva dall'elenco progetti (`POST /projects/plan-batch`).
- **R4** (`domain/governance.py`): debiti tecnici (owner + scadenza), escalation e decisioni Board, scadenzario (scaduti / entro 30 gg / oltre / rientri sugli esiti). L'esecuzione di una sessione è rifiutata se un *Non conforme* non ha traccia (BLOCCANTE → Board, NON BLOCCANTE → debito o rientro). Pagina `/debiti` e tab «Debiti & Board» del progetto. **Interpretazione da confermare: IL-028.**
- **R5** (`domain/closure.py`): tab «Chiusura» con checklist; richiesta (owner/Lead) → approvazione o rifiuto (Lead). Esiti: Certificato · Chiuso con debiti · Chiuso con deroga Board; DOC-01/02 incompleti → debito proposto. CHIUSO = sola lettura, sessioni aperte annullate.
- **R6** (`api/catalog_views.py`): bozza clonata da una versione, modifica controlli, diff per `ControlKey`, pubblicazione con changelog, ritiro. Il pubblicato resta immutabile (modello + API); i progetti restano sulla loro versione.
- **IL-008** (`api/import_views.py`): upload → anteprima (dry-run) → applicazione con hash di conferma → rollback dell'ultimo batch (snapshot nel batch). **IMP-18** per i progetti gestiti in app.
- **Export Excel** (`exporters/xlsx.py`): progetto (8 fogli, matrice con esiti a testo + colore) e portafoglio (progetti, heatmap, debiti, Board, scadenzario); testo utente mai come formula; audit `export.run`.
- Migrazioni: `assessments.0002` (stato chiusura), `imports.0002` (rollback), `projects.0002`, `catalog.0002`. Non toccati KPI, dashboard, PDF (`domain/kpi.py` solo letto).

## Come si verifica
```powershell
cd backend;  ..\.venv\Scripts\python -m pytest     # 167 test, ~3 min; domain+importers+exporters 96% cov
cd frontend; npm run lint; npm test; npm run build
cd frontend; $env:E2E_SCREENSHOTS=1; npm run e2e   # 10 test E2E, ~2 min, DB archgate_e2e
```
E2E: `census-to-session` (M2a), `closure` (chiusura nei 3 casi), `m2b-features` (catalogo, import + pianificazione massiva, rollback, evidenze/applicabilità, export, axe). Fixture import sintetiche: `backend/scripts/make_e2e_fixtures.py`. Schermate in `docs/evidence/m2a|m2b/`.

## Da sapere
- Test esistenti adeguati a R4 (le sessioni con un BLOCCANTE NC ora richiedono l'escalation).
- Il rollback import è bloccato se un progetto toccato è `managed_in_app` (anche un solo salvataggio da UI).
- Commit per blocco su git: A (IL-022/23/24) · B (R4) · C (R5) · D (R6) · E (IL-008) · F (export) · G (E2E, docs).

## Prossimi passi (M3)
Dashboard KPI (§5.4), filtri globali, heatmap, trend as-of, effort; riuso di `domain/kpi.py`, `schedule_rows` e della copertura (R3). Poi M4 report PDF. Aperti: IL-029 (migrazione di versione), IL-031/032/033.
