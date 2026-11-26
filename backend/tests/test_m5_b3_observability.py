"""M5 B3 · observability: `manage.py status_report` (non distruttivo) e logging del rendering PDF."""

from __future__ import annotations

import json
from io import StringIO

import pytest
from django.core.management import call_command

pytestmark = pytest.mark.django_db


def test_status_report_non_distruttivo_e_json_valido(project):
    out = StringIO()
    call_command("status_report", "--json", stdout=out)
    body = json.loads(out.getvalue())
    assert body["database"]["ok"] is True
    assert body["migrations"]["up_to_date"] is True
    assert body["media_root"]["path_exists"] is True
    assert body["reports_total_count"] == 0
    assert body["reports_failed_count"] == 0
    # Non distruttivo: il progetto creato dalla fixture resta intatto dopo l'esecuzione.
    project.refresh_from_db()


def test_status_report_testo_segnala_nominale(project):
    out = StringIO()
    call_command("status_report", stdout=out)
    text = out.getvalue()
    assert "Database: OK" in text
    assert "nominale" in text.lower()


def test_status_report_segnala_backup_non_verificabile_senza_backup_dir(monkeypatch):
    monkeypatch.delenv("BACKUP_DIR", raising=False)
    out = StringIO()
    call_command("status_report", "--json", stdout=out)
    body = json.loads(out.getvalue())
    assert body["last_backup"]["backup_id"] is None


def test_rendering_report_logga_durata_senza_rompere_il_flusso(caplog, project, today):
    """Il logging applicativo (performance) non deve mai interrompere il rendering né
    confondersi con l'audit utente (AdminAuditEvent, già testato altrove)."""
    import datetime as dt
    import logging

    from domain import reports as reports_domain

    snapshot = reports_domain.create_project_snapshot(
        project, as_of=today, date_from=today - dt.timedelta(days=90)
    )
    with caplog.at_level(logging.INFO, logger="reports.render"):
        report_file = reports_domain.render_snapshot(snapshot)
    assert report_file.status in {"READY", "FAILED"}
    messages = [r.message for r in caplog.records if r.name == "reports.render"]
    assert any("report.render" in m for m in messages)
