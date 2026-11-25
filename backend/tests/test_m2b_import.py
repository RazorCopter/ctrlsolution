"""M2b · IL-008: import da interfaccia — anteprima, applicazione con hash di conferma, rollback."""

from __future__ import annotations

import datetime as dt

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from test_il012_import_managed import SHEET, build_workbook

from assessments.models import ControlAssessment, VerificationSession
from core import roles
from core.models import AdminAuditEvent
from domain import sessions as sd
from imports.models import ImportBatch
from projects.models import Project

pytestmark = pytest.mark.django_db
API = "/api/v1/imports/batches"


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def xlsx_bytes(tmp_path, today):
    def make(pm="Paola Prova", outcomes=None) -> bytes:
        path = tmp_path / "up.xlsx"
        build_workbook(path, pm=pm, session_date=today - dt.timedelta(days=10), outcomes=outcomes)
        return path.read_bytes()

    return make


@pytest.fixture
def admin(api_as):
    return api_as(roles.ADMIN)


def preview(client, data: bytes, name="controlli.xlsx", **extra):
    return client.post(f"{API}/preview", {"file": SimpleUploadedFile(name, data), **extra}, format="multipart")


def apply(client, body: dict):
    return client.post(f"{API}/apply", body, format="json")


def state():
    return (
        Project.objects.count(),
        VerificationSession.objects.count(),
        ControlAssessment.objects.count(),
        ImportBatch.objects.count(),
    )


def outcome_of(project, code):
    return ControlAssessment.objects.get(
        session__project=project, project_control__definition__key__code=code
    ).outcome


# ── Anteprima ──────────────────────────────────────────────────────────────


def test_anteprima_non_scrive_nulla_e_restituisce_il_report(admin, xlsx_bytes):
    before = state()
    response = preview(admin, xlsx_bytes())
    assert response.status_code == 200
    body = response.json()
    assert state() == before == (0, 0, 0, 0)
    assert body["report"]["projects"] == 1 and body["report"]["sheets"][0]["action"] == "created"
    assert body["report"]["counters"]["projects_created"] == 1
    assert len(body["confirm_hash"]) == 64 and len(body["file_hash"]) == 64
    assert {a["rule"] for a in body["anomalies"]} >= {"IMP-14"} and all("message" in a for a in body["anomalies"])


def test_anteprima_validazioni_e_permessi(admin, api_as, xlsx_bytes, settings, today):
    assert preview(admin, b"MZ", name="virus.exe").status_code == 400
    assert preview(admin, b"non e' excel", name="x.xlsx").status_code == 400
    future = (today + dt.timedelta(days=1)).isoformat()
    assert preview(admin, xlsx_bytes(), as_of=future).status_code == 400
    settings.MAX_UPLOAD_BYTES = 10
    assert preview(admin, xlsx_bytes()).status_code == 400
    settings.MAX_UPLOAD_BYTES = 10_000_000
    for role in (roles.LEAD_SOLUTION, roles.SOLUTION_ARCHITECT, roles.MONITORAGGIO):
        assert preview(api_as(role), xlsx_bytes()).status_code == 403
    assert apply(api_as(roles.LEAD_SOLUTION), {"file_hash": "0" * 64, "confirm_hash": "0" * 64}).status_code == 403


# ── Applicazione con hash di conferma ──────────────────────────────────────


def test_apply_con_hash_di_conferma(admin, xlsx_bytes):
    body = preview(admin, xlsx_bytes()).json()
    wrong = apply(admin, {"file_hash": body["file_hash"], "as_of": body["as_of"], "confirm_hash": "a" * 64})
    assert wrong.status_code == 400 and "non è più valida" in wrong.json()["detail"]
    unknown = apply(admin, {"file_hash": "b" * 64, "confirm_hash": body["confirm_hash"]})
    assert unknown.status_code == 400 and "anteprima" in unknown.json()["detail"]
    assert Project.objects.count() == 0

    done = apply(admin, {k: body[k] for k in ("file_hash", "as_of", "confirm_hash")})
    assert done.status_code == 201
    batch = done.json()
    assert batch["status"] == "APPLIED" and batch["can_rollback"] is True and batch["report"]["projects"] == 1
    assert batch["source_filename"] == "controlli.xlsx"  # nome originale, non l'hash
    assert Project.objects.filter(legacy_sheet_name=SHEET).exists()
    assert AdminAuditEvent.objects.filter(action="import.apply").exists()
    # il file d'anteprima non resta in giro dopo l'applicazione
    again = apply(admin, {k: body[k] for k in ("file_hash", "as_of", "confirm_hash")})
    assert again.status_code == 400


def test_apply_rifiuta_un_anteprima_diventata_obsoleta(admin, xlsx_bytes):
    data = xlsx_bytes()
    stale = preview(admin, data).json()
    fresh = preview(admin, data).json()
    assert apply(admin, {k: fresh[k] for k in ("file_hash", "as_of", "confirm_hash")}).status_code == 201
    # stesso file, ma ora il progetto esiste già: la simulazione dà un altro esito -> hash non valido
    # (il file d'anteprima è stato consumato: lo si ricarica)
    preview(admin, data)
    res = apply(admin, {k: stale[k] for k in ("file_hash", "as_of", "confirm_hash")})
    assert res.status_code == 400 and "non è più valida" in res.json()["detail"]


