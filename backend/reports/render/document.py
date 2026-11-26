"""Documento PDF: pagina A4 orizzontale, intestazione/piè di pagina, "Pag. X di Y", indice, segnalibri, metadati.

Il rendering è deterministico a parità di snapshot (`invariant=1`: niente data di creazione, id e ordinamenti
stabili); l'identità forte del documento resta comunque l'hash dell'artefatto registrato in `ReportFile`.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Any

from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate
from reportlab.platypus.doctemplate import IndexingFlowable
from reportlab.platypus.tableofcontents import TableOfContents, defaultTableStyle

from reports.render import styles as st
from reports.render.components import Heading, fmt_datetime, ts

TOP, BOTTOM = 58.0, 50.0
LANG = "it-IT"


@dataclass
class RenderContext:
    """Tutto ciò che serve al layout, ricavato dal solo snapshot."""

    kind: str
    snapshot_id: str
    payload_sha256: str
    payload: dict[str, Any]
    styles: dict[str, Any]
    header_title: str
    title: str
    subject: str
    keywords: list[str] = field(default_factory=list)

    @property
    def meta(self) -> dict[str, Any]:
        return self.payload["meta"]


class PageCountSettler(IndexingFlowable):
    """Fa ripetere la costruzione finche' il totale delle pagine stampato nel piè di pagina coincide con quello reale.

    Si usa il meccanismo multi-passata di ReportLab (gia' necessario per l'indice): niente canvas «differito»,
    che romperebbe segnalibri e collegamenti.
    """

    def __init__(self, doc: ReportDocTemplate) -> None:
        super().__init__()
        self.doc = doc
        self._ok = False

    def wrap(self, availWidth: float, availHeight: float) -> tuple[float, float]:
        return (0, 0)

    def draw(self) -> None:
        return None

    def isSatisfied(self) -> bool:
        return self._ok

    def beforeBuild(self) -> None:
        self._ok = False

    def afterBuild(self) -> None:
        self._ok = self.doc.footer_total == self.doc.page
        self.doc.footer_total = self.doc.page


class ReportDocTemplate(BaseDocTemplate):
    def __init__(self, buffer: io.BytesIO, ctx: RenderContext) -> None:
        super().__init__(
            buffer, pagesize=(st.PAGE_W, st.PAGE_H), leftMargin=st.PAGE_MARGIN_X, rightMargin=st.PAGE_MARGIN_X,
            topMargin=TOP, bottomMargin=BOTTOM, title=ctx.title, author="CTRL Solution", subject=ctx.subject,
            creator="CTRL Solution - report PDF", producer="ReportLab", keywords=ctx.keywords, lang=LANG, invariant=1,
            displayDocTitle=True, pageCompression=1, initialFontName=st.FONT, initialFontSize=9, initialLeading=12,
        )
        self.ctx = ctx
        body = Frame(st.PAGE_MARGIN_X, BOTTOM, st.USABLE_W, st.PAGE_H - TOP - BOTTOM, id="body", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        cover = Frame(86, 60, st.PAGE_W - 86 - 56, st.PAGE_H - 60 - 54, id="cover", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        templates = [
            PageTemplate(id="cover", frames=[cover], onPage=self._draw_cover),
            PageTemplate(id="body", frames=[body], onPage=self._draw_page),
        ]
        # il primo template è quello della prima pagina: il portafoglio apre con la copertina, la scheda senza
        self.addPageTemplates(templates if ctx.kind == "PORTFOLIO" else templates[::-1])
        self._heading_seq = 0
        self.footer_total = 0  # totale pagine stampato nel piè di pagina (aggiornato dal PageCountSettler)

    # ── pagine ─────────────────────────────────────────────────────────────

    def _draw_cover(self, canv: Canvas, doc: Any) -> None:
        canv.saveState()
        canv.setFillColor(st.NAVY)
        canv.rect(0, 0, 38, st.PAGE_H, stroke=0, fill=1)
        canv.setFillColor(st.CYAN)
        canv.rect(38, 0, 4, st.PAGE_H, stroke=0, fill=1)
        logo = ImageReader(str(st.LOGO_PNG))
        w, h = logo.getSize()
        height = 34.0
        canv.drawImage(logo, 86, st.PAGE_H - 54 - height, width=height * w / h, height=height, mask="auto")
        canv.restoreState()

    def _draw_page(self, canv: Canvas, doc: Any) -> None:
        ctx, meta = self.ctx, self.ctx.meta
        canv.saveState()
        logo = ImageReader(str(st.LOGO_PNG))
        w, h = logo.getSize()
        height = 15.0
        canv.drawImage(logo, st.PAGE_MARGIN_X, st.PAGE_H - 30, width=height * w / h, height=height, mask="auto")
        canv.setFont(st.FONT_MEDIUM, 8)
        canv.setFillColor(st.MUTED)
        canv.drawRightString(st.PAGE_W - st.PAGE_MARGIN_X, st.PAGE_H - 26, ctx.header_title)
        canv.setStrokeColor(st.CYAN)
        canv.setLineWidth(1.2)
        canv.line(st.PAGE_MARGIN_X, st.PAGE_H - 38, st.PAGE_W - st.PAGE_MARGIN_X, st.PAGE_H - 38)
        canv.setStrokeColor(st.GRID)
        canv.setLineWidth(0.5)
        canv.line(st.PAGE_MARGIN_X, 34, st.PAGE_W - st.PAGE_MARGIN_X, 34)
        canv.setFont(st.FONT, 7.2)
        canv.setFillColor(st.MUTED)
        canv.drawRightString(st.PAGE_W - st.PAGE_MARGIN_X, 22, f"Pag. {doc.page} di {self.footer_total}")
        canv.drawString(
            st.PAGE_MARGIN_X, 22,
            f"Controlli Solution · generato il {fmt_datetime(meta['generated_at'])} · snapshot {ctx.snapshot_id[:8]} · SHA-256 {ctx.payload_sha256[:16]}…",
        )
        if meta.get("historical"):
            canv.setFont(st.FONT_SEMI, 7.2)
            canv.setFillColor(st.DR_INK)
            canv.drawString(
                st.PAGE_MARGIN_X, 11,
                "◆ Report storico: prossima verifica e Board riflettono lo stato alla generazione, non quello alla data di riferimento.",
            )
        canv.restoreState()

    # ── indice e segnalibri ────────────────────────────────────────────────

    def beforeDocument(self) -> None:
        self._heading_seq = 0

    def afterFlowable(self, flowable: Any) -> None:
        if not isinstance(flowable, Heading):
            return
        self._heading_seq += 1
        key = f"sec{self._heading_seq}"
        self.canv.bookmarkPage(key)
        if flowable.in_outline:
            self.canv.addOutlineEntry(flowable.toc_text, key, flowable.toc_level, 0)
        if flowable.in_toc:
            self.notify("TOCEntry", (flowable.toc_level, flowable.toc_text, self.page, key))


def make_toc(styles: dict[str, Any]) -> TableOfContents:
    toc = TableOfContents()
    toc.levelStyles = [styles["toc1"], styles["toc2"]]
    toc.dotsMinLevel = 0
    toc.rightColumnWidth = 40
    toc.tableStyle = ts(defaultTableStyle.getCommands())  # stesso stile di base ma con Inter (niente Helvetica)
    return toc


def build_pdf(ctx: RenderContext, story: list[Any]) -> tuple[bytes, int]:
    """Costruisce il PDF (piu' passate: indice e totale pagine) e restituisce (byte, pagine)."""
    st.register_fonts()
    buffer = io.BytesIO()
    doc = ReportDocTemplate(buffer, ctx)
    doc.multiBuild([*story, PageCountSettler(doc)], maxPasses=8)
    return buffer.getvalue(), doc.page
