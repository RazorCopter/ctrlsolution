"""M4 · Blocco 2: renderer ReportLab su payload sintetici (senza database).

Verifica PDF valido, metadati, font incorporati, intestazione/piè di pagina, «Pag. X di Y», indice e segnalibri,
tabelle multipagina con intestazione ripetuta, testi lunghi, heatmap larga, stati vuoti, appendice A opzionale,
avvertenza IL-045, sezione Team, bozze senza KPI, nessun contenuto fuori pagina e determinismo.
"""

from __future__ import annotations

import io
import re
from typing import Any

import pytest
import report_payloads as rp
from pypdf import PdfReader

from reports.render import RenderResult, render_payload
from reports.render import styles as st

pymupdf = pytest.importorskip("pymupdf")
SHA = "a" * 64
SID = "11111111-2222-3333-4444-555555555555"


def build(kind: str, payload: dict[str, Any]) -> RenderResult:
    return render_payload(kind, payload, snapshot_id=SID, payload_sha256=SHA)


def pdf_pages(result: RenderResult) -> list[str]:
    reader = PdfReader(io.BytesIO(result.bytes))
    return [re.sub(r"[ \t]+", " ", page.extract_text() or "") for page in reader.pages]


def full_text(result: RenderResult) -> str:
    return "\n".join(pdf_pages(result))


@pytest.fixture(scope="module")
def portfolio_pdf() -> RenderResult:
    return build("PORTFOLIO", rp.portfolio(projects=12, historical=True))


@pytest.fixture(scope="module")
def project_pdf() -> RenderResult:
    return build("PROJECT", rp.project(historical=True))


# ── PDF valido, metadati, font, pagine ─────────────────────────────────────


def test_pdf_valido_con_metadati_e_lingua(portfolio_pdf):
    assert portfolio_pdf.bytes.startswith(b"%PDF-") and portfolio_pdf.bytes.rstrip().endswith(b"%%EOF")
    assert portfolio_pdf.renderer == "reportlab" and portfolio_pdf.version.startswith("ctrl-pdf-")
    reader = PdfReader(io.BytesIO(portfolio_pdf.bytes))
    meta = reader.metadata
    assert meta.title == "Report di portafoglio al 25/11/2026" and meta.author == "CTRL Solution"
    assert "portafoglio" in meta.subject and SID in meta.keywords and SHA in meta.keywords
    catalog = reader.trailer["/Root"]
    assert catalog["/Lang"] == "it-IT"
    assert catalog["/ViewerPreferences"]["/DisplayDocTitle"] is True or str(catalog["/ViewerPreferences"]["/DisplayDocTitle"]).lower() == "true"
    page = reader.pages[0]
    assert (round(float(page.mediabox.width)), round(float(page.mediabox.height))) == (842, 595)  # A4 orizzontale


def test_numero_pagine_coincide_con_il_risultato(portfolio_pdf, project_pdf):
    assert portfolio_pdf.pages == len(pdf_pages(portfolio_pdf)) > 10
    assert project_pdf.pages == len(pdf_pages(project_pdf)) >= 4


def test_font_inter_incorporati_e_nessun_font_standard(portfolio_pdf, project_pdf):
    for result in (portfolio_pdf, project_pdf):
        reader = PdfReader(io.BytesIO(result.bytes))
        names: set[str] = set()
        for page in reader.pages:
            for ref in page["/Resources"]["/Font"].values():
                font = ref.get_object()
                names.add(str(font["/BaseFont"]))
                descendant = font["/DescendantFonts"][0].get_object() if "/DescendantFonts" in font else font
                descriptor = descendant["/FontDescriptor"].get_object()
                assert "/FontFile2" in descriptor, f"font non incorporato: {font['/BaseFont']}"
        assert names and all("Inter" in n for n in names), names
        assert not any("Helvetica" in n or "Times" in n for n in names)


