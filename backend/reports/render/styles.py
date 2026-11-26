"""Palette, font Inter (locali, incorporati nel PDF) e stili di paragrafo per i report stampabili.

Tema chiaro pensato per la stampa: il colore e' un rinforzo, mai l'unico veicolo di informazione
(ogni stato ha anche simbolo e testo). Nessuna risorsa remota.
"""

from __future__ import annotations

from pathlib import Path

from reportlab import rl_config
from reportlab.graphics import shapes
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ASSETS = Path(__file__).parent / "assets"
LOGO_PNG = ASSETS / "logo.png"

FONT = "Inter"
FONT_MEDIUM = "Inter-Medium"
FONT_SEMI = "Inter-SemiBold"
FONT_BOLD = "Inter-Bold"

_FILES = {
    FONT: "Inter-Regular.ttf",
    FONT_MEDIUM: "Inter-Medium.ttf",
    FONT_SEMI: "Inter-SemiBold.ttf",
    FONT_BOLD: "Inter-Bold.ttf",
}
_registered = False


def register_fonts() -> None:
    """Registra Inter (idempotente). ReportLab incorpora nel PDF solo i glifi usati (subset TrueType)."""
    global _registered
    if _registered:
        return
    for name, filename in _FILES.items():
        pdfmetrics.registerFont(TTFont(name, str(ASSETS / "fonts" / filename)))
    pdfmetrics.registerFontFamily(FONT, normal=FONT, bold=FONT_BOLD, italic=FONT, boldItalic=FONT_BOLD)
    rl_config.canvas_basefontname = FONT  # font iniziale del canvas: nessun riferimento a Helvetica nel PDF
    shapes.STATE_DEFAULTS["fontName"] = FONT  # idem per i disegni (renderPDF imposta un font di partenza)
    _registered = True


# ── Palette ────────────────────────────────────────────────────────────────

NAVY = colors.HexColor("#0B1A3F")
BLUE = colors.HexColor("#1E3A7A")
CYAN = colors.HexColor("#19E6F0")
INK = colors.HexColor("#17213A")
MUTED = colors.HexColor("#5B6475")
GRID = colors.HexColor("#D5DAE3")
ZEBRA = colors.HexColor("#F4F6FA")
PANEL = colors.HexColor("#EEF2F8")
WHITE = colors.white

OK_FILL, OK_INK = colors.HexColor("#DDF1E5"), colors.HexColor("#14693F")
NC_FILL, NC_INK = colors.HexColor("#F8D7D3"), colors.HexColor("#9B1C1C")
DR_FILL, DR_INK = colors.HexColor("#FBE8C0"), colors.HexColor("#7A4F00")
NA_FILL, NA_INK = colors.HexColor("#E6E9EF"), colors.HexColor("#4B5565")
WARN_FILL, WARN_EDGE = colors.HexColor("#FFF4D6"), colors.HexColor("#C98A00")

# esito -> (simbolo, etichetta lunga, sigla, riempimento, inchiostro)
OUTCOMES = {
    "CONFORME": ("✓", "Conforme", "C", OK_FILL, OK_INK),
    "NON_CONFORME": ("✗", "Non conforme", "NC", NC_FILL, NC_INK),
    "DA_REVISIONARE": ("○", "Da revisionare", "DR", DR_FILL, DR_INK),
    "NON_APPLICABILE": ("–", "Non applicabile", "N.A.", NA_FILL, NA_INK),
}
# readiness -> (simbolo, etichetta, riempimento, inchiostro)
READINESS = {
    "ROSSO": ("▲", "ROSSO", NC_FILL, NC_INK),
    "ARANCIONE": ("◆", "ARANCIONE", DR_FILL, DR_INK),
    "VERDE": ("●", "VERDE", OK_FILL, OK_INK),
}

PAGE_MARGIN_X = 36
PAGE_W, PAGE_H = 841.8898, 595.2756  # A4 landscape (pt)
USABLE_W = PAGE_W - 2 * PAGE_MARGIN_X


def hexs(color: colors.Color) -> str:
    return "#" + color.hexval()[2:]


# ── Stili ──────────────────────────────────────────────────────────────────


def _style(name: str, **kw) -> ParagraphStyle:
    base = {"fontName": FONT, "fontSize": 9, "leading": 12.5, "textColor": INK, "alignment": TA_LEFT}
    base.update(kw)
    return ParagraphStyle(name, **base)


def build_styles() -> dict[str, ParagraphStyle]:
    register_fonts()
    return {
        "body": _style("body"),
        "small": _style("small", fontSize=8, leading=10.5, spaceAfter=3),
        "caption": _style("caption", fontSize=7.5, leading=9.5, textColor=MUTED, spaceBefore=3),
        "h1": _style("h1", fontName=FONT_SEMI, fontSize=19, leading=23, textColor=NAVY, spaceBefore=0, spaceAfter=8, keepWithNext=1),
        "h2": _style("h2", fontName=FONT_SEMI, fontSize=12.5, leading=16, textColor=BLUE, spaceBefore=10, spaceAfter=5, keepWithNext=1),
        "h3": _style("h3", fontName=FONT_SEMI, fontSize=9.5, leading=12.5, textColor=NAVY, spaceBefore=6, spaceAfter=3, keepWithNext=1),
        "lead": _style("lead", fontSize=10, leading=14.5, textColor=MUTED),
        "cell": _style("cell", fontSize=7.6, leading=9.6),
        "cell_r": _style("cell_r", fontSize=7.6, leading=9.6, alignment=TA_RIGHT),
        "cell_c": _style("cell_c", fontSize=7.6, leading=9.6, alignment=TA_CENTER),
        "cell_b": _style("cell_b", fontName=FONT_SEMI, fontSize=7.6, leading=9.6),
        "head": _style("head", fontName=FONT_SEMI, fontSize=7.4, leading=9.2, textColor=WHITE),
        "head_r": _style("head_r", fontName=FONT_SEMI, fontSize=7.4, leading=9.2, textColor=WHITE, alignment=TA_RIGHT),
        "head_c": _style("head_c", fontName=FONT_SEMI, fontSize=7.4, leading=9.2, textColor=WHITE, alignment=TA_CENTER),
        "kpi_label": _style("kpi_label", fontName=FONT_MEDIUM, fontSize=7.2, leading=9, textColor=MUTED),
        "kpi_value": _style("kpi_value", fontName=FONT_BOLD, fontSize=21, leading=25, textColor=NAVY),
        "kpi_value_s": _style("kpi_value_s", fontName=FONT_BOLD, fontSize=17, leading=20, textColor=NAVY),
        "kpi_note": _style("kpi_note", fontSize=7.4, leading=9.4, textColor=MUTED),
        "banner": _style("banner", fontSize=8.4, leading=11.5, textColor=colors.HexColor("#4A3500")),
        "cover_title": _style("cover_title", fontName=FONT_BOLD, fontSize=32, leading=38, textColor=NAVY),
        "cover_sub": _style("cover_sub", fontName=FONT_MEDIUM, fontSize=15, leading=21, textColor=BLUE),
        "toc1": _style("toc1", fontName=FONT_MEDIUM, fontSize=10.5, leading=17, leftIndent=0, textColor=NAVY),
        "toc2": _style("toc2", fontSize=9, leading=14, leftIndent=16, textColor=MUTED),
    }
