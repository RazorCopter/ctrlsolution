"""API M2a: wizard di censimento, sessioni, matrice, evidenze, permessi per ruolo."""

from __future__ import annotations

import datetime as dt

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from assessments.models import Evidence
from catalog.models import ControlDefinition
from core import roles
from projects.models import Project

pytestmark = pytest.mark.django_db
D = dt.timedelta
API = "/api/v1"


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def wizard(registry, today):
    """Payload del wizard (come lo invia il frontend)."""
    definitions = {d.key.code: d for d in ControlDefinition.objects.select_related("key")}

    def build(**override):
        payload = {
            "name": "Progetto da wizard",
            "description": "Descrizione",
            "type": "BUSINESS",
            "demand_id": "DEM-42",
            "change_office": str(registry["office"].pk),
            "pm": str(registry["pm"].pk),
            "suppliers": [str(registry["supplier"].pk)],
            "start_date": today.isoformat(),
            "golive_planned_date": (today + D(days=90)).isoformat(),
            "end_planned_date": (today + D(days=120)).isoformat(),
            "first_verification_date": (today + D(days=14)).isoformat(),
            "controls": [
                {
                    "definition": str(definitions["RES-01"].pk),
                    "applicable": False,
                    "na_reason": "Nessun nuovo carico",
                }
            ],
            "links": [{"kind": "RFC", "label": "RFC 1", "url": "https://example.org/rfc/1"}],
        }
        payload.update(override)
        return payload

    return build


def create(client, payload):
    return client.post(f"{API}/projects", payload, format="json")


@pytest.fixture
def created(api_as, wizard):
    """Progetto censito dall'architetto, con la prima sessione pianificata."""
    body = create(api_as(roles.SOLUTION_ARCHITECT), wizard()).json()
    return body


def session_detail(client, session_id):
    return client.get(f"{API}/sessions/{session_id}").json()


def first_session_id(client, project_id):
    rows = client.get(f"{API}/projects/{project_id}/sessions").json()
    return rows[0]["id"]


def execute_payload(today, next_in=30):
    return {
        "executed_date": today.isoformat(),
        "next_verification_date": (today + D(days=next_in)).isoformat(),
    }


# ── Censimento ─────────────────────────────────────────────────────────────


def test_wizard_crea_progetto_completo(api_as, wizard, users, today):
    response = create(api_as(roles.SOLUTION_ARCHITECT), wizard())
    assert response.status_code == 201
    body = response.json()
    assert body["code"] == f"SOL-{today.year}-001" and body["status"] == "ATTIVO"
    assert body["owner"] == users[roles.SOLUTION_ARCHITECT].pk  # default: chi censisce
    assert body["managed_in_app"] is True and body["catalog_version_code"] == "2026.1"
    assert len(body["controls"]) == 15 and len(body["links"]) == 1
    assert [c["code"] for c in body["controls"] if not c["applicable"]] == ["RES-01"]
    assert body["next_verification"] == {"date": (today + D(days=14)).isoformat(), "state": "OK"}
    assert body["can_edit"] and body["can_execute"] and body["iaa"] is None
    assert body["suppliers"][0]["name"] == "Fornitore Prova"
    assert Project.objects.get(code=body["code"]).sessions.count() == 1


def test_wizard_ruoli(api_as, wizard, users):
    assert create(api_as(roles.MONITORAGGIO), wizard()).status_code == 403
    assert create(api_as(roles.SOLUTION_ARCHITECT), wizard(owner=users[roles.LEAD_SOLUTION].pk)).status_code == 403
    assigned = create(api_as(roles.LEAD_SOLUTION), wizard(owner=users[roles.SOLUTION_ARCHITECT].pk))
    assert assigned.status_code == 201 and assigned.json()["owner"] == users[roles.SOLUTION_ARCHITECT].pk


def test_wizard_validazioni_r3_r7(api_as, wizard, today):
    client = api_as(roles.SOLUTION_ARCHITECT)
    missing = wizard()
    missing.pop("first_verification_date")
    assert create(client, missing).status_code == 400
    past = create(client, wizard(first_verification_date=(today - D(days=1)).isoformat()))
    assert past.status_code == 400 and past.json()["code"] == "regola-r3"
    no_reason = wizard()
    no_reason["controls"][0]["na_reason"] = ""
    response = create(client, no_reason)
    assert response.status_code == 400 and response.json()["code"] == "regola-r7"
    assert "RES-01" in response.json()["detail"]
    assert create(client, wizard(name="  ")).status_code == 400
    assert create(client, wizard(change_office=None)).status_code == 400
    assert Project.objects.count() == 0


