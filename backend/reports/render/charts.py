"""Grafici vettoriali (ReportLab graphics) per i report: trend, barre orizzontali, barra degli esiti.

Solo geometria e testo: i valori arrivano già calcolati dal payload (stringhe percentuali) e qui si
convertono unicamente in coordinate. Ogni serie ha un marcatore e un tratto distinti oltre al colore.
"""

from __future__ import annotations

import datetime as dt
import math
from collections.abc import Sequence
from typing import Any

from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, PolyLine, Rect, String
from reportlab.lib import colors

from reports.render import styles as st
from reports.render.components import fmt_dec, fmt_pct

SERIES_STYLE = {  # ambito -> (colore, tratteggio, marcatore)
    "ADERENZA": (colors.HexColor("#2F6FB5"), (4, 2), "square"),
    "DOCUMENTALE": (colors.HexColor("#B26A00"), (2, 2), "triangle"),
    "PRESIDIO": (colors.HexColor("#4B7F52"), (6, 2), "diamond"),
    "RESILIENZA": (colors.HexColor("#7A4F9E"), (1, 2), "cross"),
}
SERIES_NAME = {"ADERENZA": "Aderenza", "DOCUMENTALE": "Documentale", "PRESIDIO": "Presidio", "RESILIENZA": "Resilienza"}


def _num(value: Any) -> float | None:
    return None if value in (None, "") else float(value)


def _marker(kind: str, x: float, y: float, size: float, color: colors.Color) -> Any:
    h = size / 2
    if kind == "square":
        return Rect(x - h, y - h, size, size, fillColor=color, strokeColor=colors.white, strokeWidth=0.4)
    if kind == "triangle":
        return Polygon([x - h, y - h, x + h, y - h, x, y + h], fillColor=color, strokeColor=colors.white, strokeWidth=0.4)
    if kind == "diamond":
        return Polygon([x - h, y, x, y + h, x + h, y, x, y - h], fillColor=color, strokeColor=colors.white, strokeWidth=0.4)
    if kind == "cross":
        return Polygon(
            [x - h, y - h / 3, x - h / 3, y - h / 3, x - h / 3, y - h, x + h / 3, y - h, x + h / 3, y - h / 3, x + h, y - h / 3,
             x + h, y + h / 3, x + h / 3, y + h / 3, x + h / 3, y + h, x - h / 3, y + h, x - h / 3, y + h / 3, x - h, y + h / 3],
            fillColor=color, strokeColor=colors.white, strokeWidth=0.3,
        )
    return Circle(x, y, h, fillColor=color, strokeColor=colors.white, strokeWidth=0.6)


def _axis_range(values: Sequence[float]) -> tuple[float, float]:
    lo, hi = min(values), max(values)
    lo = max(0.0, math.floor((lo - 8) / 10) * 10)
    hi = min(100.0, math.ceil((hi + 8) / 10) * 10)
    if hi - lo < 20:
        lo = max(0.0, hi - 20) if hi >= 20 else 0.0
        hi = max(hi, lo + 20)
    return lo, hi