# ── Rollback ───────────────────────────────────────────────────────────────


def import_file(client, data):
    body = preview(client, data).json()
    done = apply(client, {k: body[k] for k in ("file_hash", "as_of", "confirm_hash")})
    assert done.status_code == 201, done.content
    return done.json()


def test_rollback_di_un_import_che_ha_creato_progetti(admin, xlsx_bytes):
    batch = import_file(admin, xlsx_bytes())
    assert Project.objects.count() == 1
    url = f"{API}/{batch['id']}/rollback"
    assert admin.post(url, {"reason": "no"}, format="json").status_code == 400  # motivo troppo corto
    done = admin.post(url, {"reason": "Import eseguito per errore"}, format="json")
    assert done.status_code == 200 and done.json()["status"] == "ROLLED_BACK"
    assert state()[:3] == (0, 0, 0)
    assert done.json()["rolled_back_reason"] == "Import eseguito per errore"
    assert done.json()["can_rollback"] is False
    assert AdminAuditEvent.objects.filter(action="import.rollback", details__deleted=1).exists()
    assert admin.post(url, {"reason": "ancora una volta"}, format="json").status_code == 400


def test_rollback_ripristina_i_progetti_aggiornati(admin, xlsx_bytes):
    first = import_file(admin, xlsx_bytes())
    project = Project.objects.get()
    assert project.pm.full_name == "Paola Prova" and outcome_of(project, "AA-01") == "DA_REVISIONARE"
    sessions_before = VerificationSession.objects.count()

    second = import_file(admin, xlsx_bytes(pm="Giulia Nuova", outcomes={"AA-01": "CONFORME"}))
    project.refresh_from_db()
    assert project.pm.full_name == "Giulia Nuova" and outcome_of(project, "AA-01") == "CONFORME"

    # il primo batch non si annulla finché c'è un import più recente
    blocked = admin.post(f"{API}/{first['id']}/rollback", {"reason": "voglio il primo"}, format="json")
    assert blocked.status_code == 400 and "successivo" in blocked.json()["detail"]
    listing = {b["id"]: b for b in admin.get(API).json()["results"]}
    assert listing[first["id"]]["can_rollback"] is False and listing[second["id"]]["can_rollback"] is True

    assert admin.post(f"{API}/{second['id']}/rollback", {"reason": "Esiti sbagliati"}, format="json").status_code == 200
    project.refresh_from_db()
    assert project.pm.full_name == "Paola Prova" and project.legacy_content_hash
    assert outcome_of(project, "AA-01") == "DA_REVISIONARE"
    assert VerificationSession.objects.count() == sessions_before
    assert project.controls.count() == 15
    # ora il primo è di nuovo l'ultimo: si può annullare anche quello
    assert admin.post(f"{API}/{first['id']}/rollback", {"reason": "Annullo tutto"}, format="json").status_code == 200
    assert Project.objects.count() == 0


def test_rollback_rifiutato_se_il_progetto_e_stato_modificato_da_interfaccia(admin, xlsx_bytes):
    batch = import_file(admin, xlsx_bytes())
    project = Project.objects.get()
    sd.mark_managed(project)  # una modifica da UI (IL-012): il rollback ne distruggerebbe il lavoro
    listing = admin.get(f"{API}/{batch['id']}").json()
    assert listing["can_rollback"] is False and project.code in listing["rollback_blockers"][0]
    response = admin.post(f"{API}/{batch['id']}/rollback", {"reason": "voglio annullare"}, format="json")
    assert response.status_code == 400 and project.code in response.json()["detail"]
    assert Project.objects.count() == 1 and ImportBatch.objects.get().status == "APPLIED"


def test_rollback_solo_admin(admin, api_as, xlsx_bytes):
    batch = import_file(admin, xlsx_bytes())
    url = f"{API}/{batch['id']}/rollback"
    for role in (roles.LEAD_SOLUTION, roles.MONITORAGGIO):
        assert api_as(role).post(url, {"reason": "non dovrei poterlo"}, format="json").status_code == 403


@pytest.mark.xlsx
def test_flusso_completo_sul_file_reale(admin, xlsx_path, as_of):
    """Anteprima → applicazione → rollback sul vero ControlliSolution_2026.xlsx: 15 progetti, poi niente."""
    data = xlsx_path.read_bytes()
    body = preview(admin, data, name="ControlliSolution_2026.xlsx", as_of=as_of.isoformat()).json()
    assert body["report"]["projects"] == 15 and Project.objects.count() == 0
    assert {a["rule"] for a in body["anomalies"]} >= {f"IMP-{n:02d}" for n in range(1, 17)}
    batch = apply(admin, {k: body[k] for k in ("file_hash", "as_of", "confirm_hash")}).json()
    assert Project.objects.count() == 15 and ControlAssessment.objects.count() == 450
    rolled = admin.post(f"{API}/{batch['id']}/rollback", {"reason": "Prova di rollback"}, format="json")
    assert rolled.status_code == 200 and state()[:3] == (0, 0, 0)
