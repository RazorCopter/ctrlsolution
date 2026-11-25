"""M2b · R6: catalogo pubblicato immutabile; editor in bozza e pubblicazione di nuove versioni."""

from __future__ import annotations

import pytest

from catalog.models import CatalogVersion, ControlDefinition, ControlKey
from core import roles
from core.models import AdminAuditEvent
from domain import census
from projects.models import Project

pytestmark = pytest.mark.django_db
API = "/api/v1/catalog"


@pytest.fixture
def lead(api_as):
    return api_as(roles.LEAD_SOLUTION)


def make_draft(client, code="2026.2", changelog=""):
    response = client.post(f"{API}/versions", {"code": code, "changelog": changelog}, format="json")
    assert response.status_code == 201, response.content
    return response.json()


def defn(version_json, code):
    return next(d for d in version_json["definitions"] if d["code"] == code)


def get_version(client, version_id):
    return next(v for v in client.get(f"{API}/versions").json() if v["id"] == version_id)


def test_r6_permessi_di_scrittura(api_as):
    for role in (roles.MONITORAGGIO, roles.SOLUTION_ARCHITECT):
        client = api_as(role)
        assert client.get(f"{API}/versions").status_code == 200
        assert client.post(f"{API}/versions", {"code": "2026.2"}, format="json").status_code == 403
    assert api_as(roles.ADMIN).post(f"{API}/versions", {"code": "2026.2"}, format="json").status_code == 201


def test_r6_nuova_bozza_clona_la_versione_pubblicata(lead):
    draft = make_draft(lead, changelog="Aggiornamenti 2026.2")
    assert draft["status"] == "DRAFT" and draft["code"] == "2026.2" and draft["projects_count"] == 0
    assert len(draft["definitions"]) == 15
    base = get_version(lead, next(v["id"] for v in lead.get(f"{API}/versions").json() if v["code"] == "2026.1"))
    assert [d["title"] for d in draft["definitions"]] == [d["title"] for d in base["definitions"]]
    # una sola bozza alla volta, codici unici e ben formati
    assert lead.post(f"{API}/versions", {"code": "2026.3"}, format="json").status_code == 400
    assert lead.post(f"{API}/versions", {"code": "2026.1"}, format="json").status_code == 400
    assert lead.post(f"{API}/versions", {"code": "abc"}, format="json").status_code == 400
    # la bozza compare per prima nell'elenco, le pubblicate per data
    assert [v["code"] for v in lead.get(f"{API}/versions").json()] == ["2026.2", "2026.1"]


def test_r6_modifica_della_bozza_non_tocca_la_versione_pubblicata(lead):
    draft = make_draft(lead)
    target = defn(draft, "AA-02")
    patched = lead.patch(
        f"{API}/definitions/{target['id']}", {"title": "AA-02 rivisto", "priority": "NON_BLOCCANTE"}, format="json"
    )
    assert patched.status_code == 200 and patched.json()["title"] == "AA-02 rivisto"
    published = next(v for v in lead.get(f"{API}/versions").json() if v["code"] == "2026.1")
    assert defn(published, "AA-02")["title"] != "AA-02 rivisto" and defn(published, "AA-02")["priority"] == "BLOCCANTE"
    added = lead.post(
        f"{API}/definitions",
        {
            "catalog_version": draft["id"], "code": "SEC-01", "title": "Hardening", "full_text": "Verifica hardening.",
            "scope": "PRESIDIO", "priority": "NON_BLOCCANTE", "evidence_required": True,
        },
        format="json",
    )  # fmt: skip
    assert added.status_code == 201 and added.json()["sort_order"] == 16 and added.json()["code"] == "SEC-01"
    assert lead.post(  # codice duplicato nella stessa versione
        f"{API}/definitions",
        {"catalog_version": draft["id"], "code": "SEC-01", "title": "x", "full_text": "x", "scope": "PRESIDIO", "priority": "BLOCCANTE"},
        format="json",
    ).status_code == 400  # fmt: skip
    assert lead.delete(f"{API}/definitions/{defn(draft, 'AA-06')['id']}").status_code == 204
    after = get_version(lead, draft["id"])
    assert len(after["definitions"]) == 15  # +SEC-01 −AA-06
    assert AdminAuditEvent.objects.filter(action__startswith="catalog.definition_").count() >= 3


def test_r6_la_versione_pubblicata_e_immutabile_via_api(lead):
    published = next(v for v in lead.get(f"{API}/versions").json() if v["code"] == "2026.1")
    target = defn(published, "AA-01")
    r = lead.patch(f"{API}/definitions/{target['id']}", {"title": "manomesso"}, format="json")
    assert r.status_code == 400 and r.json()["code"] == "regola-r6"
    assert lead.delete(f"{API}/definitions/{target['id']}").json()["code"] == "regola-r6"
    added = lead.post(
        f"{API}/definitions",
        {"catalog_version": published["id"], "code": "SEC-09", "title": "x", "full_text": "x", "scope": "PRESIDIO", "priority": "BLOCCANTE"},
        format="json",
    )  # fmt: skip
    assert added.status_code == 400 and added.json()["code"] == "regola-r6"
    assert lead.delete(f"{API}/versions/{published['id']}").json()["code"] == "regola-r6"
    assert lead.patch(f"{API}/versions/{published['id']}/changelog", {"changelog": "x"}, format="json").status_code == 400
    assert lead.post(f"{API}/versions/{published['id']}/publish", {"changelog": "x"}, format="json").status_code == 400
    assert ControlDefinition.objects.get(pk=target["id"]).title != "manomesso"


