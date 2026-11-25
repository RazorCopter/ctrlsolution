"""IL-012: l'Excel è solo bootstrap. Un progetto con modifiche da UI non viene più aggiornato dal re-import.

Il test usa un workbook sintetico (stesso layout dell'Excel reale, Discovery §2.1), quindi non
dipende dal file dei dati reali e gira sempre.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import openpyxl
import pytest

from assessments.models import ControlAssessment, VerificationSession
from catalog.seed import SEED_2026_1
from core import roles
from domain import sessions as sd
from importers.controlli_apply import run_import
from imports.models import ImportAnomaly
from projects.models import Project

pytestmark = pytest.mark.django_db

SHEET = "0. Progetto Sintetico"
SCOPE_LABEL = {
    "ADERENZA": "Aderenza architetturale",
    "DOCUMENTALE": "Documentale",
    "PRESIDIO": "Presidio",
    "RESILIENZA": "Resilienza",
}
OUTCOME_LABEL = {
    "CONFORME": "Conforme",
    "NON_CONFORME": "Non conforme",
    "DA_REVISIONARE": "Da revisionare",
}


def build_workbook(path: Path, *, pm: str, session_date: dt.date, outcomes: dict[str, str] | None = None):
    """Workbook minimo: template + 1 sheet progetto con una sessione eseguita."""
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    template = wb.create_sheet("Controlli Template")
    sheet = wb.create_sheet(SHEET)
    for ws in (template, sheet):
        for item in SEED_2026_1:
            ws.cell(item.sheet_row, 1, item.full_text)
            ws.cell(item.sheet_row, 2, SCOPE_LABEL[item.scope])
            ws.cell(item.sheet_row, 3, item.priority.replace("_", " "))
    sheet.cell(1, 4, "Esito")
    sheet.cell(1, 5, "Data del Controllo & Note")
    sheet.cell(2, 5, session_date)
    sheet.cell(3, 5, "Marco Importato")
    sheet.cell(4, 5, pm)
    sheet.cell(5, 5, "Ufficio Sintetico")
    for item in SEED_2026_1:
        sheet.cell(item.sheet_row, 4, OUTCOME_LABEL[(outcomes or {}).get(item.code, "DA_REVISIONARE")])
    wb.save(path)


@pytest.fixture
def workbook(tmp_path, today):
    path = tmp_path / "controlli.xlsx"
    session_date = today - dt.timedelta(days=10)

    def make(pm: str = "Paola Prova", outcomes: dict[str, str] | None = None) -> Path:
        build_workbook(path, pm=pm, session_date=session_date, outcomes=outcomes)
        return path

    return make


def sheet_info(result) -> dict:
    return next(s for s in result.report["sheets"] if s["sheet"] == SHEET)


def outcomes_of(project: Project) -> dict[str, str]:
    session = VerificationSession.objects.get(project=project, legacy_column__isnull=False)
    return {
        a.project_control.definition.key.code: a.outcome
        for a in session.assessments.select_related("project_control__definition__key")
    }


def test_import_sintetico_crea_il_progetto_non_gestito(workbook, today):
    result = run_import(workbook(), as_of=today)
    project = Project.objects.get(legacy_sheet_name=SHEET)
    assert sheet_info(result)["action"] == "created"
    assert project.managed_in_app is False and project.pm.full_name == "Paola Prova"


def test_reimport_aggiorna_ancora_un_progetto_non_modificato_da_ui(workbook, today):
    run_import(workbook(), as_of=today)
    result = run_import(workbook(pm="Giulia Nuova", outcomes={"AA-01": "CONFORME"}), as_of=today)
    project = Project.objects.get(legacy_sheet_name=SHEET)
    assert sheet_info(result)["action"] == "updated"
    assert project.pm.full_name == "Giulia Nuova" and outcomes_of(project)["AA-01"] == "CONFORME"
    assert not ImportAnomaly.objects.filter(rule="IMP-18").exists()


def test_il012_progetto_modificato_da_ui_non_viene_piu_aggiornato(workbook, today, api_as, users):
    run_import(workbook(), as_of=today)
    project = Project.objects.get(legacy_sheet_name=SHEET)
    assert project.managed_in_app is False

    # modifica da UI (Lead): il progetto passa in gestione all'app
    client = api_as(roles.LEAD_SOLUTION)
    detail = client.get(f"/api/v1/projects/{project.pk}").json()
    done = client.patch(
        f"/api/v1/projects/{project.pk}",
        {"name": "Nome deciso in app", "expected_version": detail["version"]},
        format="json",
    )
    assert done.status_code == 200 and done.json()["managed_in_app"] is True
    project.refresh_from_db()
    assert project.managed_in_app is True and project.name == "Nome deciso in app"
    version_before = project.version
    pm_before, outcomes_before = project.pm_id, outcomes_of(project)

    # lo sheet cambia (PM e un esito diversi): il re-import lo ignora e lo segnala
    result = run_import(workbook(pm="Giulia Nuova", outcomes={"AA-01": "CONFORME"}), as_of=today)

    project.refresh_from_db()
    assert sheet_info(result)["action"] == "ignored_managed_in_app"
    assert result.report["counters"]["projects_managed_in_app_skipped"] == 1
    assert project.name == "Nome deciso in app" and project.pm_id == pm_before
    assert project.version == version_before  # nessuna scrittura sul progetto
    assert outcomes_of(project) == outcomes_before
    anomaly = ImportAnomaly.objects.get(rule="IMP-18")
    assert anomaly.sheet == SHEET and anomaly.severity == "WARNING"
    assert "gestito in app" in anomaly.message and project.code in anomaly.message


def test_il012_stesso_sheet_resta_unchanged_senza_anomalia(workbook, today):
    run_import(workbook(), as_of=today)
    project = Project.objects.get(legacy_sheet_name=SHEET)
    sd.mark_managed(project)
    result = run_import(workbook(), as_of=today)  # file identico
    assert sheet_info(result)["action"] == "unchanged"
    assert not ImportAnomaly.objects.filter(rule="IMP-18").exists()


def test_il012_anche_una_sessione_pianificata_da_ui_blocca_il_reimport(workbook, today, users):
    run_import(workbook(), as_of=today)
    project = Project.objects.get(legacy_sheet_name=SHEET)
    sd.plan_session(project, today + dt.timedelta(days=30), architect=users[roles.SOLUTION_ARCHITECT])
    sessions_before = project.sessions.count()
    assessments_before = ControlAssessment.objects.count()

    result = run_import(workbook(outcomes={"AA-02": "NON_CONFORME"}), as_of=today)

    assert sheet_info(result)["action"] == "ignored_managed_in_app"
    assert project.sessions.count() == sessions_before
    assert ControlAssessment.objects.count() == assessments_before


def test_il012_la_decisione_sull_anomalia_si_riporta_al_reimport_successivo(workbook, today, users):
    run_import(workbook(), as_of=today)
    project = Project.objects.get(legacy_sheet_name=SHEET)
    sd.mark_managed(project)
    run_import(workbook(pm="Giulia Nuova"), as_of=today)
    first = ImportAnomaly.objects.get(rule="IMP-18")
    first.decision = "ACCETTA"
    first.save()
    run_import(workbook(pm="Giulia Nuova"), as_of=today)
    latest = ImportAnomaly.objects.filter(rule="IMP-18").order_by("-created_at").first()
    assert latest.pk != first.pk and latest.decision == "ACCETTA"
