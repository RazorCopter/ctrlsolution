"""M2b · export Excel del singolo progetto e del portafoglio."""

from __future__ import annotations

import datetime as dt
from io import BytesIO

import pytest
from openpyxl import load_workbook

from assessments.models import Outcome
from core import roles
from core.models import AdminAuditEvent
from domain import census, closure, governance
from domain import sessions as sd

pytestmark = pytest.mark.django_db
D = dt.timedelta
API = "/api/v1/projects"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def workbook(response):
    assert response.status_code == 200, response.content
    assert response["Content-Type"] == XLSX and "attachment" in response["Content-Disposition"]
    return load_workbook(BytesIO(response.content))


def rows(session):
    return {
        a.project_control.definition.key.code: a
        for a in session.assessments.select_related("project_control__definition__key")
    }


@pytest.fixture
def worked(project, today, registry):
    """Progetto con una sessione eseguita (AA-02 NC con Board, DOC-01 NC con debito) e una pianificata."""
    first = project.sessions.get(seq=1)
    items = [
        {"id": a.pk, "outcome": Outcome.CONFORME, "note": "ok"}
        for c, a in rows(first).items()
        if a.outcome != Outcome.NON_APPLICABILE
    ]
    sd.save_assessments(first, items)
    sd.save_assessments(
        first,
        [
            {"id": rows(first)["AA-02"].pk, "outcome": Outcome.NON_CONFORME, "note": "=HYPERLINK(\"http://evil\",\"x\")"},
            {"id": rows(first)["DOC-01"].pk, "outcome": Outcome.NON_CONFORME, "note": "TE210 mancanti"},
        ],
    )
    governance.escalate(rows(first)["AA-02"])
    a = rows(first)["DOC-01"]
    governance.create_debt(
        project, a.project_control.definition.key, owner=registry["pm"], due_date=today + D(days=50),
        external_id="#555", assessment=a,
    )  # fmt: skip
    _, upcoming = sd.execute_session(
        first, executed_date=today, next_verification_date=today + D(days=30), on=today
    )
    sd.save_assessments(upcoming, [{"id": rows(upcoming)["AA-02"].pk, "outcome": Outcome.CONFORME}])
    return project


def test_export_progetto_fogli_e_contenuto(api_as, worked, today):
    wb = workbook(api_as(roles.MONITORAGGIO).get(f"{API}/{worked.pk}/export"))
    assert wb.sheetnames == ["Progetto", "Matrice", "Sessioni", "Esiti", "Debiti", "Board", "Evidenze"]

    info = {r[0].value: r[1].value for r in wb["Progetto"].iter_rows(min_row=1, max_row=24)}
    assert info["Codice"] == worked.code and info["Stato"] == "Attivo" and info["Gestito in app"] == "Sì"
    assert info["Ufficio Change"] == "Ufficio Prova" and info["Project Manager"] == "Paola Prova"
    assert info["Sessioni eseguite"] == 1 and info["Stato prossima verifica"] == "OK"
    assert isinstance(info["Prossima verifica"], dt.datetime) and info["Prossima verifica"].date() == today + D(days=30)
    assert float(info["IAA ultima sessione (%)"]) == pytest.approx(11 / 13 * 100, abs=0.01)

    matrix = wb["Matrice"]
    header = [c.value for c in matrix[1]]
    assert header[:5] == ["Codice", "Controllo", "Ambito", "Priorità", "Applicabile"]
    assert header[5].startswith("#1 ·") and "Eseguita" in header[5] and "Pianificata" in header[6]
    by_code = {r[0].value: r for r in matrix.iter_rows(min_row=2, max_row=16)}
    assert by_code["AA-02"][5].value == "✕ Non conforme"  # esito col simbolo, non solo il colore
    assert by_code["AA-02"][6].value.startswith("✓ Conforme") and by_code["AA-02"][6].value.endswith("●")  # cambiato
    assert by_code["AA-01"][5].value == "✓ Conforme"
    assert by_code["RES-01"][4].value.startswith("No — Nessun nuovo carico")
    assert by_code["AA-02"][5].fill.fgColor.rgb.endswith("FFC7CE")
    assert by_code["AA-02"][5].comment is not None  # la nota è nel commento

    sessions = wb["Sessioni"]
    assert [c.value for c in sessions[2]][:2] == [1, "Eseguita"] and [c.value for c in sessions[3]][:2] == [2, "Pianificata"]
    assert wb["Debiti"]["A2"].value == "#555" and wb["Debiti"]["D2"].value == "Paola Prova"
    assert wb["Board"]["A2"].value == "AA-02" and wb["Board"]["B2"].value == "In attesa"
    assert wb["Esiti"].max_row == 1 + 2 * 15
    assert wb["Esiti"].freeze_panes == "A2" and wb["Esiti"].auto_filter.ref