def test_lista_e_dettaglio_per_ruolo(api_as, created):
    monitor = api_as(roles.MONITORAGGIO)
    listing = monitor.get(f"{API}/projects").json()["results"]
    assert [p["code"] for p in listing] == [created["code"]]
    assert listing[0]["next_verification"]["state"] == "OK" and listing[0]["sessions_executed"] == 0
    detail = monitor.get(f"{API}/projects/{created['id']}").json()
    assert detail["can_edit"] is False and detail["can_execute"] is False


def test_architetti_per_il_wizard(api_as, users):
    rows = api_as(roles.SOLUTION_ARCHITECT).get(f"{API}/registry/architects").json()
    usernames = {r["username"] for r in rows}
    assert {"u_solution_architect", "u_lead_solution", "u_admin"} <= usernames
    assert "u_monitoraggio" not in usernames


# ── Modifica progetto ──────────────────────────────────────────────────────


def test_modifica_progetto_lock_ottimistico_e_permessi(api_as, created, users, make_user):
    url = f"{API}/projects/{created['id']}"
    owner = api_as(roles.SOLUTION_ARCHITECT)
    assert owner.patch(url, {"name": "Nuovo"}, format="json").status_code == 428
    ok = owner.patch(url, {"name": "Nuovo nome", "expected_version": created["version"]}, format="json")
    assert ok.status_code == 200 and ok.json()["name"] == "Nuovo nome"
    stale = owner.patch(url, {"name": "X", "expected_version": created["version"]}, format="json")
    assert stale.status_code == 409
    # un altro architetto, non membro del progetto, non può modificarlo; il Lead sì
    from rest_framework.test import APIClient

    stranger = make_user("altro.architetto", roles.SOLUTION_ARCHITECT)
    other = APIClient()
    other.force_login(stranger)
    version = ok.json()["version"]
    assert other.patch(url, {"name": "Y", "expected_version": version}, format="json").status_code == 403
    assert api_as(roles.MONITORAGGIO).patch(url, {"name": "Y", "expected_version": version}, format="json").status_code == 403
    lead = api_as(roles.LEAD_SOLUTION).patch(url, {"name": "Y", "expected_version": version}, format="json")
    assert lead.status_code == 200
    # un co-architetto può invece modificare
    project = Project.objects.get(pk=created["id"])
    project.co_architects.add(stranger)
    version = lead.json()["version"]
    assert other.patch(url, {"name": "Z", "expected_version": version}, format="json").status_code == 200


def test_modifica_progetto_stato_e_owner(api_as, created, users):
    url = f"{API}/projects/{created['id']}"
    owner = api_as(roles.SOLUTION_ARCHITECT)
    response = owner.patch(
        url, {"owner": users[roles.LEAD_SOLUTION].pk, "expected_version": created["version"]}, format="json"
    )
    assert response.status_code == 403  # solo il Lead cambia il responsabile
    closed = owner.patch(url, {"status": "CHIUSO", "expected_version": created["version"]}, format="json")
    assert closed.status_code == 400
    suspended = owner.patch(url, {"status": "SOSPESO", "expected_version": created["version"]}, format="json")
    assert suspended.status_code == 200 and suspended.json()["status"] == "SOSPESO"
    assert suspended.json()["next_verification"]["state"] == "NON_RICHIESTA"


def test_modifica_progetto_link_e_date(api_as, created):
    url = f"{API}/projects/{created['id']}"
    owner = api_as(roles.SOLUTION_ARCHITECT)
    bad = owner.patch(
        url,
        {"golive_planned_date": "2020-01-01", "expected_version": created["version"]},
        format="json",
    )
    assert bad.status_code == 400
    ok = owner.patch(
        url,
        {
            "links": [{"kind": "REPO", "label": "Repo", "url": "https://example.org/repo"}],
            "expected_version": created["version"],
        },
        format="json",
    )
    assert [link["label"] for link in ok.json()["links"]] == ["Repo"]


# ── Sessioni ───────────────────────────────────────────────────────────────


