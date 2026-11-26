"""M4 · Blocco 2: rendering da snapshot reali del database (nessuna query nel renderer, registrazione del file)."""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import re

import pytest
from pypdf import PdfReader
from test_m4_snapshot import lead, media, portfolio_snapshot, project_snapshot, world  # noqa: F401

from domain import reports
from reports import render as renderer
from reports.models import ReportSnapshot

pytestmark = pytest.mark.django_db


def text_of(data: bytes) -> str:
    return re.sub(r"\s+", " ", "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages))


def test_il_renderer_non_interroga_il_database(portfolio_snapshot, project_snapshot, django_assert_num_queries):  # noqa: F811
    snapshots = [ReportSnapshot.objects.get(pk=s.pk) for s in (portfolio_snapshot, project_snapshot)]
    with django_assert_num_queries(0):
        results = [renderer.render(s) for s in snapshots]
    assert all(r.bytes.startswith(b"%PDF") and r.pages >= 4 for r in results)
    assert results[0].renderer == "reportlab"


def test_portafoglio_da_snapshot_con_valori_del_cruscotto(portfolio_snapshot):  # noqa: F811
    result = renderer.render(portfolio_snapshot)
    text = text_of(result.bytes)
    cards = portfolio_snapshot.payload["dashboard"]["cards"]
    assert f"{cards['iaa_banca']['value'].replace('.', ',')}%" in text  # valore del payload, formattato
    assert "Appendice A" in text and "SOL-2026-003" in text and "Gamma" in text  # progetto senza sessioni nell'appendice
    assert "Report storico" not in text  # generato lo stesso giorno di as_of
    assert "n.d." in text


def test_scheda_progetto_da_snapshot(project_snapshot, today):  # noqa: F811
    text = text_of(renderer.render(project_snapshot).bytes)
    for expected in ("SOL-2026-001 · Alfa", "S3 · BOZZA", "Δ", "#900", "Scaduto", "In attesa", "Verbale di verifica", "Owner Debito", "76,92%", "84,62%"):
        assert expected in text, expected
    assert "Report storico" not in text
    old = reports.create_project_snapshot(project_snapshot.project, as_of=today - dt.timedelta(days=30))
    assert old.payload["meta"]["historical"] is True
    assert "Report storico" in text_of(renderer.render(old).bytes)  # IL-045 nella scheda di un as_of passato


def test_registrazione_dei_file_hash_e_rerender_non_sovrascrive(media, portfolio_snapshot, lead):  # noqa: F811
    first = renderer.render(portfolio_snapshot)
    stored = reports.store_report_file(portfolio_snapshot, first.bytes, pages=first.pages, renderer=first.renderer, renderer_version=first.version, user=lead)
    second = renderer.render(portfolio_snapshot)
    again = reports.store_report_file(portfolio_snapshot, second.bytes, pages=second.pages, renderer=second.renderer, renderer_version=second.version, user=lead)
    assert stored.pk != again.pk and portfolio_snapshot.files.count() == 2
    assert stored.sha256 == hashlib.sha256(first.bytes).hexdigest() and stored.pages == first.pages == len(PdfReader(io.BytesIO(first.bytes)).pages)
    assert reports.verify_report_file(stored) and reports.verify_report_file(again)
    assert text_of(first.bytes) == text_of(second.bytes)  # stesso snapshot, stesso contenuto
    assert ReportSnapshot.objects.get(pk=portfolio_snapshot.pk).is_intact()  # il rendering non tocca lo snapshot
