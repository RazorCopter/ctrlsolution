"""M2b · blocco A: IL-022 (evidenze su sessioni eseguite), IL-023 (applicabilità dal progetto),
IL-024 (pianificazione massiva delle verifiche)."""

from __future__ import annotations

import datetime as dt

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from assessments.models import ControlAssessment, Evidence, Outcome, VerificationSession
from catalog.models import ControlDefinition
from core import roles
from core.exceptions import RuleViolation
from core.models import AdminAuditEvent
from domain import census, governance
from domain import sessions as sd
from projects.models import Project

pytestmark = pytest.mark.django_db
D = dt.timedelta
API = "/api/v1"


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"


def by_code(session):
    return {
        a.project_control.definition.key.code: a
        for a in session.assessments.select_related("project_control__definition__key")
    }


def definition(code):
    return ControlDefinition.objects.get(key__code=code, catalog_version__code="2026.1")


# ── IL-022 ─────────────────────────────────────────────────────────────────


@pytest.fixture
def executed(project, today):
    """Prima sessione eseguita (tutto Da revisionare tranne i NA) + evidenza su PRE-01."""
    first = project.sessions.get(seq=1)
    done, upcoming = sd.execute_session(
        first, executed_date=today, next_verification_date=today + D(days=30), on=today
    )
    return project, done, upcoming


def test_il022_evidenza_si_aggiunge_su_sessione_eseguita(api_as, executed):
    _, done, _ = executed
    target = by_code(done)["PRE-01"]
    owner = api_as(roles.SOLUTION_ARCHITECT)
    response = owner.post(
        f"{API}/assessments/{target.pk}/evidences",
        {"title": "Mail ITSO tardiva", "url": "https://example.org/mail"},
        format="json",
    )
    assert response.status_code == 201
    file = owner.post(
        f"{API}/assessments/{target.pk}/evidences",
        {"title": "Verbale", "file": SimpleUploadedFile("v.pdf", b"%PDF")},
        format="multipart",
    )
    assert file.status_code == 201 and done.status == "ESEGUITA"
    # l'esito, invece, resta immutabile: la correzione è una nuova sessione
    locked = owner.post(
        f"{API}/sessions/{done.pk}/save",
        {"items": [{"id": str(target.pk), "outcome": "CONFORME"}]},
        format="json",
    )
    assert locked.status_code == 400


def test_il022_rimozione_su_sessione_eseguita_solo_lead_con_motivo_e_audit(api_as, executed):
    _, done, _ = executed
    target = by_code(done)["PRE-01"]
    owner = api_as(roles.SOLUTION_ARCHITECT)
    evidence = owner.post(
        f"{API}/assessments/{target.pk}/evidences",
        {"title": "Mail", "url": "https://example.org/mail"},
        format="json",
    ).json()
    url = f"{API}/evidences/{evidence['id']}"
    # l'owner non può togliere un'evidenza da una sessione eseguita (imposto lato backend)
    assert owner.delete(url, {"reason": "errore di caricamento"}, format="json").status_code == 403
    assert Evidence.objects.filter(pk=evidence["id"]).exists()
    lead = api_as(roles.LEAD_SOLUTION)
    assert lead.delete(url).status_code == 400  # manca il motivo
    assert lead.delete(url, {"reason": "ok"}, format="json").status_code == 400  # troppo corto
    assert api_as(roles.MONITORAGGIO).delete(url, {"reason": "motivo valido"}, format="json").status_code == 403
    done_response = lead.delete(url, {"reason": "Caricata sul controllo sbagliato"}, format="json")
    assert done_response.status_code == 204 and not Evidence.objects.filter(pk=evidence["id"]).exists()
    audit = AdminAuditEvent.objects.get(action="evidence.removed")
    assert audit.details["reason"] == "Caricata sul controllo sbagliato"
    assert audit.actor_username == "u_lead_solution" and audit.details["session_status"] == "ESEGUITA"


def test_il022_su_sessione_pianificata_l_owner_rimuove_senza_motivo(api_as, project):
    planned = project.sessions.get(seq=1)
    target = by_code(planned)["PRE-01"]
    owner = api_as(roles.SOLUTION_ARCHITECT)
    evidence = owner.post(
        f"{API}/assessments/{target.pk}/evidences", {"title": "x", "url": "https://example.org"}, format="json"
    ).json()
    assert owner.delete(f"{API}/evidences/{evidence['id']}").status_code == 204
    assert AdminAuditEvent.objects.filter(action="evidence.removed", details__session_status="PIANIFICATA").exists()


# ── IL-023 ─────────────────────────────────────────────────────────────────