def test_r6_pubblicazione_richiede_changelog_e_differenze(lead):
    draft = make_draft(lead)
    url = f"{API}/versions/{draft['id']}"
    assert lead.post(f"{url}/publish", {}, format="json").json()["code"] == "regola-r6"  # senza changelog
    identical = lead.post(f"{url}/publish", {"changelog": "niente"}, format="json")
    assert identical.status_code == 400 and "identica" in identical.json()["detail"]
    assert get_version(lead, draft["id"])["status"] == "DRAFT"


def test_r6_diff_e_pubblicazione(lead, api_as):
    draft = make_draft(lead)
    lead.patch(f"{API}/definitions/{defn(draft, 'AA-02')['id']}", {"title": "AA-02 rivisto"}, format="json")
    lead.post(
        f"{API}/definitions",
        {"catalog_version": draft["id"], "code": "SEC-01", "title": "Hardening", "full_text": "t", "scope": "PRESIDIO", "priority": "BLOCCANTE"},
        format="json",
    )  # fmt: skip
    lead.delete(f"{API}/definitions/{defn(draft, 'AA-06')['id']}")
    url = f"{API}/versions/{draft['id']}"
    diff = api_as(roles.MONITORAGGIO).get(f"{url}/diff").json()
    assert diff["against"] == "2026.1" and diff["total"] == 3
    assert [a["code"] for a in diff["added"]] == ["SEC-01"] and [r["code"] for r in diff["removed"]] == ["AA-06"]
    assert diff["changed"][0]["code"] == "AA-02" and diff["changed"][0]["fields"] == ["title"]

    published = lead.post(f"{url}/publish", {"changelog": "Rivisto AA-02, nuovo SEC-01, tolto AA-06"}, format="json")
    assert published.status_code == 200
    body = published.json()
    assert body["status"] == "PUBLISHED" and body["published_at"] and body["published_by_name"] == "u_lead_solution"
    assert [v["code"] for v in lead.get(f"{API}/versions").json()] == ["2026.2", "2026.1"]
    # ora è immutabile come le altre
    r = lead.patch(f"{API}/definitions/{defn(body, 'AA-02')['id']}", {"title": "ancora"}, format="json")
    assert r.json()["code"] == "regola-r6"
    event = AdminAuditEvent.objects.get(action="catalog.published")
    assert event.details["added"] == 1 and event.details["removed"] == 1 and event.details["changed"] == 1


def test_r6_i_progetti_restano_sulla_versione_con_cui_sono_nati(lead, census_data, today, registry):
    old_project = census.create_project(census_data(name="Nato su 2026.1"))
    draft = make_draft(lead)
    lead.patch(f"{API}/definitions/{defn(draft, 'AA-02')['id']}", {"title": "AA-02 v2"}, format="json")
    lead.post(
        f"{API}/versions/{draft['id']}/publish", {"changelog": "AA-02 v2"}, format="json"
    )
    old_project.refresh_from_db()
    assert old_project.catalog_version.code == "2026.1"
    assert old_project.controls.get(definition__key__code="AA-02").definition.title != "AA-02 v2"
    versions = {v["code"]: v for v in lead.get(f"{API}/versions").json()}
    assert versions["2026.1"]["projects_count"] == 1 and versions["2026.2"]["projects_count"] == 0
    # un censimento nuovo parte dalla versione più recente (default) e porta le nuove definizioni
    client = lead
    payload = {
        "name": "Nato su 2026.2", "change_office": str(registry["office"].pk),
        "first_verification_date": str(today.replace(year=today.year + 1)),
    }  # fmt: skip
    created = client.post("/api/v1/projects", payload, format="json")
    assert created.status_code == 201 and created.json()["catalog_version_code"] == "2026.2"
    assert Project.objects.get(code=created.json()["code"]).catalog_version.code == "2026.2"
    # e può anche scegliere esplicitamente la versione precedente (ancora pubblicata)
    old_id = versions["2026.1"]["id"]
    explicit = client.post("/api/v1/projects", {**payload, "name": "Esplicito", "catalog_version": old_id}, format="json")
    assert explicit.json()["catalog_version_code"] == "2026.1"


def test_r6_elimina_bozza_e_ritira_versione(lead):
    draft = make_draft(lead)
    assert lead.delete(f"{API}/versions/{draft['id']}").status_code == 204
    assert not CatalogVersion.objects.filter(code="2026.2").exists()
    assert ControlKey.objects.filter(code="AA-01").exists()  # le chiavi stabili restano
    only = next(v for v in lead.get(f"{API}/versions").json() if v["code"] == "2026.1")
    assert lead.post(f"{API}/versions/{only['id']}/retire").status_code == 400  # unica pubblicata
    draft = make_draft(lead)
    lead.patch(f"{API}/definitions/{defn(draft, 'AA-02')['id']}", {"title": "v2"}, format="json")
    lead.post(f"{API}/versions/{draft['id']}/publish", {"changelog": "v2"}, format="json")
    retired = lead.post(f"{API}/versions/{only['id']}/retire")
    assert retired.status_code == 200 and retired.json()["status"] == "RETIRED"
    assert [v["code"] for v in lead.get(f"{API}/versions?status=PUBLISHED").json()] == ["2026.2"]
