"""Gate M1 - indice IAA calcolato sul DB dopo l'import (Discovery §4, §5.4, R1)."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

import pytest

from assessments.models import VerificationSession
from domain.kpi import (
    evaluation_completeness,
    iaa_by_office,
    last_executed_session,
    pct,
    portfolio_iaa,
    project_iaa,
    session_iaa,
)
from projects.models import Project

pytestmark = [pytest.mark.xlsx, pytest.mark.django_db]

# Test di accettazione §4.1: foglio -> (conformi, controlli - NA, IAA %)
ACCEPTANCE = {
    "0. BCBS239 Risk": (12, 14, "85.71"),
    "1. BCBS239 Profittability": (11, 14, "78.57"),
    "5. BCBS239 Segnaletico": (9, 10, "90.00"),
    "13.Mig. Syb ASE - SUCCESSIONI": (11, 14, "78.57"),
    "10.PAF(Piano Accumulo Familiare": (2, 2, "100.00"),
}


@pytest.mark.parametrize("sheet", ACCEPTANCE)
def test_iaa_progetto_cinque_casi(imported, as_of, sheet):
    conformi, denominatore, atteso = ACCEPTANCE[sheet]
    project = Project.objects.get(legacy_sheet_name=sheet)
    session = last_executed_session(project, as_of)
    ratio = session_iaa(session)
    assert ratio == Decimal(conformi) / Decimal(denominatore)
    assert str(pct(project_iaa(project, as_of))) == atteso


def test_iaa_banca_6591(imported, as_of):
    projects = list(Project.objects.all())
    assert len(projects) == 15
    assert pct(portfolio_iaa(projects, as_of)) == Decimal("65.91")


def test_iaa_per_ufficio_come_power_bi(imported, as_of):
    by_office = {k: pct(v) for k, v in iaa_by_office(Project.objects.all(), as_of).items()}
    assert by_office == {
        "Data & BI": Decimal("76.13"),
        "Gestione Canali": Decimal("72.62"),
        "Canali Diretti IT": Decimal("66.67"),
        "Rete di Vendita IT": Decimal("53.33"),
    }
    # N° progetti per ufficio come nel PDF (1 / 6 / 2 / 6 = 15)
    counts = {}
    for project in Project.objects.select_related("change_office"):
        counts[project.change_office.name] = counts.get(project.change_office.name, 0) + 1
    assert counts == {
        "Canali Diretti IT": 1,
        "Data & BI": 6,
        "Gestione Canali": 2,
        "Rete di Vendita IT": 6,
    }


def test_sessioni_future_non_contano_r1(imported, as_of):
    """Profittability: la S4 (21/12) è PIANIFICATA, l'ultima eseguita è la S3 del 24/11."""
    project = Project.objects.get(legacy_sheet_name="1. BCBS239 Profittability")
    last = last_executed_session(project, as_of)
    assert last.executed_date == dt.date(2026, 11, 24)
    executed = project.sessions.filter(status=VerificationSession.Status.ESEGUITA).count()
    assert executed == 3  # ricicli: 4 -> 3
    planned = project.sessions.get(status=VerificationSession.Status.PIANIFICATA)
    assert planned.planned_date == dt.date(2026, 12, 21) and planned.executed_date is None
    # Doppio CR e OpRisk: l'IAA resta quello della S1
    for sheet, atteso in (("3. Gestione Doppio CR", "73.33"), ("4. BCBS239 Operational Risk", "62.50")):
        p = Project.objects.get(legacy_sheet_name=sheet)
        assert last_executed_session(p, as_of).seq == 1
        assert str(pct(project_iaa(p, as_of))) == atteso


def test_iaa_as_of_nel_passato(imported):
    """L'indice rispetta la data: al 30/09 solo le sessioni già eseguite."""
    p = Project.objects.get(legacy_sheet_name="2. Motore Credito")
    assert last_executed_session(p, dt.date(2026, 9, 30)).executed_date == dt.date(2026, 9, 9)
    assert last_executed_session(p, dt.date(2026, 9, 1)) is None
    assert project_iaa(p, dt.date(2026, 9, 1)) is None


def test_completezza_valutazione_q4(imported, as_of):
    """Progetti 14/15 «Da revisionare»: IAA 6,67% invariato + KPI completezza 1/15."""
    p = Project.objects.get(legacy_sheet_name="7. TARGET MARKET")
    assert pct(project_iaa(p, as_of)) == Decimal("6.67")
    assert pct(evaluation_completeness(last_executed_session(p, as_of))) == Decimal("6.67")
    ok = Project.objects.get(legacy_sheet_name="5. BCBS239 Segnaletico")
    assert evaluation_completeness(last_executed_session(ok, as_of)) > Decimal("0.9")