def test_il023_applicabilita_vale_dalla_sessione_successiva_senza_toccare_lo_storico(project, today):
    first = project.sessions.get(seq=1)
    sd.save_assessments(
        first,
        [
            {"id": by_code(first)["AA-01"].pk, "outcome": Outcome.CONFORME, "note": "ok"},
            {"id": by_code(first)["AA-03"].pk, "outcome": Outcome.NON_CONFORME, "note": "da rivedere"},
        ],
    )
    governance.escalate(by_code(first)["AA-03"])  # R4: AA-03 è BLOCCANTE e non conforme
    done, upcoming = sd.execute_session(
        first, executed_date=today, next_verification_date=today + D(days=30), on=today
    )
    history_before = {c: (a.outcome, a.note) for c, a in by_code(done).items()}

    changes = census.set_applicability(
        project,
        [
            {"definition": definition("AA-03"), "applicable": False, "na_reason": "Componente dismessa"},
            {"definition": definition("RES-01"), "applicable": True},  # era NA dal censimento
        ],
    )
    assert {c["code"] for c in changes} == {"AA-03", "RES-01"}
    # storico intatto
    assert {c: (a.outcome, a.note) for c, a in by_code(done).items()} == history_before
    # la sessione pianificata (la prossima) è riallineata
    nxt = by_code(upcoming)
    assert nxt["AA-03"].outcome == Outcome.NON_APPLICABILE and nxt["AA-03"].note == "Componente dismessa"
    assert nxt["RES-01"].outcome == Outcome.DA_REVISIONARE  # prima era NA: riparte da valutare
    assert nxt["AA-01"].outcome == Outcome.CONFORME  # il resto non cambia
    pc = project.controls.get(definition__key__code="AA-03")
    assert pc.applicable is False and pc.na_reason == "Componente dismessa"
    audit = AdminAuditEvent.objects.get(action="project.controls_changed")
    assert audit.details["planned_session"] == upcoming.seq and len(audit.details["changes"]) == 2

    # tornare applicabile ripristina l'esito copiato dalla sessione eseguita
    census.set_applicability(project, [{"definition": definition("AA-03"), "applicable": True}])
    restored = by_code(upcoming)["AA-03"]
    assert restored.outcome == Outcome.NON_CONFORME and restored.note == "da rivedere"
    assert restored.changed_vs_previous is False
    assert census.set_applicability(project, [{"definition": definition("AA-03"), "applicable": True}]) == []


def test_il023_na_richiede_motivo(project):
    with pytest.raises(RuleViolation) as exc:
        census.set_applicability(project, [{"definition": definition("AA-04"), "applicable": False, "na_reason": " "}])
    assert exc.value.error_code == "regola-r7"
    assert project.controls.get(definition__key__code="AA-04").applicable is True


def test_il023_api_permessi_lock_e_audit(api_as, project, make_user):
    from rest_framework.test import APIClient

    url = f"{API}/projects/{project.pk}/controls"
    version = project.version
    owner = api_as(roles.SOLUTION_ARCHITECT)
    body = {"items": [{"definition": str(definition("AA-04").pk), "applicable": False, "na_reason": "Fuori perimetro"}]}
    assert owner.patch(url, body, format="json").status_code == 428  # serve expected_version
    ok = owner.patch(url, {**body, "expected_version": version}, format="json")
    assert ok.status_code == 200
    controls = {c["code"]: c for c in ok.json()["controls"]}
    assert controls["AA-04"]["applicable"] is False and controls["AA-04"]["na_reason"] == "Fuori perimetro"
    no_reason = owner.patch(
        url,
        {"items": [{"definition": str(definition("AA-05").pk), "applicable": False}], "expected_version": version},
        format="json",
    )
    assert no_reason.status_code == 400 and no_reason.json()["code"] == "regola-r7"
    stranger = APIClient()
    stranger.force_login(make_user("estraneo3", roles.SOLUTION_ARCHITECT))
    assert stranger.patch(url, {**body, "expected_version": version}, format="json").status_code == 403
    assert api_as(roles.MONITORAGGIO).patch(url, {**body, "expected_version": version}, format="json").status_code == 403


# ── IL-024 ─────────────────────────────────────────────────────────────────


def test_il024_pianifica_in_blocco_i_progetti_senza_prossima_verifica(api_as, census_data, today, users):
    missing = census.create_project(census_data(name="Senza verifica"))
    missing.sessions.all().delete()  # MANCANTE
    overdue = census.create_project(census_data(name="Verifica scaduta"))
    VerificationSession.objects.filter(project=overdue).update(planned_date=today - D(days=3))
    fine = census.create_project(census_data(name="Già a posto"))
    other = census.create_project(census_data(name="Altro owner", owner=users[roles.LEAD_SOLUTION]))
    other.sessions.all().delete()
    past = census.create_project(census_data(name="Data passata"))
    past.sessions.all().delete()

    when = (today + D(days=10)).isoformat()
    owner = api_as(roles.SOLUTION_ARCHITECT)
    response = owner.post(
        f"{API}/projects/plan-batch",
        {
            "items": [
                {"project": str(missing.pk), "planned_date": when},
                {"project": str(overdue.pk), "planned_date": when},
                {"project": str(fine.pk), "planned_date": when},
                {"project": str(other.pk), "planned_date": when},  # non è suo
                {"project": str(past.pk), "planned_date": (today - D(days=1)).isoformat()},  # passata
            ]
        },
        format="json",
    )
    assert response.status_code == 200
    rows = response.json()["results"]
    assert [r["ok"] for r in rows] == [True, True, False, False, False]
    assert "già" in rows[2]["error"] and rows[3]["error"] and "passata" in rows[4]["error"]
    assert response.json()["planned"] == 2 and response.json()["failed"] == 3
    # MANCANTE -> nuova sessione; SCADUTA -> la sessione esistente è riprogrammata (nessun duplicato)
    assert missing.sessions.get().planned_date == today + D(days=10)
    assert overdue.sessions.count() == 1 and overdue.sessions.get().planned_date == today + D(days=10)
    for project in (missing, overdue):
        assert sd.next_verification(Project.objects.get(pk=project.pk), today).state == sd.NEXT_OK
    assert other.sessions.count() == 0  # nessun effetto sul progetto altrui
    assert AdminAuditEvent.objects.filter(action="sessions.plan_batch").exists()


def test_il024_monitoraggio_non_pianifica(api_as, project):
    project.sessions.all().delete()
    when = (dt.date.today() + D(days=5)).isoformat()
    response = api_as(roles.MONITORAGGIO).post(
        f"{API}/projects/plan-batch", {"items": [{"project": str(project.pk), "planned_date": when}]}, format="json"
    )
    assert response.json()["results"][0]["ok"] is False
    assert project.sessions.count() == 0
    assert ControlAssessment.objects.filter(session__project=project).count() == 0
