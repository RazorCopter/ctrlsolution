# HANDOVER M3 · KPI · CTRL Solution

Per chi prosegue con M4 (report PDF). Riferimenti: `M3_KPI.md` (specifica e decisioni A1–A17), `ISSUE_LOG.md` (IL-034…041), `HANDOVER_M2.md`.

## Cosa c'è
- **Motore** `backend/domain/kpi.py`: `load_portfolio()` carica tutto in una passata (query fisse); formule pure con `as_of` esplicito; `compute_dashboard()` assembla i KPI. Semantica fissata: *aperto* = NC + DR sempre distinti; bloccanti aperti = ≠ Conforme/N.A. (A2); go-live mancante = ARANCIONE, mai rosso (A3); aging solo da NC (A4); critici = (NC+DR)/applicabili (A5); `to` = `as_of`, `from` solo per trend/effort/flussi (A8).
- **API** `GET /kpi/dashboard` (filtri, preset, drill-down, `options`) e `GET|PATCH /kpi/settings` (Admin, lock, audit). Indici già in percentuale a 2 decimali.
- **UI**: dashboard `/` e pannello Parametri KPI in Amministrazione (vedi `M3_KPI.md`).
- Estensione di `domain/kpi.py` senza nuove architetture; nessun lavoro su PDF/M5.

## Valori di riferimento (dati reali, 25/11/2026)
IAA banca **65,91%** (pooled 56,21%, ponderato 67,35%) · uffici 76,13 / 72,62 / 66,67 / 53,33 · trend 66,67 → 64,00 (5) → 64,09 (9) → 65,91 (15) · bloccanti aperti 33 su 9 progetti (2 NC) · DOC-01 11/12 (4 NC + 7 DR), DOC-02 10/12 · aging NC 14 episodi, media 86,2 gg, mediana 68 · copertura 14/15, 12 senza prossima verifica · 15/15 senza go-live → readiness 15 arancioni.

## Come si verifica
```powershell
cd backend;  ..\.venv\Scripts\python -m pytest     # 231 test, ~4 min (53 sui KPI)
cd frontend; npm run lint; npm test; npm run build  # 17 test Vitest
cd frontend; $env:E2E_SCREENSHOTS=1; npm run e2e    # 15 test, ~3 min; `real-data` richiede doc/ControlliSolution_2026.xlsx
```

## Da sapere / per M4
- La readiness è informativa solo con go-live e verifiche compilati (IL-035): oggi 15/15 arancioni. IL-036 **chiusa**: per i non bloccanti «aperto» = NC+DR (split NC/DR sempre separato); R4 resta solo sui NC.
- I parametri KPI sono globali e retroattivi: M4 deve congelare i valori in `ReportSnapshot` (non esiste ancora).
- I componenti grafici sono SVG semplici (`TrendChart`, barre HTML): riusabili nel report. `compute_dashboard` è già l'unica fonte dei numeri: il PDF deve leggere da lì, non ricalcolare.
- Aperti: IL-029, IL-031/032/033, IL-035, IL-037…041. **M3 approvata e CLOSED.**
