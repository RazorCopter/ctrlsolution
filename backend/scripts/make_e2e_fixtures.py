r"""Genera i workbook sintetici per l'E2E dell'import da interfaccia (nessun dato reale).

    cd backend; ..\.venv\Scripts\python scripts\make_e2e_fixtures.py

Stesso layout dell'Excel dei controlli (Discovery §2.1): foglio «Controlli Template» + uno sheet
progetto con una sessione eseguita il 10/11/2026.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from catalog.seed import SEED_2026_1

OUT = Path(__file__).resolve().parents[2] / "frontend" / "e2e" / "fixtures"
SCOPE = {
    "ADERENZA": "Aderenza architetturale", "DOCUMENTALE": "Documentale",
    "PRESIDIO": "Presidio", "RESILIENZA": "Resilienza",
}  # fmt: skip


def build(path: Path, sheet_name: str, architect: str) -> None:
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    template = wb.create_sheet("Controlli Template")
    sheet = wb.create_sheet(sheet_name)
    for ws in (template, sheet):
        for item in SEED_2026_1:
            ws.cell(item.sheet_row, 1, item.full_text)
            ws.cell(item.sheet_row, 2, SCOPE[item.scope])
            ws.cell(item.sheet_row, 3, item.priority.replace("_", " "))
    sheet.cell(1, 4, "Esito")
    sheet.cell(1, 5, "Data del Controllo & Note")
    sheet.cell(2, 5, dt.date(2026, 11, 10))
    sheet.cell(3, 5, architect)
    sheet.cell(4, 5, "Paola E2E")
    sheet.cell(5, 5, "Ufficio E2E Data & BI")
    for item in SEED_2026_1:
        sheet.cell(item.sheet_row, 4, "Conforme" if item.code != "AA-02" else "Non conforme")
    wb.save(path)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    build(OUT / "e2e-import-uno.xlsx", "0. E2E Import Uno", "Marco Importato")
    build(OUT / "e2e-import-due.xlsx", "0. E2E Import Due", "Marco Importato")
    print(f"Scritti due file in {OUT}")
