# HANDOVER M2a · CTRL Solution

Per chi prosegue con M2b. Riferimenti: `00_DISCOVERY.md` (§5.3 R2/R3/R7, §5.5 B/C/D), `ISSUE_LOG.md` (IL-004/012/016 chiuse, IL-022…027 nuove).

## Cosa c'è
- **Wizard censimento** `/progetti/nuovo` (5 passi: anagrafica · organizzazione · pianificazione · catalogo e applicabilità · riepilogo). Crea in una transazione progetto ATTIVO, `ProjectControl` per i 15 controlli (NA solo con motivo, R7), link e **prima sessione pianificata** (R3). Codice `SOL-AAAA-NNN`. Un Architect censisce solo a proprio nome, il Lead assegna.
- **Dettaglio progetto** `/progetti/:id` con tab Panoramica · Matrice · Sessioni (`?tab=`); modifica progetto `/progetti/:id/modifica` (anagrafica, organizzazione, date, link, stato Sospeso/Attivo).
- **Sessioni** (`domain/sessions.py`): pianifica → compila → *Conferma sessione*. R2 copia-avanti degli esiti (nota, owner, rientro) dall'ultima eseguita, `changed_vs_previous` ricalcolato al salvataggio (solo l'esito conta). R1 niente esecuzione nel futuro; R3 prossima verifica obbligatoria all'esecuzione, che pianifica da sola la sessione successiva; non si annulla l'ultima verifica di un progetto attivo; R7 NA senza nota rifiutato. Sessione eseguita = storico di sola lettura.
- **Evidenze** come link o file (estensioni ammesse, 25 MB, download da endpoint autenticato).
- **IL-012**: `Project.managed_in_app` (prima scrittura da UI/API). Re-import con sheet cambiato → sheet ignorato + anomalia **IMP-18**. **IL-004**: DOC-01/DOC-02 = PIA 02.05 (seed + migrazione `catalog.0002`, unica deroga a R6).
- API: `projects` (+`/sessions`, `/matrix`), `sessions/:id` (+`/save`, `/execute`, `/cancel`), `assessments/:id/evidences`, `evidences/:id` (+`/download`), `registry/architects`. Lock ottimistico (`expected_version`); `/auth/session` ora espone `id`.
- UI: `Hint` (tooltip non copre trigger né card, `pointer-events:none`), matrice con pannello di dettaglio in flusso, `SearchSelect`, `Stepper`, tema chiaro/scuro. **Non toccati**: KPI (`domain/kpi.py` solo letto), dashboard, PDF.

## Come si verifica
```powershell
cd backend;  ..\.venv\Scripts\python -m pytest      # 110 test, ~2 min; domain+importers 94% cov
cd frontend; npm run lint; npm test; npm run build
cd frontend; $env:E2E_SCREENSHOTS=1; npm run e2e    # Edge, DB archgate_e2e, ~30 s
```
PostgreSQL deve essere attivo (`pg_ctl … -o "-p 5434" start`, vedi `HANDOVER_M1.md`). Il DB di sviluppo ha le migrazioni M2a applicate; l'E2E non lo tocca.

## Da sapere
- I 12 progetti importati senza verifica pianificata sono «Senza prossima verifica» (R3): vanno pianificati a mano (IL-024).
- «IAA live» è un'anteprima client (conteggi interi, test Vitest); il valore ufficiale è del backend (IL-025).
- `IL-016` è arrivata come «[conferma]»: letta come conferma del dato attuale (nessuna modifica).
- Nessun repo git: nulla è stato committato.

## Prossimi passi (M2b)
Debiti tecnici e Board (R4), chiusura e checklist (R5), editor catalogo + pubblicazione, upload/anteprima/rollback import da UI (IL-008), export Excel, modifica applicabilità e policy su sessioni eseguite/evidenze (IL-022/023). Poi M3 KPI.