def test_export_progetto_non_esegue_formule(api_as, worked):
    wb = workbook(api_as(roles.MONITORAGGIO).get(f"{API}/{worked.pk}/export"))
    cells = [c for row in wb["Esiti"].iter_rows(min_row=2) for c in row if isinstance(c.value, str) and c.value.startswith("=")]
    assert cells and all(c.data_type == "s" for c in cells)  # il testo utente resta testo


def test_export_progetto_chiuso_ha_il_foglio_chiusura(api_as, project, today, users):
    first = project.sessions.get(seq=1)
    sd.save_assessments(
        first,
        [{"id": a.pk, "outcome": Outcome.CONFORME, "note": "ok"} for a in rows(first).values() if a.outcome != Outcome.NON_APPLICABILE],
    )
    sd.execute_session(first, executed_date=today, next_verification_date=today + D(days=30), on=today)
    closure.request_closure(project, users[roles.SOLUTION_ARCHITECT], notes="pronti")
    closure.approve_closure(project, users[roles.LEAD_SOLUTION], notes="ok")
    wb = workbook(api_as(roles.LEAD_SOLUTION).get(f"{API}/{project.pk}/export"))
    assert "Chiusura" in wb.sheetnames
    sheet = wb["Chiusura"]
    assert sheet["B1"].value == "Certificato — Approvata" and "u_solution_architect" in sheet["B2"].value
    assert sheet["A7"].value and sheet["B7"].value in ("Sì", "No")


def test_export_portafoglio_con_filtri(api_as, worked, census_data, today, registry):
    other = census.create_project(census_data(name="Altro progetto"))
    sd.change_project_status(other, "SOSPESO")
    other.save()
    client = api_as(roles.MONITORAGGIO)
    wb = workbook(client.get(f"{API}/export"))
    assert wb.sheetnames == ["Portafoglio", "Heatmap", "Debiti", "Board", "Scadenzario"]
    sheet = wb["Portafoglio"]
    assert [r[0].value for r in sheet.iter_rows(min_row=2)] == [worked.code, other.code]
    first = {c.value: c.column for c in sheet[1]}
    row = [c.value for c in sheet[2]]
    assert row[first["Ricicli"] - 1] == 1 and row[first["Non conformi"] - 1] == 2
    assert row[first["Stato prossima"] - 1] == "OK"

    heat = wb["Heatmap"]
    assert [c.value for c in heat[1]][:5] == ["Codice", "Controllo", "Priorità", worked.code, other.code]
    aa02 = next(r for r in heat.iter_rows(min_row=2) if r[0].value == "AA-02")
    assert aa02[3].value == "✕ Non conforme" and aa02[4].value is None  # l'altro progetto non ha sessioni eseguite
    assert wb["Debiti"]["B2"].value == "#555" and wb["Board"]["B2"].value == "AA-02"
    assert [c.value for c in wb["Scadenzario"][2]][1:3] == [worked.code, "DOC-01"]

    filtered = workbook(client.get(f"{API}/export?status=SOSPESO"))
    assert [r[0].value for r in filtered["Portafoglio"].iter_rows(min_row=2)] == [other.code]


def test_export_permessi_e_audit(api_as, worked, client):
    assert client.get(f"{API}/export").status_code in (401, 403)  # anonimo
    for role in roles.ALL_ROLES:  # `exports.run` è di tutti i ruoli applicativi
        assert api_as(role).get(f"{API}/{worked.pk}/export").status_code == 200
    assert AdminAuditEvent.objects.filter(action="export.run").count() == len(roles.ALL_ROLES)
    event = AdminAuditEvent.objects.filter(action="export.run").first()
    assert event.details["file"].endswith(".xlsx") and event.details["bytes"] > 1000


def test_export_vuoto_non_si_rompe(api_as):
    wb = workbook(api_as(roles.LEAD_SOLUTION).get(f"{API}/export"))
    assert wb["Portafoglio"].max_row == 1 and wb["Heatmap"].max_row == 1