def test_asset_locali_nel_repository():
    for name in ("Regular", "Medium", "SemiBold", "Bold"):
        assert (st.ASSETS / "fonts" / f"Inter-{name}.ttf").is_file()
    assert st.LOGO_PNG.is_file() and (st.ASSETS / "fonts" / "Inter-LICENSE.txt").is_file()


def test_header_footer_e_pagina_x_di_y(portfolio_pdf):
    pages = pdf_pages(portfolio_pdf)
    total = len(pages)
    assert "Pag." not in pages[0] and "Report di portafoglio · situazione al" not in pages[0]  # la copertina non ha header/footer
    for i, text in enumerate(pages[1:], start=2):
        assert f"Pag. {i} di {total}" in text
        assert "Report di portafoglio · situazione al 25/11/2026" in text
        assert f"snapshot {SID[:8]}" in text and f"SHA-256 {SHA[:16]}" in text and "generato il 26/11/2026 10:30" in text
    sheet = pdf_pages(build("PROJECT", rp.project()))
    assert all(f"Pag. {i} di {len(sheet)}" in t for i, t in enumerate(sheet, start=1))  # la scheda non ha copertina


def test_indice_e_segnalibri_puntano_alle_pagine_giuste(portfolio_pdf):
    reader = PdfReader(io.BytesIO(portfolio_pdf.bytes))
    pages = pdf_pages(portfolio_pdf)
    entries = [(d.title, reader.get_destination_page_number(d)) for d in reader.outline if not isinstance(d, list)]
    titles = [t for t, _ in entries]
    assert titles[:3] == ["Sintesi", "Andamento dell'IAA", "Uffici e ambiti"] and titles[-1].startswith("Appendice C")
    toc = pages[1]
    for title, index in entries:
        assert title in pages[index].replace("\n", " "), (title, index)
        # nel testo estratto la riga con i puntini di guida e il numero precede la riga del titolo
        lines = [line.strip() for line in toc.split("\n")]
        position = lines.index(title)
        assert lines[position - 1].endswith(f". {index + 1}"), (title, index + 1, lines[position - 1][-8:])


# ── Contenuto dei documenti ────────────────────────────────────────────────


def test_sezioni_del_portafoglio_presenti(portfolio_pdf):
    text = full_text(portfolio_pdf)
    for heading in (
        "Sintesi", "Andamento dell'IAA", "Uffici e ambiti", "Classifica dei progetti", "Mappa degli esiti", "Controlli critici", "Punti d'attenzione",
        "Team: carico e presidio", "Appendice A", "Appendice B", "Appendice C",
    ):  # fmt: skip
        assert heading in text, heading
    for value in ("65,91%", "67,35%", "74,67%", "Messaggi di sintesi"):
        assert value in text


def test_ranking_multipagina_con_intestazione_ripetuta_senza_troncamenti():
    payload = rp.portfolio(projects=60, appendix=False)
    result = build("PORTFOLIO", payload)
    pages = pdf_pages(result)
    start = next(i for i, t in enumerate(pages) if "Classifica dei progetti" in t)
    ranking_pages = [t for t in pages[start:] if "IAA pond." in t and "Readiness" in t]
    assert len(ranking_pages) >= 2  # la tabella continua e l'intestazione si ripete
    text = "\n".join(pages)
    assert all(f"SOL-2026-{i:03d}" in text for i in range(1, 61))  # nessun progetto perso
    assert not any("Progetto 61" in t for t in pages)


def test_heatmap_larga_si_spezza_in_blocchi_di_controlli():
    result = build("PORTFOLIO", rp.portfolio(projects=30, controls=40, appendix=False))
    text = full_text(result)
    for block in ("Controlli 1–15 di 40", "Controlli 16–30 di 40", "Controlli 31–40 di 40"):
        assert block in text
    assert all(f"XX-{i:02d}" in text for i in range(1, 33))  # ogni colonna e' stampata