def trend_chart(
    points: Sequence[dict[str, Any]],
    width: float,
    height: float,
    *,
    series: dict[str, Sequence[dict[str, Any]]] | None = None,
    value_labels: bool = True,
    legend: bool = True,
) -> Drawing:
    """Linea dell'IAA nel tempo (asse X proporzionale alle date) con serie opzionali per ambito."""
    d = Drawing(width, height)
    main = [(dt.date.fromisoformat(p["date"][:10]), _num(p["iaa"])) for p in points if _num(p.get("iaa")) is not None]
    if not main:
        d.add(String(width / 2, height / 2, "Nessun dato disponibile nel periodo", fontName=st.FONT, fontSize=9, fillColor=st.MUTED, textAnchor="middle"))
        return d
    extra = {k: [(dt.date.fromisoformat(p["date"][:10]), _num(p.get("iaa"))) for p in v] for k, v in (series or {}).items()}
    all_values = [v for _, v in main] + [v for pts in extra.values() for _, v in pts if v is not None]
    lo, hi = _axis_range(all_values)
    left, right, top, bottom = 34.0, 14.0, 22.0 if legend and series else 12.0, 28.0
    inset = 16.0  # margine interno: etichette e marcatori dei punti estremi non toccano gli assi
    pw, ph = width - left - right, height - top - bottom
    t0, t1 = main[0][0], main[-1][0]
    span = max((t1 - t0).days, 1)

    def X(day: dt.date) -> float:
        return left + (inset + (pw - 2 * inset) * (day - t0).days / span if len(main) > 1 else pw / 2)

    def Y(v: float) -> float:
        return bottom + ph * (v - lo) / (hi - lo)

    step = 10 if hi - lo > 30 else 5
    tick = lo
    while tick <= hi + 0.01:
        y = Y(tick)
        d.add(Line(left, y, left + pw, y, strokeColor=st.GRID, strokeWidth=0.4))
        d.add(String(left - 5, y - 2.5, f"{tick:.0f}%", fontName=st.FONT, fontSize=6.8, fillColor=st.MUTED, textAnchor="end"))
        tick += step
    d.add(Line(left, bottom, left + pw, bottom, strokeColor=st.MUTED, strokeWidth=0.6))
    # etichette dell'asse X: evita sovrapposizioni
    last_x = -1e9
    for i, (day, _) in enumerate(main):
        x = X(day)
        if x - last_x >= 40 or (i == len(main) - 1 and x - last_x >= 30):
            d.add(Line(x, bottom, x, bottom - 3, strokeColor=st.MUTED, strokeWidth=0.5))
            d.add(String(x, bottom - 12, day.strftime("%d/%m/%y"), fontName=st.FONT, fontSize=6.6, fillColor=st.MUTED, textAnchor="middle"))
            last_x = x
    for name, pts in extra.items():
        color, dash, marker = SERIES_STYLE.get(name, (st.MUTED, (3, 2), "circle"))
        segment: list[tuple[float, float]] = []
        for day, v in [*pts, (None, None)]:
            if v is not None and day is not None and t0 <= day <= t1:
                segment.append((X(day), Y(v)))
                continue
            if len(segment) > 1:
                d.add(PolyLine([c for xy in segment for c in xy], strokeColor=color, strokeWidth=0.9, strokeDashArray=list(dash)))
            for x, y in segment:
                d.add(_marker(marker, x, y, 4.6, color))
            segment = []
    line = [c for day, v in main for c in (X(day), Y(v))]
    if len(main) > 1:
        d.add(PolyLine(line, strokeColor=st.NAVY, strokeWidth=1.8))
    for day, v in main:
        d.add(Circle(X(day), Y(v), 3.2, fillColor=st.NAVY, strokeColor=colors.white, strokeWidth=0.8))
        if value_labels:
            d.add(String(X(day), Y(v) + 6.5, fmt_dec(f"{v:.2f}"), fontName=st.FONT_SEMI, fontSize=7, fillColor=st.NAVY, textAnchor="middle"))
    if legend and series:
        x = left
        items = [("IAA banca", "circle", st.NAVY, None), *[(SERIES_NAME.get(k, k), SERIES_STYLE.get(k, (st.MUTED, (3, 2), "circle"))[2], SERIES_STYLE.get(k, (st.MUTED,))[0], k) for k in extra]]
        for text, marker, color, key in items:
            d.add(_marker(marker, x + 4, height - 8, 5.4, color))
            if key:
                d.add(Line(x + 9, height - 8, x + 20, height - 8, strokeColor=color, strokeWidth=0.9, strokeDashArray=list(SERIES_STYLE[key][1])))
            offset = 24 if key else 12
            d.add(String(x + offset, height - 10.5, text, fontName=st.FONT, fontSize=7, fillColor=st.INK))
            x += offset + 6 + 4.4 * len(text)
    return d


def hbar_chart(
    items: Sequence[tuple[str, float | None, str]],
    width: float,
    *,
    row_h: float = 20,
    label_w: float = 170,
    maximum: float = 100.0,
    color: colors.Color = st.BLUE,
) -> Drawing:
    """Barre orizzontali con etichetta a sinistra e valore a destra (i valori mancanti restano 'n.d.')."""
    height = max(row_h * len(items), row_h)
    d = Drawing(width, height)
    bar_x, bar_w = label_w + 8, width - label_w - 70
    for i, (name, value, text) in enumerate(items):
        y = height - (i + 1) * row_h + 4
        d.add(String(0, y + 3, name, fontName=st.FONT_MEDIUM, fontSize=8, fillColor=st.INK))
        d.add(Rect(bar_x, y, bar_w, row_h - 9, fillColor=st.ZEBRA, strokeColor=st.GRID, strokeWidth=0.4))
        if value is not None:
            w = max(bar_w * min(value, maximum) / maximum, 0.8)
            d.add(Rect(bar_x, y, w, row_h - 9, fillColor=color, strokeColor=None, strokeWidth=0))
        d.add(String(bar_x + bar_w + 6, y + 3, text, fontName=st.FONT_SEMI, fontSize=8, fillColor=st.NAVY))
    return d


def outcome_bar(counts: dict[str, int], width: float, height: float = 15) -> Drawing:
    """Barra impilata degli esiti con sigla e numero dentro ogni segmento (se c'è spazio)."""
    d = Drawing(width, height)
    total = sum(counts.values())
    if not total:
        d.add(String(0, 3, ND_TEXT, fontName=st.FONT, fontSize=8, fillColor=st.MUTED))
        return d
    x = 0.0
    for key in ("CONFORME", "NON_CONFORME", "DA_REVISIONARE", "NON_APPLICABILE"):
        n = counts.get(key, 0)
        if not n:
            continue
        symbol, _name, code, fill, ink = st.OUTCOMES[key]
        w = width * n / total
        d.add(Rect(x, 0, w, height, fillColor=fill, strokeColor=colors.white, strokeWidth=0.8))
        label = f"{symbol} {code} {n}"
        if w >= 6 * len(label) * 0.62:
            d.add(String(x + w / 2, height / 2 - 2.6, label, fontName=st.FONT_SEMI, fontSize=7.2, fillColor=ink, textAnchor="middle"))
        elif w >= 11:
            d.add(String(x + w / 2, height / 2 - 2.6, str(n), fontName=st.FONT_SEMI, fontSize=7.2, fillColor=ink, textAnchor="middle"))
        x += w
    d.add(Rect(0, 0, width, height, fillColor=None, strokeColor=st.GRID, strokeWidth=0.5))
    return d


ND_TEXT = "n.d."


def pct_text(value: Any) -> str:
    return fmt_pct(value)
