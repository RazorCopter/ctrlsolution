"""M4 · Blocco 2: riconciliazione numerica del PDF con i valori di riferimento M3 sul dataset Excel reale (25/11/2026).

I numeri cercati nel testo del PDF sono quelli approvati in M3/M4-B1; il renderer li legge dallo snapshot,
quindi un valore diverso significherebbe un errore di rendering (non di calcolo).
"""

from __future__ import annotations

import datetime as dt
import io
import re

import pytest
from pypdf import PdfReader

from domain import reports
from projects.models import Project
from reports import render as renderer

D = dt.date
pytestmark = [pytest.mark.django_db, pytest.mark.xlsx]


def flat(data: bytes) -> str:
    pages = [re.sub(r"[ \t]+", " ", p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages]
    return re.sub(r"\s+", " ", "\n".join(pages))


@pytest.fixture
def portfolio(imported, as_of):
    snapshot = reports.create_portfolio_snapshot(as_of=as_of, date_from=D(2026, 1, 1))
    result = renderer.render(snapshot)
    return snapshot, result, flat(result.bytes)


def sheet(part: str, as_of: dt.date):
    project = Project.objects.get(legacy_sheet_name__icontains=part)
    snapshot = reports.create_project_snapshot(project, as_of=as_of, date_from=D(2026, 1, 1))
    result = renderer.render(snapshot)
    return project, result, flat(result.bytes)


def test_portafoglio_valori_di_riferimento_nel_testo_del_pdf(portfolio):
    snapshot, result, text = portfolio
    assert result.pages == len(PdfReader(io.BytesIO(result.bytes)).pages) and result.pages >= 25
    assert "IAA banca 65,91%" in text and "ponderato 67,35%" in text and "pooled 56,21%" in text and "COMPLETEZZA VALUTAZIONE 74,67%" in text
    for office, value in {"Data & BI": "76,13%", "Gestione Canali": "72,62%", "Canali Diretti IT": "66,67%", "Rete di Vendita IT": "53,33%"}.items():
        assert re.search(rf"{re.escape(office)} \d+ {value}", text), office  # riga della tabella uffici: nome, progetti, IAA
    assert "33 controlli bloccanti aperti (2 non conformi + 31 da revisionare) su 9 progetti" in text
    assert re.search(r"DOC-01 Completamento TE210 Documentale Non bloccante 11/12 91,67%", text)
    assert re.search(r"DOC-02 Completamento TF100 Documentale Non bloccante 10/12 83,33%", text)
    assert "media 86,2 giorni, mediana 68,0 giorni" in text and "14 episodi (12 aperti, 2 chiusi)" in text
    assert "COPERTURA VERIFICHE 93,3%" in text and "14/15 progetti attivi" in text and "12 senza prossima verifica" in text
    assert "15/15 progetti senza go-live pianificato" in text and "0 progetti in stato ROSSO, 15 ARANCIONE, 0 VERDE" in text
    for day, projects, value in (("31/05/2026", 2, "66,67%"), ("30/09/2026", 5, "64,00%"), ("31/10/2026", 9, "64,09%"), ("25/11/2026", 15, "65,91%")):
        assert f"{day} {projects} {value}" in text, day  # trend as-of di M3
    assert "Report storico: stato di prossima verifica e Board alla generazione" in text  # IL-045: as_of 25/11 < generazione
    assert "Carico/presidio, non valutazione" in text and "Fabio Borsotti 14" in text
    assert "#306234" in text and "Appendice A" in text and snapshot.payload["meta"]["options"]["include_project_appendix"] is True


def test_portafoglio_ogni_progetto_nelle_appendici_e_nel_ranking(portfolio):
    snapshot, _, text = portfolio
    for row in snapshot.payload["dashboard"]["ranking"]:
        assert row["code"] in text and row["name"] in text
    assert text.count("Una scheda per progetto (15)") == 1


def test_scheda_profittability(imported, as_of):
    _, result, text = sheet("Profittability", as_of)
    assert "SOL-2026-002 · BCBS239 Profittability" in text and result.pages == len(PdfReader(io.BytesIO(result.bytes)).pages)
    assert "IAA 78,57%" in text and "IAA PONDERATO 81,82%" in text and "COMPLETEZZA VALUTAZIONE 80,00%" in text
    assert re.search(r"IAA 66,67% 78,57% 78,57% —", text)  # IAA delle tre sessioni eseguite e «—» per la bozza S4
    assert "S4 · BOZZA" in text and "21/12/2026 (prev.)" in text
    assert text.count("O DR Δ") + text.count("○ DR Δ") >= 2  # 4 esiti cambiati in S2
    assert "#306234" in text and "◆ Senza scadenza" in text and "68 gg" in text
    assert "Nessuna evidenza registrata" in text and "Nessuna escalation al Board registrata" in text


def test_scheda_target_market(imported, as_of):
    _, _, text = sheet("TARGET MARKET", as_of)
    assert "SOL-2026-008 · TARGET MARKET" in text and "IAA 6,67%" in text and "COMPLETEZZA VALUTAZIONE 6,67%" in text
    assert "BLOCCANTI APERTI 8" in text and "✗ 0 NC + ○ 8 DR" in text.replace("×", "✗")  # nessun NC: solo da revisionare
    assert text.count("Da revisionare") >= 14  # i 14 punti aperti sono tutti stampati


def test_scheda_bonifici(imported, as_of):
    _, _, text = sheet("Bonifici", as_of)
    assert "SOL-2026-007 · Adeguamenti bonifici" in text
    assert all(f"S{n}" in text for n in range(1, 7)) and not re.search(r"S\d+ · BOZZA", text)  # 6 sessioni eseguite, nessuna bozza
    assert text.count("66,67%") >= 8 and "198 gg" in text
    assert "– N.A." in text and "× NC" in text.replace("✗", "×")


def test_scheda_segnaletico(imported, as_of):
    _, _, text = sheet("Segnaletico", as_of)
    assert "SOL-2026-006 · BCBS239 Segnaletico" in text and "IAA 90,00%" in text
    assert "70,00%" in text and re.search(r"PRE-02 Gestione operativa con IT Service Operations Bloccante", text)
    assert "9 gg" in text and "BLOCCANTI APERTI 1" in text
    assert "Manca evidenza della condivisione" in text  # nota del punto aperto, intera
