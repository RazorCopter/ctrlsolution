# M3 · KPI — specifica approvata

Fonte: `00_DISCOVERY.md` §5.4/§5.5-A, raffinata dalla Fase 1 di M3 (decisioni A1–A17, ISSUE_LOG IL-034). Tutti i KPI si calcolano sull'**ultima sessione eseguita con data ≤ `as_of`** (R1); `to` = `as_of`.

## Perimetro e filtri
- Perimetro di default: progetti ATTIVO, IN_CHIUSURA, SOSPESO (A1); BOZZA e CHIUSO solo con il filtro Stato.
- Ufficio e Architetto = quelli dell'ultima sessione eseguita ≤ `as_of`, con ripiego su ufficio/owner del progetto (A7). Valutati a ogni data nel trend.
- Ambito e Priorità **restringono il calcolo** (IAA ristretto, bloccanti, heatmap), non solo la vista (A9).
- Periodo: `to` = `as_of` per tutto; `from` solo per trend, effort e flussi dei debiti (A8).

## Definizioni
| KPI | Definizione |
|---|---|
| IAA | Conformi / (esiti − N.A.); «Da revisionare» e «Non conforme» valgono come non conformi |
| IAA ponderato | Σ w·[Conforme] / Σ w sugli applicabili; w = 2 bloccante, 1 non bloccante (`KpiSettings`) |
| IAA banca | media semplice degli IAA di progetto (pooled mostrato a parte); stessa regola per ufficio e ambito (A6) |
| Trend as-of(d) | IAA banca con l'ultima sessione ≤ d, solo progetti con ≥1 sessione ≤ d (A17); settimanale fino a 6 mesi, poi mensile (A14) |
| Variazione | IAA banca a `to` − IAA banca a `to − 30 gg`, in punti percentuali (A10) |
| BLOCCANTI aperti (A2) | esiti BLOCCANTE ≠ Conforme/N.A.; split «di cui Non conformi» / «Da revisionare» |
| Readiness (A3) | ROSSO: bloccanti aperti **e** go-live ≤ `as_of + X` gg (o passato). ARANCIONE: bloccanti aperti con go-live oltre X, **o go-live mancante**; oppure non bloccanti aperti (Non conformi + Da revisionare, IL-036) senza debito/rientro; oppure prossima verifica assente/scaduta; oppure nessuna sessione eseguita. VERDE: altrimenti. Il tile «A rischio» = n° ROSSI + n° progetti **senza go-live** in evidenza |
| Ricicli | n° sessioni eseguite ≤ `as_of` |
| Aging NC (A4) | episodio = da una sessione con **Non conforme** alla prima successiva Conforme/N.A.; i Da revisionare non aprono né chiudono; aperto → giorni fino a `as_of`; ricaduta = nuovo episodio; media e mediana |
| Copertura (A11) | progetti ATTIVI con sessione eseguita negli ultimi N gg (≤ N, inclusivo) / progetti ATTIVI (anche mai eseguiti); più l'elenco senza prossima verifica |
| Controlli critici (A5) | (Non conforme + Da revisionare) / progetti con il controllo **applicabile** (N.A. esclusi); split NC / DR e N.A. nel dettaglio |
| Completezza valutazione | esiti ≠ Da revisionare / esiti (Q4) |
| Effort (A12) | per architetto della sessione: sessioni eseguite nel periodo, progetti con sessioni nel periodo, progetti di cui è owner (attivi) |
| Debiti / Board (A13) | debiti aperti a `as_of` (creati ≤ e non chiusi entro), creati e chiusi in [from, to], scaduti (aperti con scadenza < `as_of`); Board: stato **corrente** |

Confini: tutte le date sono inclusive (`from ≤ d ≤ to`); un debito chiuso il giorno `as_of` non è più aperto; sessioni con data > `as_of` non esistono per il KPI.


## API (Blocco 2)
- `GET /api/v1/kpi/dashboard` — `as_of` (default oggi, mai futura: R1), `preset` (`30`/`90`/`365`/`ytd`/`custom`, default 365) o `from`, filtri `office`, `architect`, `status`, `scope`, `priority` (liste separate da virgola). Risposta: `cards`, `trend`, `by_office`, `by_architect`, `by_scope`, `ranking`, `critical_controls`, `blocking_detail`, `heatmap` (con id di progetto e sessione per il drill-down), `aging`, `effort`, `debts_board`, `applied` (filtri e parametri usati), `options` (valori dei filtri). Indici già in percentuale (stringhe a 2 decimali), date ISO, id stringhe. Lettura: `portfolio.read`.
- `GET /api/v1/kpi/settings` (tutti i ruoli) · `PATCH` (solo Admin, `expected_version` obbligatorio, audit `kpi.settings_changed`). Limiti: pesi 1–10, soglie 1–365 giorni.
- Query fisse (indipendenti dal numero di progetti).


## Interfaccia (Blocco 3)
- **Home `/`**: filtri nell'URL (`preset`, `from`, `as_of`, `office`, `architect`, `status`, `scope`, `priority`; stessi nomi dell'API), 6 tile, trend (banca + 4 ambiti, serie attivabili, lettura in pannello fisso, tabella equivalente), IAA per ufficio/architetto/ambito, ranking (clic → progetto), controlli critici (split NC/DR, N.A.), aging, heatmap (clic → sessione), effort, debiti e Board.
- **Tile «A rischio go-live»**: conta i ROSSI; il numero di progetti **senza go-live** è sempre in un riquadro ambra (A3).
- **Tile BLOCCANTI aperti**: totale e «di cui N non conformi · M da revisionare · P progetti» (A2); il dettaglio elenca progetto, controllo ed esito.
- **Amministrazione → Parametri KPI** (Admin): pesi, soglia go-live, finestra di copertura, con avviso di ricalcolo retroattivo ed effetto del salvataggio.
- Nessun tooltip fluttuante sui dati: le letture di trend e heatmap sono pannelli in flusso; i `?` servono solo per le definizioni.

## Verifica
Backend: `test_m3_kpi.py` (39 sintetici, confini temporali), `test_m3_kpi_real.py` (valori Excel), `test_m3_api.py`. E2E: `dashboard.spec.ts` (dati sintetici isolati per ufficio) e `real-data.spec.ts` (import dell'Excel dall'interfaccia e valori di riferimento sulla dashboard; si salta se `doc/ControlliSolution_2026.xlsx` manca).