def test_percorso_completo_pianifica_esegui_copia_avanti(api_as, created, today):
    owner = api_as(roles.SOLUTION_ARCHITECT)
    sid = first_session_id(owner, created["id"])
    detail = session_detail(owner, sid)
    assert detail["status"] == "PIANIFICATA" and detail["can_execute"] is True
    rows = {a["code"]: a for a in detail["assessments"]}
    assert len(rows) == 15 and rows["RES-01"]["outcome"] == "NON_APPLICABILE"
    assert rows["AA-01"]["previous_outcome"] is None

    save = owner.post(
        f"{API}/sessions/{sid}/save",
        {
            "items": [
                {"id": rows["AA-01"]["id"], "expected_version": rows["AA-01"]["version"], "outcome": "CONFORME", "note": "ok"},
                {"id": rows["AA-02"]["id"], "outcome": "NON_CONFORME", "note": "pattern non rispettato"},
            ]
        },
        format="json",
    )
    assert save.status_code == 200
    saved = {a["code"]: a for a in save.json()["assessments"]}
    assert saved["AA-01"]["outcome"] == "CONFORME" and saved["AA-01"]["version"] == rows["AA-01"]["version"] + 1

    # R3: senza prossima verifica non si esegue
    refused = owner.post(f"{API}/sessions/{sid}/execute", {"executed_date": today.isoformat()}, format="json")
    assert refused.status_code == 400 and refused.json()["code"] == "regola-r3"

    # R4: AA-02 (BLOCCANTE) non conforme richiede l'escalation al Board prima di eseguire
    gap = owner.post(f"{API}/sessions/{sid}/execute", execute_payload(today, 21), format="json")
    assert gap.status_code == 400 and gap.json()["code"] == "regola-r4" and "AA-02" in gap.json()["detail"]
    board = owner.post(f"{API}/board", {"assessment": rows["AA-02"]["id"]}, format="json")
    assert board.status_code == 201 and board.json()["status"] == "IN_ATTESA"

    done = owner.post(f"{API}/sessions/{sid}/execute", execute_payload(today, 21), format="json")
    assert done.status_code == 200
    body = done.json()
    assert body["session"]["status"] == "ESEGUITA" and body["session"]["iaa"] == "7.14"  # 1 conforme su 14 applicabili
    nxt = body["next_session"]
    assert nxt["seq"] == 2 and nxt["status"] == "PIANIFICATA" and nxt["copied_from_seq"] == 1
    assert nxt["planned_date"] == (today + D(days=21)).isoformat() and nxt["changed_count"] == 0

    # la sessione successiva parte con gli esiti copiati; il diff si vede al primo cambio
    copy = session_detail(owner, nxt["id"])
    crow = {a["code"]: a for a in copy["assessments"]}
    assert crow["AA-02"]["outcome"] == "NON_CONFORME" and crow["AA-02"]["previous_outcome"] == "NON_CONFORME"
    flip = owner.post(
        f"{API}/sessions/{nxt['id']}/save",
        {"items": [{"id": crow["AA-02"]["id"], "outcome": "CONFORME", "note": "risolto"}]},
        format="json",
    ).json()
    changed = [a["code"] for a in flip["assessments"] if a["changed_vs_previous"]]
    assert changed == ["AA-02"] and flip["changed_count"] == 1

    # la sessione eseguita non si modifica più
    locked = owner.post(
        f"{API}/sessions/{sid}/save", {"items": [{"id": rows["AA-01"]["id"], "outcome": "NON_CONFORME"}]}, format="json"
    )
    assert locked.status_code == 400

    project = owner.get(f"{API}/projects/{created['id']}").json()
    assert project["sessions_executed"] == 1 and project["iaa"] == "7.14"
    assert project["last_session"]["seq"] == 1
    assert project["next_verification"]["date"] == (today + D(days=21)).isoformat()