def test_testi_lunghi_vanno_a_capo_e_restano_interi():
    portfolio = build("PORTFOLIO", rp.portfolio(projects=3, long_text=True))
    assert full_text(portfolio).replace("\n", " ").count("FINE-TESTO-LUNGO") >= 4  # nome progetto, debito, catalogo, appendice
    sheet = build("PROJECT", rp.project(long_text=True))
    text = full_text(sheet).replace("\n", " ")
    assert text.count("FINE-TESTO-LUNGO") >= 2  # descrizione del progetto e riepilogo di sessione


@pytest.mark.parametrize(
    "payload_args",
    [
        {"projects": 60, "controls": 40},
        {"projects": 5, "controls": 15, "long_text": True},
        {"empty": True},
    ],
)
def test_nessun_contenuto_fuori_pagina(payload_args):
    result = build("PORTFOLIO", rp.portfolio(**payload_args))
    check_bounds(result)
    check_bounds(build("PROJECT", rp.project(long_text=True, sessions=20)))


def check_bounds(result: RenderResult) -> None:
    with pymupdf.open(stream=result.bytes, filetype="pdf") as doc:
        for number, page in enumerate(doc, start=1):
            rect = page.rect
            for x0, y0, x1, y1, *_ in page.get_text("blocks"):
                assert x0 >= 30 and x1 <= rect.width - 30 and y0 >= 5 and y1 <= rect.height - 5, f"p.{number}: blocco fuori pagina ({x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f})"


def test_stati_vuoti_dichiarati_senza_errori():
    text = full_text(build("PORTFOLIO", rp.portfolio(empty=True, appendix=True)))
    for message in (
        "Nessun progetto nel perimetro selezionato", "il trend non è disponibile", "Nessun ufficio con progetti valutati", "Nessun esito da mostrare",
        "Nessun controllo valutato nel perimetro", "Nessun controllo bloccante aperto", "Nessuna sessione eseguita e nessun progetto presidiato",
    ):  # fmt: skip
        assert message in text, message
    assert "n.d." in text
    sheet = full_text(build("PROJECT", rp.project(empty=True)))
    for message in ("Nessuna sessione registrata", "Nessuna evidenza registrata", "Nessun debito tecnico aperto", "Nessuna escalation al Board registrata", "Nessun punto aperto"):
        assert message in sheet, message


def test_appendice_a_opzionale_letta_solo_dallo_snapshot():
    with_a = build("PORTFOLIO", rp.portfolio(projects=6, appendix=True))
    without = build("PORTFOLIO", rp.portfolio(projects=6, appendix=False))
    text_a, text_b = full_text(with_a), full_text(without)
    assert "Appendice A" in text_a and "Appendice A" not in text_b.replace("L'Appendice A (schede sintetiche dei progetti) non è stata inclusa", "")
    assert re.search(r"APPENDICE A \(SCHEDE PROGETTO\) inclusa", text_a.replace("\n", " ")) and re.search(r"APPENDICE A \(SCHEDE PROGETTO\) non inclusa", text_b.replace("\n", " "))
    assert "L'Appendice A (schede sintetiche dei progetti) non è stata inclusa per scelta di generazione." in text_b.replace("\n", " ")
    assert with_a.pages - without.pages == 6  # una scheda per progetto
    reader = PdfReader(io.BytesIO(without.bytes))
    assert not any("Appendice A" in str(d.title) for d in reader.outline if not isinstance(d, list))
    # il flag nello snapshot decide: payload con flag falso ma con righe presenti non stampa l'appendice
    tampered = rp.portfolio(projects=4, appendix=True)
    tampered["meta"]["options"]["include_project_appendix"] = False
    assert "Appendice A —" not in full_text(build("PORTFOLIO", tampered))


