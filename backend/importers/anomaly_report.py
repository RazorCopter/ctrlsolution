"""Report Excel delle anomalie di import, da far validare agli architetti (Discovery §5.7)."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HEADERS = ("Regola", "Gravità", "Sheet", "Cella", "Messaggio", "Correzione proposta", "Decisione", "Nota")
SEVERITY_FILL = {"ERROR": "F8D7DA", "WARNING": "FFF3CD", "INFO": "E7F1FF"}
SEVERITY_ORDER = {"ERROR": 0, "WARNING": 1, "INFO": 2}


def _row(anomaly: Any) -> tuple[str, ...]:
    return (
        anomaly.rule,
        anomaly.severity,
        anomaly.sheet,
        anomaly.cell,
        anomaly.message,
        anomaly.proposed_fix,
        getattr(anomaly, "decision", "") or "",
        getattr(anomaly, "decision_note", "") or "",
    )


def write_anomaly_report(anomalies: Iterable[Any], path: str | Path) -> Path:
    """Scrive il foglio anomalie (ParsedAnomaly o ImportAnomaly) in un .xlsx."""
    items = sorted(anomalies, key=lambda a: (a.rule, SEVERITY_ORDER.get(a.severity, 9), a.sheet, a.cell))
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Anomalie"
    ws.append(HEADERS)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="0B1F4D")
    for anomaly in items:
        ws.append(_row(anomaly))
        fill = PatternFill("solid", fgColor=SEVERITY_FILL.get(anomaly.severity, "FFFFFF"))
        ws.cell(ws.max_row, 2).fill = fill
    widths = (10, 10, 30, 22, 80, 60, 12, 30)
    for index, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(index)].width = width
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    out = Path(path)
    wb.save(out)
    return out
