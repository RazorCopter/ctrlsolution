# ISSUE LOG

Piccolezze non bloccanti da riprendere dopo. Formato: `ID · milestone · descrizione · stato`.

| ID | M | Descrizione | Stato |
|---|---|---|---|
| IL-001 | M0 | Il prompt indica "14 sheet" ma i progetti sono 15 (numerazione "8." duplicata). Assunto 15. | aperto |
| IL-002 | M1 | Anagrafica `Dati!C`: valutare merge dei quasi-duplicati (SACDI, Core Banking, Fabbriche) con IT. | aperto |
| IL-003 | M1 | Catalogo: sovrapposizione AA-01 / PRE-05 e regola "test non richiesto = NA" su RES-01/02, da girare a IT EA. | aperto |
| IL-004 | M1 | `procedure_ref`: DOC-01/DOC-02 = PIA 02.05, gli altri PIA 02.08. Seed aggiornato + migrazione dati `catalog.0002` (deroga voluta e unica a R6: metadato di una versione pubblicata). | **chiuso** (M2a, decisione approvata) |
| IL-005 | M1 | `doc/ControlliSolution_2026.xlsx` non era nel repo (era in Downloads): copiato in `doc/` e messo in `.gitignore` (dati reali). I test `xlsx` si saltano se manca. | aperto |
| IL-006 | M1 | Fornitori da `Dati!C`: 175 voci "Fornitore …"; 13 senza trattino ("Fornitore Cedacri - …") normalizzate, 2 duplicati uniti (IMP-15). I nomi fornitore derivati ("Deloitte (Architettura)" vs "Deloitte CDG") vanno curati. | aperto |
| IL-007 | M1 | Non importabili dall'Excel e quindi vuoti: `type`, `demand_id`, `start/golive/end`, evidenze. Il go-live "suggerito" (IMP-12) resta solo un'anomalia, non viene applicato. | aperto |
| IL-008 | M1 | Import solo da CLI (`import_controlli_xlsx`, `--dry-run`, `--anomalies-xlsx`). Upload/anteprima/hash di conferma da UI e rollback di batch NON fatti (previsti dal pattern §5.7). | aperto, M2b |
| IL-009 | M1 | `TechnicalDebt`/`BoardDecision`/`ProjectClosure` vivono nell'app `assessments` (evita dipendenza circolare di migrazioni con `ControlAssessment`). `ReportSnapshot` non creato (M4). | nota |
| IL-010 | M1 | Aggiunta la regola IMP-17 (testo/scopo/priorità di uno sheet ≠ catalogo 2026.1) oltre IMP-01…16. Oggi non scatta mai. | nota |
| IL-011 | M1 | Anomalie IMP-01/02/07/10/11/12 aggregate per sheet (più celle in un solo record, es. `E3, G3, I3`): la decisione vale per tutte le celle elencate. | nota |
| IL-012 | M1 | Un re-import con sheet modificato sovrascriveva i dati modificati da UI. Decisione: l'Excel è solo bootstrap. `Project.managed_in_app` (impostato alla prima scrittura da UI/API) fa ignorare lo sheet cambiato con l'anomalia IMP-18 «sheet ignorato, progetto gestito in app». Test: `tests/test_il012_import_managed.py`. | **chiuso** (M2a) |
| IL-013 | M1 | Euristica IMP-09 (regex "non si applica / non è stato richiesto / non in scope…"): 19 anomalie, falsi positivi/negativi da validare con gli architetti. | aperto |
| IL-014 | M1 | IMP-04 non segnala la non-cronologia di TARGET MARKET (27/10 → 18/10) perché S2 è un segnaposto scartato (IMP-01): coperta da IMP-01. | nota |
| IL-015 | M1 | Utenti architetti creati dall'import senza password né email; Lead e Monitoraggio reali non ancora censiti (Q1: servono nomi/email). Utenti demo solo con `seed_demo_users` (DEBUG). | aperto |
| IL-016 | M1 | PM "Fabio rossi" (Mig. Syb ASE) normalizzato in "Fabio Rossi": persona distinta dall'architetto Fabio Borsotti. Conferma ricevuta in M2a come «[conferma]»: nessuna modifica al dato. | **chiuso** (M2a) |
| IL-017 | M1 | Frontend: favicon/icone/manifest ancora grafica SupplyHub (nome rebrandato); logo ArchGate provvisorio (icona). `banca-mediolanum.svg` riusato. | **chiuso** (rebrand CTRL Solution: asset in `frontend/public/brand/`, PNG favicon 16/32/180/192/512 rigenerati, logo theme-aware) |
| IL-021 | M1 | Rebrand "ArchGate → CTRL Solution": i nomi tecnici restano invariati per non rompere ambienti/sessioni — DB/utente PostgreSQL `archgate`, variabili `POSTGRES_*`, cookie `ag_session`/`ag_csrftoken`, chiavi localStorage `ag.*`, slug utente `*.architetto`, `package.json`/`package-lock.json` `archgate-frontend`, URL errore `archgate.local`, `DEMO_PASSWORD="ArchGate-Demo-2026!"`. Allineare in M5 se si vuole coerenza totale. | aperto, nota |
| IL-018 | M1 | Throttle del login (10/min) attivo ma non coperto da test (disattivato in `settings.test`). UI verificata con smoke Playwright ad hoc (Edge), non versionato: E2E in M2. | aperto |
| IL-019 | M1 | Suite backend lenta (~3 min): ogni test d'import scrive 450 esiti con history. Valutare fixture pre-popolata. Python 3.13 locale (SupplyHub: 3.12). | aperto |
| IL-020 | M1 | Deploy non scaffoldato (Dockerfile/compose/Makefile/pre-commit/backup): M5. DB di sviluppo: cluster PostgreSQL portatile dedicato `C:\dev\pgdata-solution`, porta 5434 (non tocca quello di supplier-ledger). | aperto, M5 |
| IL-022 | M2a | Sessione ESEGUITA = storico non modificabile (R1): non esiste un flusso di correzione/riapertura (nemmeno per il Lead). Le evidenze invece si possono ancora aggiungere/togliere via API su sessioni eseguite (la UI le consente solo su sessioni pianificate): decidere la policy. | aperto, M2b |
| IL-023 | M2a | L'applicabilità dei controlli (`ProjectControl`) si decide solo nel wizard: nessuna modifica successiva da UI (la modifica progetto copre anagrafica, organizzazione, date, link, stato). | aperto, M2b |
| IL-024 | M2a | I 12 progetti importati senza sessione pianificata risultano «Senza prossima verifica» (R3): è l'alert voluto, ma vanno pianificati a mano (tab Sessioni → Pianifica) prima di M3 (copertura). | aperto |
| IL-025 | M2a | «IAA live» nella barra di sessione è un'anteprima calcolata nel client (solo conteggi interi, stessa formula di `domain/kpi.py`, test Vitest); il valore ufficiale è quello del backend a bozza salvata. Valutare un endpoint di anteprima per non duplicare la formula (cfr. D-15 di SupplyHub). | aperto |
| IL-026 | M2a | Dev: `CSRF_TRUSTED_ORIGINS` di `settings.dev` include Vite 8081/8181 (le scritture da UI passano dal proxy). In prod va impostato dall'ambiente. File caricati in `MEDIA_ROOT` (serviti solo da endpoint autenticato): includerli nel backup (M5), nessuna scansione antimalware. | nota, M5 |
| IL-027 | M2a | E2E: su Windows usa Edge (`channel: msedge`) perché il Chromium di Playwright non è installato; richiede PostgreSQL già attivo. Nessuna CI nel repo. | nota |