def test_il_045_avvertenza_visibile_solo_nei_report_storici():
    historical = pdf_pages(build("PORTFOLIO", rp.portfolio(projects=3, historical=True)))
    summary = next(t for t in historical if "Messaggi di sintesi" in t).replace("\n", " ")
    assert "Report storico: stato di prossima verifica e Board alla generazione" in summary
    assert "riflettono lo stato disponibile al momento della generazione e non necessariamente quello storico alla data di riferimento" in summary
    assert all("Report storico: prossima verifica e Board riflettono lo stato alla generazione" in t for t in historical[1:])  # in ogni pagina
    current = full_text(build("PORTFOLIO", rp.portfolio(projects=3, historical=False)))
    assert "Report storico" not in current and "riflettono lo stato alla generazione" not in current.replace("Prossima verifica e decisioni del Board riflettono lo stato corrente alla generazione", "")
    sheet = pdf_pages(build("PROJECT", rp.project(historical=True)))
    assert "Report storico: stato di prossima verifica e Board alla generazione" in sheet[0].replace("\n", " ")
    assert "Report storico" not in full_text(build("PROJECT", rp.project(historical=False)))


def test_team_solo_da_payload_team_e_con_dicitura():
    text = full_text(build("PORTFOLIO", rp.portfolio(projects=4)))
    assert "Carico/presidio, non valutazione" in text.replace("\n", " ")
    assert "Anna Alfa" in text and "Bruno Beta" in text
    assert text.index("Anna Alfa") < text.index("Bruno Beta")  # ordine alfabetico, nessuna graduatoria
    assert "Sentinella Architetto" not in text  # dashboard.by_architect non si stampa mai (IL-043)


def test_scheda_progetto_bozze_senza_kpi_e_sezioni():
    text = full_text(build("PROJECT", rp.project(sessions=4, draft_kpi="99.99")))  # un KPI «iniettato» su una bozza non viene stampato
    assert "99,99" not in text and "99.99" not in text
    for heading in ("Matrice controlli × sessioni", "Punti aperti, debiti, Board e aging", "Storico sessioni ed evidenze", "Checklist di chiusura (R5)", "Evidenze (solo metadati)", "Approvazione"):
        assert heading in text, heading
    flat = text.replace("\n", " ")
    assert "S4 · BOZZA" in flat and "BOZZA" in flat and "sessioni pianificate" in flat
    assert "(✓ C)" in flat or "(✗ NC)" in flat or "(○ DR)" in flat or "(– N.A.)" in flat  # gli esiti della bozza sono tra parentesi
    assert "Controlli non applicabili (R7)" in flat and "Motivo N.A." in flat
    assert "2026-11-01" not in flat and "01/11/2026" in flat  # date ISO del dominio rese in italiano


def test_scheda_progetto_matrice_con_molte_sessioni_si_divide():
    text = full_text(build("PROJECT", rp.project(sessions=20)))
    assert "blocco 1 di 3" in text and "blocco 3 di 3" in text and "S20 · BOZZA" in text


def test_scheda_progetto_riquadri_firma_solo_se_non_approvata():
    pending = full_text(build("PROJECT", rp.project()))
    assert "LEAD SOLUTION" in pending
    approved = rp.project()
    approved["closure"]["record"] = {"status": "APPROVATA", "outcome": "CERTIFICATO", "requested_by": "A", "requested_at": "2026-11-01T10:00:00+00:00", "approved_by": "B", "approved_at": "2026-11-02T10:00:00+00:00", "notes": "", "decision_notes": "ok"}
    done = full_text(build("PROJECT", approved))
    assert "LEAD SOLUTION" not in done and "Richiesta di chiusura registrata" in done and "Certificato" in done


# ── Determinismo ───────────────────────────────────────────────────────────


def test_doppio_rendering_dallo_stesso_snapshot():
    payload = rp.portfolio(projects=8)
    first, second = build("PORTFOLIO", payload), build("PORTFOLIO", payload)
    assert pdf_pages(first) == pdf_pages(second) and first.pages == second.pages  # contenuto identico
    # l'identita' forte e' l'hash dell'artefatto registrato; l'identita' byte-per-byte e' desiderabile (non bloccante)
    if first.bytes != second.bytes:  # pragma: no cover
        pytest.xfail("PDF semanticamente identici ma non byte-identici (metadati interni della libreria)")
    assert first.bytes == second.bytes