def test_sessione_regole_via_api(api_as, created, today):
    owner = api_as(roles.SOLUTION_ARCHITECT)
    sid = first_session_id(owner, created["id"])
    rows = {a["code"]: a for a in session_detail(owner, sid)["assessments"]}

    na = owner.post(
        f"{API}/sessions/{sid}/save",
        {"items": [{"id": rows["AA-03"]["id"], "outcome": "NON_APPLICABILE", "note": ""}]},
        format="json",
    )
    assert na.status_code == 400 and na.json()["code"] == "regola-r7"

    future = owner.post(
        f"{API}/sessions/{sid}/execute",
        {"executed_date": (today + D(days=1)).isoformat(), "next_verification_date": (today + D(days=40)).isoformat()},
        format="json",
    )
    assert future.status_code == 400 and future.json()["code"] == "regola-r1"

    duplicate = owner.post(
        f"{API}/projects/{created['id']}/sessions", {"planned_date": (today + D(days=50)).isoformat()}, format="json"
    )
    assert duplicate.status_code == 400 and duplicate.json()["code"] == "regola-r2"

    cancel = owner.post(f"{API}/sessions/{sid}/cancel")
    assert cancel.status_code == 400 and cancel.json()["code"] == "regola-r3"

    stale = owner.post(
        f"{API}/sessions/{sid}/save",
        {"items": [{"id": rows["AA-01"]["id"], "expected_version": 99, "outcome": "CONFORME"}]},
        format="json",
    )
    assert stale.status_code == 409

    patched = owner.patch(
        f"{API}/sessions/{sid}",
        {"planned_date": (today + D(days=20)).isoformat(), "expected_version": session_detail(owner, sid)["version"]},
        format="json",
    )
    assert patched.status_code == 200 and patched.json()["planned_date"] == (today + D(days=20)).isoformat()


def test_pianificazione_manuale_dopo_annullamento(api_as, created, today):
    owner = api_as(roles.SOLUTION_ARCHITECT)
    sid = first_session_id(owner, created["id"])
    done = owner.post(f"{API}/sessions/{sid}/execute", execute_payload(today, 30), format="json").json()
    nxt = done["next_session"]["id"]
    assert owner.post(f"{API}/sessions/{nxt}/cancel").status_code == 200
    planned = owner.post(
        f"{API}/projects/{created['id']}/sessions", {"planned_date": (today + D(days=15)).isoformat()}, format="json"
    )
    assert planned.status_code == 201 and planned.json()["seq"] == 3
    assert planned.json()["copied_from_seq"] == 1
    listing = owner.get(f"{API}/projects/{created['id']}/sessions").json()
    assert [(s["seq"], s["status"]) for s in listing] == [(1, "ESEGUITA"), (2, "ANNULLATA"), (3, "PIANIFICATA")]


def test_sessioni_permessi(api_as, created, today, make_user):
    from rest_framework.test import APIClient

    sid = first_session_id(api_as(roles.SOLUTION_ARCHITECT), created["id"])
    body = {"items": []}
    assert api_as(roles.MONITORAGGIO).post(f"{API}/sessions/{sid}/save", body, format="json").status_code == 403
    stranger = APIClient()
    stranger.force_login(make_user("estraneo", roles.SOLUTION_ARCHITECT))
    assert stranger.post(f"{API}/sessions/{sid}/save", body, format="json").status_code == 403
    assert stranger.post(f"{API}/sessions/{sid}/execute", execute_payload(today), format="json").status_code == 403
    assert stranger.get(f"{API}/sessions/{sid}").status_code == 200  # lettura aperta (portfolio.read)
    assert api_as(roles.LEAD_SOLUTION).post(f"{API}/sessions/{sid}/save", body, format="json").status_code == 200


# ── Matrice ────────────────────────────────────────────────────────────────


def test_matrice(api_as, created, today):
    owner = api_as(roles.SOLUTION_ARCHITECT)
    sid = first_session_id(owner, created["id"])
    rows = {a["code"]: a for a in session_detail(owner, sid)["assessments"]}
    owner.post(
        f"{API}/sessions/{sid}/save",
        {"items": [{"id": rows["AA-01"]["id"], "outcome": "CONFORME", "note": "ok"}]},
        format="json",
    )
    done = owner.post(f"{API}/sessions/{sid}/execute", execute_payload(today), format="json").json()
    nxt = done["next_session"]["id"]
    nrows = {a["code"]: a for a in session_detail(owner, nxt)["assessments"]}
    owner.post(
        f"{API}/sessions/{nxt}/save",
        {"items": [{"id": nrows["AA-01"]["id"], "outcome": "NON_CONFORME", "note": "regredito"}]},
        format="json",
    )
    matrix = api_as(roles.MONITORAGGIO).get(f"{API}/projects/{created['id']}/matrix").json()
    assert [(s["seq"], s["status"]) for s in matrix["sessions"]] == [(1, "ESEGUITA"), (2, "PIANIFICATA")]
    assert matrix["sessions"][0]["iaa"] is not None and matrix["sessions"][1]["iaa"] is None
    assert [c["code"] for c in matrix["controls"]][:2] == ["AA-01", "AA-02"] and len(matrix["controls"]) == 15
    cell1, cell2 = (matrix["cells"]["AA-01"][s["id"]] for s in matrix["sessions"])
    assert cell1 == {"outcome": "CONFORME", "note": "ok", "changed": False}
    assert cell2["outcome"] == "NON_CONFORME" and cell2["changed"] is True
    assert next(c for c in matrix["controls"] if c["code"] == "RES-01")["na_reason"] == "Nessun nuovo carico"


