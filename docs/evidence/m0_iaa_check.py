"""M0 - Verifica riproducibile IAA e trend sull'Excel ControlliSolution_2026.xlsx.

Uso:  python docs/evidence/m0_iaa_check.py <percorso ControlliSolution_2026.xlsx> [YYYY-MM-DD oggi]

Regole (Discovery §3):
- Sheet progetto = tutti tranne 'Dati' e 'Controlli Template'.
- Righe 6..20 = 15 controlli. Coppie di colonne (Esito, Note) a partire da D/E.
- Header sessione (Data, Architetto, PM, Ufficio) in righe 2..5 della colonna Note.
- Sessione "con esiti" = almeno un esito valorizzato.
- IAA = #Conforme / (#Controlli - #Non applicabile) sull'ultima sessione con esiti.
"""
import collections
import datetime as dt
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
path = sys.argv[1]
today = dt.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else dt.date.today()
wb = openpyxl.load_workbook(path, data_only=True)

EXPECTED = {  # test di accettazione §4.1 del prompt
    "0. BCBS239 Risk": "85.71",
    "1. BCBS239 Profittability": "78.57",
    "5. BCBS239 Segnaletico": "90.00",
    "13.Mig. Syb ASE - SUCCESSIONI": "78.57",
    "10.PAF(Piano Accumulo Familiare": "100.00",
}


def sessions_of(ws):
    out, col = [], 4
    while col <= ws.max_column:
        es = [ws.cell(r, col).value for r in range(6, 21)]
        es = [e.strip() for e in es if isinstance(e, str) and e.strip()]
        d = ws.cell(2, col + 1).value
        if es:
            c = collections.Counter(es)
            den = len(es) - c["Non applicabile"]
            out.append({
                "idx": (col - 4) // 2 + 1,
                "date": d.date() if isinstance(d, dt.datetime) else None,
                "conf": c["Conforme"], "den": den,
                "iaa": c["Conforme"] / den if den else None,
                "ufficio": ws.cell(5, col + 1).value,
            })
        col += 2
    return out


projects = {ws.title: sessions_of(ws) for ws in wb.worksheets if ws.title not in ("Dati", "Controlli Template")}
print(f"Progetti: {len(projects)}  (oggi={today})\n")
ok = True
for name, ss in projects.items():
    last = ss[-1]
    val = f"{last['iaa'] * 100:.2f}"
    exp = EXPECTED.get(name)
    tag = "" if exp is None else ("  OK" if exp == val else f"  KO atteso {exp}")
    ok &= exp is None or exp == val
    print(f"{name:40s} ricicli={len(ss)} ultima={last['date']} IAA={last['conf']}/{last['den']}={val}%{tag}")

by_uff = collections.defaultdict(list)
for ss in projects.values():
    by_uff[ss[-1]["ufficio"]].append(ss[-1]["iaa"])
print("\nIAA medio per Ufficio Change (ufficio dell'ultima sessione con esiti):")
for u, v in sorted(by_uff.items()):
    print(f"  {u:25s} n={len(v)} {sum(v) / len(v) * 100:.2f}%")
allv = [ss[-1]["iaa"] for ss in projects.values()]
print(f"IAA banca (media semplice): {sum(allv) / len(allv) * 100:.2f}%")

print("\nTrend 'replica Power BI' (media IAA delle sole sessioni datate quel giorno):")
byday = collections.defaultdict(list)
for ss in projects.values():
    for s in ss:
        if s["date"]:
            byday[s["date"]].append(s["iaa"])
for d in sorted(byday):
    print(f"  {d} {sum(byday[d]) / len(byday[d]) * 100:5.1f}%  sessioni={len(byday[d])}")

print("\nTrend 'as-of' corretto (ultima sessione eseguita <= data, escluse date > oggi):")
for d in sorted({today} | {dt.date(2026, m, 1) - dt.timedelta(days=1) for m in range(6, 12)}):
    last = {}
    for n, ss in projects.items():
        for s in ss:
            if s["date"] and s["date"] <= d and s["date"] <= today:
                last[n] = s["iaa"]
    if last:
        print(f"  {d} {sum(last.values()) / len(last) * 100:5.2f}%  progetti={len(last)}")

print("\nTEST ACCETTAZIONE §4.1:", "PASS" if ok else "FAIL")
