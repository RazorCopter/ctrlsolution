# 00 — DISCOVERY · Portale "Controlli Solution"

> Milestone **M0** · Team Solution Architecture (IT Architecture) — Banca Mediolanum
> Data analisi: 25/11/2026 · Stato: **in attesa di approvazione** (nessun codice applicativo scritto)
> Fonti analizzate: `doc/ControlliSolution_2026.xlsx`, `doc/ControlliSolutionV2.pdf`, `doc/PROMPT_Opus_Portale_Controlli_Solution.md`, repo `C:\dev\supplier-ledger` (sola lettura, nessuna modifica).
> Legenda affidabilità: **[V]** = verificato con evidenza (script/lettura file) · **[D]** = dichiarato/ipotesi da confermare.

---

## Indice

1. [Analisi di `supplier-ledger` (SupplyHub)](#1-analisi-di-supplier-ledger-supplyhub)
2. [Analisi dell'Excel](#2-analisi-dellexcel-controllisolution_2026xlsx)
3. [Analisi del PDF Power BI](#3-analisi-del-pdf-controllisolutionv2pdf)
4. [Verifica formula IAA](#4-verifica-della-formula-iaa)
5. [Proposta](#5-proposta)
6. [Domande aperte](#6-domande-aperte)
7. [Evidenze](#7-evidenze)

---

## 1. Analisi di `supplier-ledger` (SupplyHub)

### 1.1 Stack [V]

| Livello | Tecnologia | Versioni |
|---|---|---|
| Frontend | React + TypeScript (strict) + Vite | React 18.3.1, TS 5.6.3, Vite 5.4.10 |
| Routing / stato server | react-router-dom, @tanstack/react-query | 6.27.0, 5.59.16 |
| Tabelle / form | @tanstack/react-table, react-hook-form | 8.20.5, 7.53.2 |
| UI | Tailwind 3.4 + token CSS HSL "stile shadcn" (non shadcn/ui), primitive Radix (dialog, dropdown, tabs, tooltip), cmdk, lucide-react | — |
| Grafici | Recharts 2.13 (app) · **SVG inline scritti a mano** (report) | — |
| i18n | i18next (solo `it.json`) | — |
| Backend | Python 3.12 · Django 5.2 · DRF 3.18 · django-filter · drf-spectacular · django-simple-history | — |
| DB | PostgreSQL 16 (locale it_IT, `lc-collate=C`) | — |
| Excel | openpyxl (import/export) | 3.1.5 |
| Test | pytest + pytest-django + factory-boy + freezegun (cov ≥ 85% su domain/importers) · Vitest + Testing Library · Playwright + axe | — |
| Qualità | ruff, black, mypy (django-stubs), eslint, prettier, pre-commit | — |

### 1.2 Autenticazione e ruoli [V]
- **Utenti locali Django + cookie di sessione HttpOnly** (`sl_session`, 8h), CSRF via cookie `sl_csrftoken` + header `X-CSRFToken`. Nessun JWT.
- Astrazione provider in `backend/core/auth/providers.py`: `LocalSessionProvider` attivo, `EntraIdOidcProvider` **stub** (`AUTH_PROVIDER=local|entra_id`) → predisposizione SSO aziendale già pronta da completare.
- Endpoint: `POST /api/v1/auth/login` (throttle 10/min), `POST /auth/logout`, `GET /auth/session` → `{username, full_name, roles[], capabilities[], is_admin, can_write}`.
- **Ruoli = Django Groups** (`core/roles.py`) + **capability** granulari (`core/capabilities.py`, `ROLE_DEFAULTS`, override a DB `RoleCapabilityOverride`, capability riservate solo-Admin). Enforcement backend con `HasCapability`; frontend con `lib/permissions.ts` e guard nelle route di `App.tsx`.
- Sessione scaduta: modale di re-login non chiudibile che **preserva lo stato della pagina** (`SessionExpiredDialog.tsx`).
- Admin: gestione utenti, matrice ruoli×capability, protezione ultimo admin, backup/restore DB.

### 1.3 Theming / design system [V]
- **Dark-first** (`readStoredTheme()` → `dark` di default), toggle Sole/Luna in topbar, `<html data-theme>`; token HSL in `frontend/src/styles/index.css` mappati in `tailwind.config.ts`.
- Linguaggio visivo: base neutra zinc/navy, **un solo accento indigo** (`243 75% 59%` ≈ `#4f46e5`), semantici `ok` / `warn` / `danger` con varianti `-subtle`. Font **Inter** + **JetBrains Mono**, `tabular-nums`.
- Shell: sidebar collassabile (gruppi nav), topbar h-16 con titolo, **command palette Ctrl+K**, toggle tema, menu account; solo `<main>` scrolla.
- Componenti riusabili: `DataTable` (sort, header sticky, resize colonne), `KpiCard` (tone + tooltip), `InfoTooltip`/`MetricLabel`, `AccessibleBarChart`, `StatusBadge`, `ConfirmActionDialog`, `UiState` (loading/empty/error), `PageHeader`/`FilterBar`, `DonutChart`.
- Login e report usano palette chiara brand hard-coded (navy `#0b1f4d`/`#142a60`, accent `#278dc5`, cyan `#087f91`).

### 1.4 Pipeline PDF [V] — punto critico
- **Non esiste un motore PDF server-side.** Il "report gestionale" è una **pagina React dedicata** (`features/report/ManagementReportPage.tsx` + `report.css`) alimentata da un endpoint JSON (`api/management_report.py`); il PDF si ottiene con **`window.print()` → "Salva come PDF"** del browser.
- Print CSS A4 (`@page`, `break-*`, `thead` ripetuto, `print-color-adjust: exact`), **grafici SVG inline** (gauge, trend) per nitidezza.
- **Mancano**: numerazione pagine, indice, header/footer correnti, orientamento orizzontale. Sono requisiti espliciti del nuovo report (§5 del prompt) → vedi proposta §5.6.

### 1.5 Altro [V]
- **Audit**: `django-simple-history` su tutti i modelli + `AdminAuditEvent` applicativo + `TrackedModel` (UUID, created/updated_by via ContextVar, `version` per optimistic locking con ETag/If-Match → 409/428).
- **Import Excel**: pattern *preview → mapping → apply* con batch, hash di conferma SHA-256 e rollback (`importers/operational_*`, `batch.py`, `rollback.py`).
- **Errori**: problem+json RFC 7807 in italiano.
- **Deploy**: `deploy/Dockerfile.{backend,frontend,nginx}`, `docker-compose.yml` (db, backend gunicorn, frontend nginx-unprivileged, nginx reverse proxy su rete esterna `proxy`), override dev (Vite 5173, API 8000, DB 5433), `Makefile`, `.env.example`, backup `pg_dump` schedulato. Nessuna CI nel repo. Guida Synology nel README.
- **Docs**: convenzione `docs/*.md` in italiano UPPER_SNAKE (`PLAN`, `DECISIONI_APERTE` con ID `D-xx`, `CHANGELOG` Keep-a-Changelog, `MATRICE_PERMESSI_RUOLI`).

### 1.6 Riuso

| Riuso 1:1 (copia + rename) | Adatto | Non serve |
|---|---|---|
| `backend/config/*` (settings split, env reader) | `core/roles.py` + `capabilities.py` → 4 nuovi ruoli/capability (§5.2) | Domini `canone`, `wallet`, `timesheets`, `ppm`, `anomalies`, `directory` |
| `core/auth/providers.py`, `api/auth_views.py`, `SessionExpiredDialog`, `LoginPage` (rebrand) | `AdminPage` → pannelli Utenti, Ruoli, Anagrafiche, Catalogo, Import | Trigger append-only timesheet |
| `TrackedModel`, `current_user`, middleware, `exceptions.py`, `concurrency.py`, `renderers.py`, `pagination.py` | `exporters.py` → export progetto/portafoglio | pdfplumber, pandas (dichiarato e non usato) |
| `AppShell`, `CommandPalette`, `Controls`, `DataTable`, `KpiCard`, `InfoTooltip`, `UiState`, `PageHeader`, `StatusBadge`, `lib/api.ts`, `lib/format.ts`, `styles/index.css`, `tailwind.config.ts` | `importers/batch.py` (dry-run/apply/rollback) → importer Excel Controlli | Dipendenze dichiarate ma inutilizzate (zod, date-fns, react-virtual, cva, radix toast/select) — da valutare caso per caso |
| `deploy/*`, compose, Makefile, pre-commit, `backup/restore` | `ManagementReportPage` + `report.css` → **report Controlli A4 orizzontale** con paginazione | — |
| `django-simple-history` + `AdminAuditEvent` | — | — |

---

## 2. Analisi dell'Excel `ControlliSolution_2026.xlsx`

### 2.1 Struttura fisica [V]
- **17 sheet**: `Dati`, `Controlli Template` + **15 sheet progetto** (il prompt dice "14 sheet" ma ne elenca 15; il PDF conta 15 progetti → **i progetti sono 15**). La numerazione "8." è duplicata (`8. Asset sede rete`, `8.APP FB AI`) e l'ordine degli sheet non è quello numerico.
- Nessuna formula. Le convalide dati sono estensioni x14 (openpyxl le scarta in lettura) → presumibilmente liste su `Dati!A` (esiti) e `Dati!C` (uffici).
- Layout di ogni sheet progetto:

| Riga | Col A | Col B | Col C | Coppie (D,E), (F,G), (H,I)… |
|---|---|---|---|---|
| 1 | "Attività di controllo" | "Scopo" | "Priorità" | `Esito` · `Data del Controllo & Note` (in alcuni sheet "Esito & Data del Controllo") |
| 2 | Data | — | — | data sessione **nella colonna Note** (E2, G2…) |
| 3 | Architetto | — | — | architetto della sessione (colonna Note) |
| 4 | PM | PM "di progetto" (spesso vuoto) | — | PM della sessione (colonna Note) |
| 5 | Ufficio Change | ufficio "di progetto" | — | ufficio della sessione (colonna Note) |
| 6–20 | testo controllo | ambito | priorità | esito · nota |

- I 15 controlli (righe 6–20) sono **identici al template in tutti gli sheet** (verificato). La priorità contiene spazi iniziali (`' BLOCCANTE'`, `' NON BLOCCANTE'`) → trim in import.
- `Dati`: col A = 4 esiti ammessi; col C = **270 voci** "Ufficio Change": 95 uffici/gruppi interni + **175 "Fornitore - <Nome> - <Gruppo>"** (sembrano *assignment group* ITSM). Contiene rumore: `Da valorizzare sempre`, `Test_Uno`, `Test_ARK`, `External`, tab finale in `IT - Service Engineering\t`, quasi-duplicati (`Servizi Applicativi Comuni & Data Integration` / `SACDI – …`, `Core Banking e Regulatory` / `Gestione Core Banking & Regulatory`, `Fabbriche Fondi, Vita e Danni` / `Gestione Fabbriche Fondi, Vita e Danni`).

### 2.2 Modello dati implicito [V]

```
Progetto (= sheet) 1──N Sessione (= coppia colonne) 1──15 Esito-controllo (esito + nota)
Progetto ── Ufficio Change, PM (header col B, spesso vuoto)
Sessione ── data, architetto, PM, ufficio (snapshot, ripetuti per ogni sessione)
Controllo (template) ── testo, ambito, priorità (nessun codice, nessuna versione)
```
Nessun concetto di: codice controllo, stato progetto, data go-live, sessione pianificata vs eseguita, evidenza, debito tecnico, decisione Board, chiusura.

### 2.3 Inventario progetti [V]

| Sheet | Uff. (ultima sess. con esiti) | Architetto | PM | Sessioni con esiti | Ultima data | Note |
|---|---|---|---|---|---|---|
| 0. BCBS239 Risk | Data & BI | Fabio Borsotti | — | 2 (+1 vuota 18/11) | 31/10/2026 | S3 vuota con data passata |
| 1. BCBS239 Profittability | Data & BI | Fabio Borsotti | Marco Lanciotti | 4 | **21/12/2026 (futura)** | S2=S3=S4 identiche (copia) |
| 2. Motore Credito | Data & BI | Fabio Borsotti | Carlo Fabrizio Corno | 4 | 25/11/2026 | S2 e S3 stessa data 29/10 |
| 3. Gestione Doppio CR | Data & BI | Fabio Borsotti | — | 2 | **15/01/2027 (futura)** | header B5 = "Access Identity e Amministrazione Rete" ≠ sessioni "Data & BI" |
| 4. BCBS239 Operational Risk | Data & BI | Fabio Borsotti | — | 2 | **26/11/2027 (anomala)** | probabile refuso 2026 |
| 5. BCBS239 Segnaletico | Data & BI | Fabio Borsotti | — | 2 | 16/11/2026 | — |
| 6. Adeguamenti bonifici | Gestione Canali | "Di Salvo" | Valentina Mannù | 6 | 14/10/2026 | 6 sessioni identiche (copia mensile), header B4/B5 vuoti, 3 sessioni senza data |
| 7. TARGET MARKET | Rete di Vendita IT | Gabriele Cataldo | GIULIA CACO | 1 | 27/10/2026 | S2/S3 placeholder template (18/10 < 27/10) |
| 8. Asset sede rete | Canali Diretti IT | Gianvito Bleve | Luigi Maggio | 1 (+8 vuote) | 11/05/2026 | 9 sessioni tutte datate 11/05 |
| 8.APP FB AI | Rete di Vendita IT | Nadia Barulli | FRANCESCO BATTAGLIA | 1 | 02/11/2026 | S2/S3 placeholder |
| 9.Upgrade Wfem | Rete di Vendita IT | Nadia Barulli | Sandra Patricia Recchia | 1 | 09/11/2026 | S2/S3 placeholder |
| 10.PAF | Rete di Vendita IT | Nadia Barulli | Daila Bertuzzi | 1 | 09/11/2026 | S2/S3 placeholder |
| 11.EVA | Rete di Vendita IT | Nadia Barulli | Daila Bertuzzi (sessione) / FRANCESCO BATTAGLIA (header) | 1 | 09/11/2026 | PM incoerente header↔sessione |
| 12.Marketing Conversazionale | Rete di Vendita IT | Nadia Barulli | FRANCESCO BATTAGLIA | 1 | 02/11/2026 | S2/S3 placeholder |
| 13.Mig. Syb ASE – SUCCESSIONI | Gestione Canali | Fabio Borsotti | "Fabio rossi" | 1 | 09/11/2026 | — |

### 2.4 Anomalie rilevate (oltre a quelle del prompt §2.5) [V]

| ID | Anomalia | Esempi | Trattamento in import |
|---|---|---|---|
| IMP-01 | Placeholder template copiati (`Pippo Pasticio`, `IT Architecture`, date 18/10 e 18/11/2026, Fabio Borsotti) | TARGET MARKET, APP FB AI, Wfem, PAF, EVA, Marketing S2–S3 | Sessione scartata se **vuota** e header = template |
| IMP-02 | Sessioni vuote con data passata | Risk S3 18/11; Asset S2–S9 | Scartate; segnalate ("verifica non registrata?") |
| IMP-03 | Sessioni con esiti e **data futura** | Profittability S4 21/12/26; Doppio CR S2 15/01/27; OpRisk S2 26/11/27 | → **Pianificata** (vedi Q3) |
| IMP-04 | Date duplicate / non cronologiche | Motore Credito S2=S3 29/10; TARGET MARKET 27/10 → 18/10 | Ordine per colonna; anomalia |
| IMP-05 | Sessioni copia-incolla identiche | Bonifici S1…S6, Profittability S2…S4 | Importate; flag "nessuna variazione" |
| IMP-06 | Ufficio diverso header ↔ sessioni | Doppio CR | Vale l'ufficio dell'ultima sessione eseguita (coerente con Power BI); anomalia |
| IMP-07 | PM diverso header ↔ sessione / PM mancante / maiuscole | EVA; Risk, Doppio CR, OpRisk, Segnaletico senza PM; `GIULIA CACO`, `Fabio rossi` | Normalizzazione Title Case + anagrafica Persone; PM vuoto = anomalia da completare |
| IMP-08 | Architetto abbreviato | `Di Salvo` | Mappatura su utente (Q5) |
| IMP-09 | Esito incoerente con nota | Risk S2 RES/PRE-03 "Conforme: non in scope"; Motore S2 PRE-03 "Non è questo progetto che lo implementerà" → Conforme; Profittability PRE-02 "Non si applica il passaggio da ITSO" → Conforme; Doppio CR RES-01/02 "Non è stato richiesto test di carico" → Conforme; Doppio CR PRE-01 "Non è stato esportato il requisito" → Conforme | **Esito originale preservato** (altrimenti i valori IAA di accettazione cambiano, es. Risk → 84,62%); proposta di correzione in report anomalie |
| IMP-10 | "Parziale" nelle note | Risk, Profittability, Motore S1 | Già mappati su *Da revisionare* nell'esito → nessuna azione |
| IMP-11 | Prefisso esito ripetuto nella nota | "Conforme: …", "Non conforme: …" | Prefisso rimosso dalla nota |
| IMP-12 | Riferimenti strutturabili nelle note | `#306234` (debito), "Rientro entro il 01/12/2026", "Produzione a Gennaio 27", "verifica 31/10" | Regex → `TechnicalDebt.external_id`, `due_date`; go-live suggerito; nota conservata |
| IMP-13 | Nota senza esito / esito senza nota di sessione | Risk G12 "da verificare" con esito NC | Conservata |
| IMP-14 | "Da revisionare" usato come "non ancora valutato" | TARGET MARKET, APP FB AI, Marketing: 14/15 *Da revisionare* → IAA 6,67% | Vedi Q4 |
| IMP-15 | Rumore nell'anagrafica `Dati` | `Test_*`, `Da valorizzare sempre`, tab, quasi-duplicati | Esclusi/normalizzati; quasi-duplicati proposti per merge |
| IMP-16 | Colonna `Esito` orfana | V1 in Asset e Bonifici | Ignorata |

### 2.5 Osservazioni sul catalogo (da girare a IT EA) [D]
- AA-01 (application module non pending) e PRE-05 (CI "Installed" su CMDB) si sovrappongono: in Motore Credito hanno la stessa nota "pending install".
- RES-01/RES-02 sono BLOCCANTI ma nella prassi vengono chiusi come Conforme quando il test "non è richiesto" → serve la regola "non richiesto = Non applicabile motivato".
- DOC-01/DOC-02 sono i controlli più spesso non conformi (vedi heatmap §5.5): sono candidati a un'automazione futura (estrazione TE210/TF100 mancanti).

---

## 3. Analisi del PDF `ControlliSolutionV2.pdf`

3 pagine, export Power BI del 25/11/2026 [V]:

| Pag. | Contenuto | Problemi |
|---|---|---|
| 1 | Matrice controlli × progetti (Data ultima verifica, Esito, Architetto, Ricicli) | Scroll orizzontale: si vedono solo 2 progetti su 15 e 11 controlli su 15; colonna "O" troncata; controlli ordinati alfabeticamente (non per codice); testi integrali lunghissimi; colori saturi (`#5f0`), NA senza colore; nessuna legenda |
| 2 | Tabella progetti ordinata per IAA + dettaglio "M_Ultimo Esito" | Solo 7 righe visibili su 15; header "Ufficio Change" coperto dall'icona back; "Data Ultima Verifica (o Programmata)" mescola date eseguite e future (21/12/2026); istruzione interattiva "Clicca su un progetto SOPRA…"; nome tecnico della misura (`M_Ultimo Esito`); dettaglio mostra solo TE210 |
| 3 | Trend "Indice di Aderenza Medio (Banca)" + barre IAA per Ufficio + n° progetti | Timestamp troncato in formato US (`11/25/2026 12:14:40…`); etichetta tecnica `KPI_Data`; asse Y troncato; refuso "Architettulare"; barre senza etichette valore; **crolli a ~7% il 27/10 e il 02/11**; asse temporale fino a dicembre (dati futuri) |

**Logica Power BI ricostruita [V]** (confermata dai numeri):
- IAA progetto = formula §4.1 sull'**ultima sessione con esiti valorizzati**, anche se futura.
- PM e Ufficio presi dalla **sessione**, non dall'header (EVA mostra Daila Bertuzzi; Doppio CR conteggiato in Data & BI). N° progetti: Canali Diretti IT 1 · Data & BI 6 · Gestione Canali 2 · Rete di Vendita IT 6 = **15** ✔.
- IAA medio per Ufficio = media semplice degli IAA progetto: Data & BI **76,13%**, Gestione Canali **72,62%**, Canali Diretti IT **66,67%**, Rete di Vendita IT **53,33%**, coerente con la lunghezza delle barre.
- **Il trend è errato per costruzione**: per ogni giorno calcola la media degli IAA delle *sole sessioni datate quel giorno*, non del portafoglio. Il 27/10 c'è solo TARGET MARKET (6,67%) e il 02/11 solo APP FB AI + Marketing (6,67%), da cui i "crolli"; il picco del 09/11 (94,6%) è dovuto a 4 sessioni tutte al 100% o al 78,57%. La replica numerica coincide con il grafico (§7).

---

## 4. Verifica della formula IAA

$$IAA = \frac{\#Conforme}{\#Controlli - \#Non\ applicabile}$$
calcolata sull'ultima sessione con esiti. *Da revisionare* e *Non conforme* contano come non conformi.

| Progetto | Sessione | Conforme | Controlli − NA | IAA calcolato | Atteso (PDF) | Esito |
|---|---|---|---|---|---|---|
| 0. BCBS239 Risk | S2 31/10 | 12 | 15 − 1 = 14 | **85,71%** | 85,71% | ✅ |
| 1. BCBS239 Profittability | S4 21/12 | 11 | 15 − 1 = 14 | **78,57%** | 78,57% | ✅ |
| 5. BCBS239 Segnaletico | S2 16/11 | 9 | 15 − 5 = 10 | **90,00%** | 90,00% | ✅ |
| 13. Mig. Syb ASE | S1 09/11 | 11 | 15 − 1 = 14 | **78,57%** | 78,57% | ✅ |
| 10. PAF | S1 09/11 | 2 | 15 − 13 = 2 | **100,00%** | 100% | ✅ |

**Test di accettazione: PASS [V]** (`docs/evidence/m0_iaa_check.py`). Anche 9.Upgrade Wfem e 11.EVA danno 100% come nel PDF.

**Robustezza alla nuova regola "solo sessioni Eseguite con data ≤ oggi" [V]:** i 5 valori **non cambiano**. Profittability passa a S3 del 24/11 (stessi esiti, 78,57%); Doppio CR e OpRisk restano a S1 con lo stesso valore. Cambiano invece *data ultima verifica* e *ricicli* (Profittability 4 → 3) → vedi Q3.

**Valori di riferimento portafoglio al 25/11/2026 [V]:** IAA banca (media semplice di 15 progetti) **65,91%**. Trend as-of corretto: mag–ago 66,67% (2 progetti) → 30/09 64,00% (5) → 31/10 64,09% (9) → 25/11 65,91% (15). Nessun crollo.

---

## 5. Proposta

### 5.1 Nome e repo
- Repo: **`C:\dev\solution-controls\`** (già creato; contiene solo `docs/`).
- Nome prodotto: **"CTRL Solution"** (brand e asset in `assets/images/` e `frontend/public/brand/`).
- Stack: **identico a SupplyHub** (§1.1). Nessuna tecnologia nuova tranne quella opzionale per il PDF (§5.6).

### 5.2 Ruoli e capability

| Capability | Solution Architect | Lead Solution | Monitoraggio | Admin |
|---|:-:|:-:|:-:|:-:|
| `portfolio.read` (dashboard, progetti, report) | ✔ | ✔ | ✔ | ✔ |
| `projects.create` / `projects.edit_own` | ✔ | ✔ | | ✔ |
| `projects.edit_any` (anche co-architetti) | | ✔ | | ✔ |
| `sessions.execute_own` | ✔ | ✔ | | ✔ |
| `debts.manage` / `board.record` | ✔ (propri) | ✔ | | ✔ |
| `board.decide` (decisione del Board, IL-030) | | ✔ | | ✔ |
| `closure.request` | ✔ | ✔ | | ✔ |
| `closure.approve` | | ✔ | | ✔ |
| `catalog.manage` (bozza, pubblica versione) | | ✔ | | ✔ |
| `reports.generate` / `exports.run` | ✔ | ✔ | ✔ | ✔ |
| `registry.manage` (uffici, fornitori, persone) | | ✔ | | ✔ |
| `imports.run` · `users.manage` · `privileges.manage` | | | | ✔ |

Group: `solution_architect`, `lead_solution`, `monitoraggio`, `admin`. Override a DB come in SupplyHub.

### 5.3 Modello dati

Tutte le entità estendono `TrackedModel` (UUID, created/updated_by, `version`) e hanno `HistoricalRecords` per l'audit.

```
── Anagrafiche ────────────────────────────────────────────────────────────
Supplier(name, active)
ChangeOffice(name, kind[INTERNO|FORNITORE], supplier?→Supplier, aliases[], active, legacy_label)
Person(full_name, email?, user?→User, kind[PM|ARCHITETTO|ALTRO], active)      # i PM non sono utenti

── Catalogo versionato ────────────────────────────────────────────────────
CatalogVersion(code "2026.1", status[DRAFT|PUBLISHED|RETIRED], published_at, published_by, changelog)
ControlKey(code "AA-01", stable)                      # identità stabile tra le versioni
ControlDefinition(version→CatalogVersion, key→ControlKey, title, full_text, scope[ADERENZA|DOCUMENTALE|PRESIDIO|RESILIENZA],
                  priority[BLOCCANTE|NON_BLOCCANTE], procedure_ref["PIA 02.08"|"PIA 02.05"], evidence_required bool,
                  guidance, sort_order)                # immutabile una volta PUBLISHED

── Progetto ───────────────────────────────────────────────────────────────
Project(code "SOL-2026-001", name, description, change_office→ChangeOffice, pm→Person, owner→User,
        co_architects M2M User, suppliers M2M Supplier, type[BUSINESS|ITxIT], start_date,
        golive_planned_date, end_planned_date, status[BOZZA|ATTIVO|SOSPESO|IN_CHIUSURA|CHIUSO],
        catalog_version→CatalogVersion (bloccata dopo la 1ª sessione eseguita), legacy_sheet_name)
ProjectLink(project, kind[RFC|REPO|SHAREPOINT|ALTRO], label, url)
ProjectControl(project, definition→ControlDefinition, applicable bool, na_reason)   # applicabilità da censimento

── Sessioni ───────────────────────────────────────────────────────────────
VerificationSession(project, seq, status[PIANIFICATA|ESEGUITA|ANNULLATA], planned_date, executed_date,
                    architect→User, pm_snapshot, change_office_snapshot, next_verification_date,
                    summary, copied_from→VerificationSession?)
ControlAssessment(session, project_control, outcome[CONFORME|NON_CONFORME|DA_REVISIONARE|NON_APPLICABILE],
                  note, action_owner→Person?, due_date?, changed_vs_previous bool,
                  technical_debt→TechnicalDebt?, board_escalation→BoardDecision?)
Evidence(assessment, kind[VERBALE|MINUTA|MAIL|LINK|FILE], title, url?, file?, uploaded_by)

── Governance ─────────────────────────────────────────────────────────────
TechnicalDebt(project, control_key, external_id "#306234", description, owner→Person, due_date,
              status[APERTO|CHIUSO], closed_at, origin_assessment)
BoardDecision(project, control_key, assessment, status[IN_ATTESA|APPROVATA_DEROGA|RESPINTA],
              decision_date, reference, notes)
ProjectClosure(project, outcome[CERTIFICATO|CHIUSO_CON_DEBITI|CHIUSO_CON_DEROGA], checklist JSON,
               requested_by, requested_at, approved_by, approved_at, notes)

── Trasversali ────────────────────────────────────────────────────────────
KpiSettings(singleton: weight_blocking=2, weight_non_blocking=1, readiness_days=30, coverage_days=45)
ReportSnapshot(kind[PORTAFOGLIO|PROGETTO], filters JSON, payload JSON, sha256, created_by, created_at)
ImportBatch / ImportAnomaly(sheet, cell, rule "IMP-09", severity, message, proposed_fix, decision[ACCETTA|RIFIUTA|MODIFICA])
AdminAuditEvent (da SupplyHub)
```

**Regole di dominio principali:**
- **R1** IAA e KPI usano solo sessioni `ESEGUITA`; una sessione futura non può essere marcata eseguita.
- **R2** Nuova sessione = copia-avanti degli esiti dell'ultima eseguita; `changed_vs_previous` è calcolato al salvataggio ed evidenziato in UI.
- **R3** Un progetto ATTIVO deve sempre avere `next_verification_date` ≥ oggi (o una sessione PIANIFICATA). Altrimenti l'alert "senza prossima verifica" alimenta la copertura.
- **R4** BLOCCANTE ≠ Conforme/NA in una sessione eseguita → serve un `BoardDecision` (almeno IN_ATTESA). NON BLOCCANTE ≠ Conforme → serve un `TechnicalDebt` con owner e due_date, oppure la data di rientro.
- **R5** Chiusura *Certificato* solo se tutti i controlli applicabili sono Conforme. *Chiuso con deroga Board* se esistono BLOCCANTI non conformi, tutti con `BoardDecision=APPROVATA_DEROGA`. *Chiuso con debiti* se esistono solo NON BLOCCANTI aperti con debito registrato. DOC-01/DOC-02 incompleti a fine progetto → debito automatico proposto.
- **R6** Il catalogo PUBLISHED è immutabile: le modifiche creano una nuova versione. I progetti restano sulla versione con cui sono nati, e la migrazione volontaria passa per mapping `ControlKey`.
- **R7** NA richiede motivazione (`na_reason`/nota obbligatoria).

### 5.4 KPI — definizioni operative

| KPI | Definizione | Note |
|---|---|---|
| **IAA** | Conforme / (applicabili) sull'ultima sessione eseguita | continuità con Power BI (test §4 PASS) |
| **IAA ponderato** | Σ w·[Conforme] / Σ w su applicabili; w_B = 2, w_NB = 1 (configurabili) | valori seed calcolati in M3 |
| **IAA banca** | media semplice degli IAA dei progetti nel perimetro filtrato | come Power BI; alternativa "pooled" in tooltip |
| **IAA as-of(d)** | media degli IAA dell'ultima sessione eseguita con data ≤ d, per i progetti già avviati a d | trend corretto, granularità settimanale/mensile |
| **BLOCCANTI aperti** | n° BLOCCANTI ≠ Conforme/NA nell'ultima sessione | per progetto e totale |
| **Readiness go-live** | 🔴 BLOCCANTI aperti e go-live ≤ X gg (default 30) o già passato · 🟠 BLOCCANTI aperti oltre X gg, o NB aperti senza debito, o prossima verifica mancante · 🟢 altrimenti | semaforo in testo + colore (accessibile) |
| **Ricicli** | n° sessioni ESEGUITE | — |
| **Aging NC** | giorni tra la 1ª sessione in cui un controllo diventa ≠ Conforme e la 1ª successiva in cui torna Conforme/NA; per i non risolti, giorni a oggi | media e mediana |
| **Copertura** | % progetti ATTIVI con sessione eseguita negli ultimi N gg (default 45) + elenco progetti senza prossima verifica | — |
| **IAA per Ufficio / per Ambito** | media IAA progetto per ufficio; per ambito: IAA ristretto ai controlli dell'ambito | — |
| **Heatmap** | controlli × progetti, cella = ultimo esito | + "Top controlli critici" = % progetti non conformi per controllo |
| **Effort team** | sessioni eseguite e progetti seguiti per architetto, nel periodo | etichettato come *carico/presidio*, non valutazione |
| **Debiti / Board** | debiti aperti/creati/chiusi nel periodo, scaduti; escalation per stato | — |

Valori seed attesi al 25/11/2026 (dati Excel): IAA banca 65,91%. Top critici [V, lettura ultima sessione]: DOC-01 non Conforme in 11/15 progetti, DOC-02 in 10/15 (OpRisk ha TF100 Conforme).

### 5.5 Schermate (wireframe testuali)

Shell SupplyHub: sidebar (Panoramica · Progetti · Sessioni · Debiti & Board · Report | Catalogo · Anagrafiche · Import · Amministrazione), topbar con Ctrl+K e tema.

**A. Dashboard portafoglio**
```
┌ FilterBar: Periodo ▾ | Ufficio ▾ | Architetto ▾ | Stato ▾ | Ambito ▾ | Priorità ▾ ───────────────┐
│ [IAA banca 65,9% ▲] [Progetti attivi 15] [BLOCCANTI aperti n] [A rischio go-live n] [Debiti n] [Copertura %] │
├──────────────── Trend IAA as-of (banca + 4 ambiti) ────────────┬──── IAA per Ufficio (barre) ───┤
├──────────────── Ranking progetti (DataTable) ───────────────────┴──── Top controlli critici ──────┤
│ Semaforo | Progetto | Ufficio | PM | Architetto | Ricicli | Ultima | Prossima | IAA | IAA pond.   │
├──────────────── Heatmap controlli × progetti (codici, tooltip con testo integrale) ───────────────┤
```

**B. Progetto: dettaglio**. Header con codice, stato, readiness, go-live (countdown) e IAA gauge. Tab:
1. Panoramica (anagrafica, link, KPI di progetto)
2. **Matrice** (righe = controlli con codice/ambito/priorità, colonne = sessioni; celle colorate + icona, con marker "cambiato" e nota in popover; colonna sessione pianificata tratteggiata)
3. Sessioni (timeline)
4. Debiti & Board
5. Evidenze
6. Storico (audit)
7. Chiusura

**C. Wizard censimento**:
1. Anagrafica (codice, nome, descrizione, tipologia)
2. Organizzazione (Ufficio Change con ricerca, PM, owner, co-architetti, fornitori)
3. Pianificazione (avvio, go-live, fine, prima verifica)
4. Catalogo & applicabilità (versione + toggle NA motivato per controllo)
5. Riepilogo

**D. Esecuzione sessione**:
```
Sessione #3 · Pianificata 18/11 → [Segna come eseguita]   Prossima verifica: [__/__/____]*
Filtri: Ambito | Solo cambiati | Solo non conformi
┌ AA-02  BLOCCANTE  Aderenza pattern …            Prec.: Da rev.  →  [C][NC][DR][NA]  ● cambiato
│   Nota ▢  Owner ▢  Rientro ▢  Debito #▢  [Escalation Board]  Evidenze (+)
└ … (15 righe, testo integrale espandibile, tooltip non sovrapposti al contenuto)
Barra fissa: IAA live 78,6% · BLOCCANTI aperti 1 · [Salva bozza] [Conferma sessione]
```

**E. Chiusura**: checklist R5 con esito proposto e richiesta di approvazione al Lead.

**F. Altre schermate**:
- Registro debiti tecnici (cross-progetto, owner/scadenza/stato, filtro "scaduti")
- Escalation Board
- **Catalogo** (versioni, diff tra versioni, editor bozza, pubblica)
- Anagrafiche (Uffici con merge quasi-duplicati, Fornitori, Persone)
- **Import Excel** (upload → anteprima per sheet → tabella anomalie IMP-xx con decisione → apply → report)
- Report (scelta perimetro/filtri → anteprima → PDF; storico snapshot)
- Amministrazione (utenti, ruoli, parametri KPI, backup)

**Colori esito** (token, con icona per daltonici): Conforme = `ok` ✓ · Non conforme = `danger` ✕ · Da revisionare = `warn` ! · Non applicabile = `muted` –. Badge priorità: BLOCCANTE pieno, NON BLOCCANTE outline.

### 5.6 Report PDF

**Motore (stesso di SupplyHub, potenziato):** pagina React dedicata (`/report/portafoglio`, `/report/progetto/:id`) alimentata da un endpoint che produce e congela un `ReportSnapshot` (payload JSON + SHA-256, riproducibile), con print CSS e grafici **SVG inline**. Per colmare i requisiti mancanti in SupplyHub:
- **Paged.js** (polyfill CSS Paged Media, eseguito nel browser) aggiunge `@page` landscape, header/footer correnti, `counter(page)/counter(pages)`, indice con `target-counter` e link interni cliccabili. Nessuna infrastruttura nuova.
- **Opzionale M5:** endpoint server-side con **Playwright/Chromium headless** che renderizza la *stessa* pagina e restituisce il PDF via API (per invio schedulato al Monitoraggio, senza passare dal browser). Vedi Q2.

**Struttura portafoglio (A4 orizzontale, tema chiaro, palette brand del report SupplyHub):**
1. **Copertina**: logo, "Controlli di Aderenza Architetturale (PIA 02.08)", periodo, data/ora snapshot (formato it-IT completo), versione catalogo, filtri applicati, ID snapshot, "Uso interno".
2. **Indice** cliccabile con numeri di pagina.
3. **Executive summary**: 6 KPI tile e 3–5 messaggi generati da regole (es. "3 progetti con BLOCCANTI aperti a meno di 30 gg dal go-live", "TE210 (DOC-01) non conforme in 11 progetti su 15", "Copertura 87%: 2 progetti senza verifica pianificata").
4. **Trend** IAA as-of: banca + 4 ambiti (small multiples).
5. **Per Ufficio Change**: tabella e barre con etichette valore (IAA medio, n° progetti, BLOCCANTI aperti).
6. **Ranking progetti**: tabella completa su più pagine con header ripetuto e testo a capo, mai troncato.
7. **Heatmap** controlli (codici) × progetti, con legenda colori+simboli.
8. **Punti di attenzione**: BLOCCANTI non conformi, rientri scaduti, escalation Board, debiti tecnici.
9. **Appendice A**: una scheda per progetto (anagrafica, timeline sessioni, matrice esiti, note sintetiche, evidenze).
10. **Appendice B**: catalogo controlli con testo integrale. **Appendice C**: glossario e metodo di calcolo KPI (formule §5.4).

Header: "ARCHITETTURE IT · Controlli Solution · <periodo>". Footer: "Uso interno · Snapshot <id> · Pag. X di Y".
**Scheda singolo progetto** (da condividere col PM): copertina compatta, KPI di progetto, matrice sessioni, punti aperti con owner/scadenza, evidenze, firma/approvazione chiusura.

### 5.7 Import Excel (idempotente)
- Comando `manage.py import_controlli_xlsx <file> [--dry-run]` e UI Import, con lo stesso pattern batch di SupplyHub: preview, decisioni sulle anomalie, apply con hash di conferma, rollback.
- Chiave di idempotenza: `legacy_sheet_name` + hash del contenuto sheet. Un re-import aggiorna senza duplicare.
- Mapping: righe 6–20 → `ControlKey` AA-01…RES-02 del catalogo seed **2026.1**, con il testo integrale del template corretto dai refusi ("Pattern", "predisposta", "evidenza", "attivato", "incident", "infrastrutturale").
- Sessione importata come ESEGUITA se ha esiti e data ≤ data import; PIANIFICATA se ha data futura (Q3); scartata se vuota (IMP-01/02).
- Esiti originali **mai modificati automaticamente**: le correzioni proposte (IMP-09) restano anomalie che l'architetto accetta o rifiuta.
- Output: `ImportAnomaly` consultabile + export Excel del report anomalie da far validare.

### 5.8 Piano a milestone (con gate)

| M | Contenuto | Gate di verifica |
|---|---|---|
| **M0** | Discovery (questo documento) | Approvazione + risposte §6 |
| **M1** | Scaffolding da SupplyHub (rebrand), auth/ruoli/capability, anagrafiche, catalogo versionato + seed 2026.1, importer Excel + report anomalie, audit | `pytest` verde; import dei 15 progetti; **test KPI §4.1 automatizzato sul DB**; login per i 4 ruoli |
| **M2** | Wizard censimento, sessioni (pianifica/esegui/copia-avanti/diff), matrice, evidenze, debiti, Board, chiusura con regole R1–R7, export Excel | Test di dominio su R1–R7; E2E Playwright del flusso censimento → sessione → chiusura |
| **M3** | Dashboard KPI (§5.4), filtri globali, heatmap, trend as-of, effort | Test KPI: IAA banca 65,91%, uffici 76,13 / 72,62 / 66,67 / 53,33, trend senza crolli |
| **M4** | Report PDF portafoglio + scheda progetto (Paged.js), snapshot | PDF generato dai dati seed; checklist visiva (nessun troncamento, indice, numerazione, legenda) |
| **M5** | Hardening: a11y (axe), performance, backup, docker-compose prod, (opz.) PDF server-side, Entra ID | Smoke test su ambiente docker; `docs/MANUALE.md` |

A ogni gate: recap di 2–3 righe, evidenze di test, % di completamento realistica, prossimo passo. Le piccolezze vanno in `docs/ISSUE_LOG.md`.

---

## 6. Domande aperte

Sono solo quelle bloccanti. Per ciascuna è indicato il default che adotterò se confermato.

| # | Domanda | Impatto | Default proposto |
|---|---|---|---|
| **Q1** | Login: per il prototipo vanno bene **account locali** come SupplyHub (Entra ID resta stub, da attivare in M5)? Servono nomi ed email degli utenti iniziali (architetti: Fabio Borsotti, Gianvito Bleve, Nadia Barulli, Gabriele Cataldo, "Di Salvo"; Lead; Monitoraggio). | M1 | Account locali + utenti demo per ruolo |
| **Q2** | PDF: basta **stampa browser + Paged.js** (stesso motore SupplyHub, zero infrastruttura) o serve anche la **generazione server-side** (Playwright/Chromium nel container, circa +400 MB) per invii automatici al Monitoraggio? | M4/M5 | Paged.js in M4; server-side opzionale in M5 |
| **Q3** | Sessioni Excel **con esiti ma data futura** (Profittability 21/12/2026, Doppio CR 15/01/2027, OpRisk 26/11/2027): le importo come **Pianificate** (esiti come bozza precompilata) o come Eseguite? L'IAA non cambia; cambiano ricicli e data ultima verifica. OpRisk 2027 è un refuso per 26/11/2026? | M1 | Pianificate; 2027-11-26 segnalata come anomalia |
| **Q4** | I progetti con 14/15 *Da revisionare* (TARGET MARKET, APP FB AI, Marketing; IAA 6,67%) sono "non ancora valutati". Introduco un esito **"Da valutare"** escluso dal denominatore? Questo cambierebbe la formula ufficiale, quindi lo propongo solo come KPI aggiuntivo "% valutato" e lascio l'IAA invariato. | M1/M3 | IAA invariato + KPI "completezza valutazione" |
| **Q5** | Esistono altri attributi di progetto ufficiali (codice PPM/demand, budget, sponsor) da usare come chiave o anagrafica, oppure genero un codice `SOL-AAAA-NNN`? | M1 | Codice generato + campo libero "ID demand" |

Non bloccanti (si procede col default): nome prodotto (§5.1) · pesi IAA ponderato 2/1 · X = 30 gg readiness · N = 45 gg copertura · IAA banca come media semplice.

---

## 7. Evidenze

| Cosa | Dove | Esito |
|---|---|---|
| Test di accettazione IAA (5 progetti) | `python docs/evidence/m0_iaa_check.py "<path>\ControlliSolution_2026.xlsx" 2026-11-25` | **PASS** [V] |
| IAA per Ufficio, n° progetti, IAA banca | stesso script | coerenti con PDF pag. 3 [V] |
| Ricostruzione del trend Power BI (causa dei crolli) | stesso script, sezione "replica" | coincide con PDF pag. 3 [V] |
| Analisi supplier-ledger | lettura file (nessuna modifica al repo) | [V] |
| Anomalie IMP-01…16 | dump dell'Excel celle per sheet | [V] |