# ── Evidenze ───────────────────────────────────────────────────────────────


def first_assessment(client, session_id, code="PRE-01"):
    return next(a for a in session_detail(client, session_id)["assessments"] if a["code"] == code)


def test_evidenza_link_e_file(api_as, created, settings):
    owner = api_as(roles.SOLUTION_ARCHITECT)
    sid = first_session_id(owner, created["id"])
    assessment = first_assessment(owner, sid)
    assert assessment["evidence_required"] is True and assessment["evidences"] == []
    url = f"{API}/assessments/{assessment['id']}/evidences"

    link = owner.post(url, {"title": "Mail ITSO", "url": "https://example.org/mail/1"}, format="json")
    assert link.status_code == 201 and link.json()["kind"] == "LINK" and link.json()["download_url"] is None

    upload = SimpleUploadedFile("verbale.pdf", b"%PDF-1.4 contenuto", content_type="application/pdf")
    file = owner.post(url, {"title": "Verbale", "file": upload}, format="multipart")
    assert file.status_code == 201
    stored = file.json()
    assert stored["kind"] == "FILE" and stored["file_name"].startswith("verbale") and stored["download_url"]

    download = owner.get(stored["download_url"])
    assert download.status_code == 200 and b"".join(download.streaming_content) == b"%PDF-1.4 contenuto"
    assert "attachment" in download["Content-Disposition"]
    assert api_as(roles.MONITORAGGIO).get(stored["download_url"]).status_code == 200  # portfolio.read

    detail = first_assessment(owner, sid)
    assert {e["kind"] for e in detail["evidences"]} == {"LINK", "FILE"}
    assert owner.get(url).status_code == 200 and len(owner.get(url).json()) == 2

    assert owner.get(f"{API}/evidences/{link.json()['id']}/download").status_code == 400  # un link non ha file
    assert owner.delete(f"{API}/evidences/{stored['id']}").status_code == 204
    assert not Evidence.objects.filter(pk=stored["id"]).exists()
    assert len(first_assessment(owner, sid)["evidences"]) == 1


def test_evidenza_validazioni_e_permessi(api_as, created, make_user, settings):
    from rest_framework.test import APIClient

    owner = api_as(roles.SOLUTION_ARCHITECT)
    sid = first_session_id(owner, created["id"])
    url = f"{API}/assessments/{first_assessment(owner, sid)['id']}/evidences"
    both = owner.post(
        url,
        {"title": "x", "url": "https://example.org", "file": SimpleUploadedFile("a.pdf", b"x")},
        format="multipart",
    )
    assert both.status_code == 400
    assert owner.post(url, {"title": "senza nulla"}, format="json").status_code == 400
    assert owner.post(url, {"title": "x", "url": "javascript:alert(1)"}, format="json").status_code == 400
    exe = owner.post(url, {"title": "x", "file": SimpleUploadedFile("virus.exe", b"MZ")}, format="multipart")
    assert exe.status_code == 400 and "non ammesso" in exe.json()["detail"]
    settings.MAX_UPLOAD_BYTES = 4
    big = owner.post(url, {"title": "x", "file": SimpleUploadedFile("a.txt", b"12345678")}, format="multipart")
    assert big.status_code == 400
    stranger = APIClient()
    stranger.force_login(make_user("estraneo2", roles.SOLUTION_ARCHITECT))
    assert stranger.post(url, {"title": "x", "url": "https://example.org"}, format="json").status_code == 403
    assert api_as(roles.MONITORAGGIO).post(url, {"title": "x", "url": "https://example.org"}, format="json").status_code == 403
