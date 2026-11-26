"""Catalogo versionato 2026.1, regole R1/R6/R7 a livello di modello, anagrafiche API."""

from __future__ import annotations

import datetime as dt

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from assessments.models import ControlAssessment, Outcome, VerificationSession
from catalog.models import CatalogVersion, ControlDefinition, ControlKey
from catalog.seed import SEED_2026_1, ensure_catalog_2026_1
from core import roles
from core.models import KpiSettings
from projects.models import Project, ProjectControl
from registry.models import ChangeOffice, Supplier

pytestmark = pytest.mark.django_db


def test_catalogo_seed_2026_1_pubblicato():
    version = CatalogVersion.objects.get(code="2026.1")  # creato da post_migrate
    assert version.status == "PUBLISHED" and version.published_at
    defs = list(version.definitions.select_related("key").order_by("sort_order"))
    assert [d.key.code for d in defs] == [
        "AA-01", "AA-02", "AA-03", "AA-04", "AA-05", "AA-06", "DOC-01", "DOC-02",
        "PRE-01", "PRE-02", "PRE-03", "PRE-04", "PRE-05", "RES-01", "RES-02",
    ]  # fmt: skip
    assert sum(d.priority == "BLOCCANTE" for d in defs) == 8
    assert {d.scope for d in defs} == {"ADERENZA", "DOCUMENTALE", "PRESIDIO", "RESILIENZA"}
    # IL-004: DOC-01/DOC-02 sono PIA 02.05, tutti gli altri PIA 02.08
    assert {d.key.code: d.procedure_ref for d in defs} == {
        d.key.code: ("PIA 02.05" if d.key.code in ("DOC-01", "DOC-02") else "PIA 02.08") for d in defs
    }
    assert sum(d.procedure_ref == "PIA 02.05" for d in defs) == 2


def test_seed_idempotente_e_refusi_corretti():
    before = ControlDefinition.objects.count()
    ensure_catalog_2026_1()
    ensure_catalog_2026_1()
    assert ControlDefinition.objects.count() == before == 15
    assert CatalogVersion.objects.count() == 1
    text = " ".join(d.full_text for d in SEED_2026_1)
    for typo in ("Patten", "predisponsto", "evidenzA", "atttivato", "incidend", "inftrastrutturale"):
        assert typo not in text
    assert "Pattern" in text and "evidenza" in text and "infrastrutturale" in text


def test_r6_catalogo_pubblicato_immutabile():
    definition = ControlDefinition.objects.get(key__code="AA-01")
    definition.title = "Modificato"
    with pytest.raises(ValidationError):
        definition.save()
    with pytest.raises(ValidationError):
        definition.delete()
    with pytest.raises(ValidationError):
        ControlDefinition.objects.create(
            catalog_version=definition.catalog_version,
            key=ControlKey.objects.create(code="XX-99"),
            title="x", full_text="x", scope="PRESIDIO", priority="BLOCCANTE",
        )  # fmt: skip


def test_r6_nuova_versione_in_bozza_modificabile_e_pubblicabile():
    v2 = CatalogVersion.objects.create(code="2026.2", changelog="Nuovo controllo")
    with pytest.raises(ValidationError):
        v2.publish()  # vuota
    definition = ControlDefinition.objects.create(
        catalog_version=v2, key=ControlKey.objects.get(code="AA-01"),
        title="AA-01 v2", full_text="testo", scope="ADERENZA", priority="BLOCCANTE", sort_order=1,
    )  # fmt: skip
    definition.title = "AA-01 v2 modificato"
    definition.save()
    v2.publish()
    assert v2.status == "PUBLISHED"
    # la v2026.1 non è stata toccata e l'identità (ControlKey) è stabile fra le versioni
    assert ControlDefinition.objects.filter(key__code="AA-01").count() == 2
    with pytest.raises(ValidationError):
        v2.publish()


@pytest.fixture
def project(db):
    return Project.objects.create(
        code="SOL-2026-900", name="Prova", catalog_version=CatalogVersion.objects.get(code="2026.1")
    )


def test_r1_sessione_futura_non_eseguibile(project):
    tomorrow = dt.date.today() + dt.timedelta(days=1)
    with pytest.raises(ValidationError):
        VerificationSession.objects.create(
            project=project, seq=1, status="ESEGUITA", executed_date=tomorrow
        )
    session = VerificationSession(project=project, seq=1, status="ESEGUITA", executed_date=tomorrow)
    with pytest.raises(ValidationError):
        session.full_clean()
    # senza data di esecuzione il vincolo DB blocca comunque
    with pytest.raises(IntegrityError), transaction.atomic():
        VerificationSession.objects.create(project=project, seq=2, status="ESEGUITA")
    ok = VerificationSession.objects.create(
        project=project, seq=3, status="PIANIFICATA", planned_date=tomorrow
    )
    assert ok.reference_date == tomorrow


def test_r7_non_applicabile_richiede_motivo(project):
    definition = ControlDefinition.objects.get(key__code="AA-01")
    with pytest.raises(IntegrityError), transaction.atomic():
        ProjectControl.objects.create(project=project, definition=definition, applicable=False)
    control = ProjectControl.objects.create(
        project=project, definition=definition, applicable=False, na_reason="Fuori perimetro"
    )
    session = VerificationSession.objects.create(project=project, seq=1, status="PIANIFICATA")
    assessment = ControlAssessment(session=session, project_control=control, outcome=Outcome.NON_APPLICABILE)
    with pytest.raises(ValidationError):
        assessment.full_clean()
    assessment.note = "Non in scope"
    assessment.full_clean()


def test_tracked_model_version_e_created_by(db):
    from django.contrib.auth.models import User

    from core.current_user import acting_as

    user = User.objects.create_user("autore", password="x" * 12)
    with acting_as(user):
        supplier = Supplier.objects.create(name="ACME")
    assert supplier.created_by == user and supplier.version == 1
    supplier.name = "ACME Spa"
    supplier.save()
    assert supplier.version == 2
    assert supplier.history.count() == 2  # audit storico


def test_vincolo_ufficio_interno_senza_fornitore(db):
    supplier = Supplier.objects.create(name="ACME")
    with pytest.raises(IntegrityError), transaction.atomic():
        ChangeOffice.objects.create(name="Ufficio X", kind="INTERNO", supplier=supplier)


def test_parametri_kpi_default():
    k = KpiSettings.get_solo()
    assert (k.weight_blocking, k.weight_non_blocking, k.readiness_days, k.coverage_days) == (2, 1, 30, 45)
    assert KpiSettings.objects.count() == 1


def test_api_anagrafiche_lock_ottimistico_e_disattivazione(api_as):
    lead = api_as(roles.LEAD_SOLUTION)
    created = lead.post("/api/v1/registry/persons", {"full_name": "Mario Rossi", "kind": "PM"}, format="json")
    assert created.status_code == 201
    pk, version = created.json()["id"], created.json()["version"]
    assert lead.patch(f"/api/v1/registry/persons/{pk}", {"email": "m@x.it"}, format="json").status_code == 428
    ok = lead.patch(
        f"/api/v1/registry/persons/{pk}", {"email": "m@x.it", "expected_version": version}, format="json"
    )
    assert ok.status_code == 200 and ok.json()["email"] == "m@x.it"
    stale = lead.patch(
        f"/api/v1/registry/persons/{pk}", {"email": "n@x.it", "expected_version": version}, format="json"
    )
    assert stale.status_code == 409
    current = ok.json()["version"]
    # M5 B2.2: una Persona non referenziata da nulla viene eliminata davvero, non solo disattivata.
    deleted = lead.delete(f"/api/v1/registry/persons/{pk}", HTTP_IF_MATCH=f'W/"{pk}-{current}"')
    assert deleted.status_code == 200
    body = deleted.json()
    assert body == {"deleted": True, "deactivated": False, "references": []}
    assert lead.get(f"/api/v1/registry/persons/{pk}").status_code == 404


def test_api_catalogo_sola_lettura(api_as):
    client = api_as(roles.MONITORAGGIO)
    body = client.get("/api/v1/catalog/versions").json()
    assert [v["code"] for v in body] == ["2026.1"] and len(body[0]["definitions"]) == 15
    # in sola lettura per chi non ha `catalog.manage` (l'editor in bozza è coperto da test_m2b_r6)
    assert client.post("/api/v1/catalog/versions", {"code": "2026.2"}, format="json").status_code == 403
    assert api_as(roles.SOLUTION_ARCHITECT).post("/api/v1/catalog/versions", {"code": "2026.2"}, format="json").status_code == 403


@pytest.mark.xlsx
def test_api_progetti_e_decisione_anomalia(api_as, imported):
    body = api_as(roles.MONITORAGGIO).get("/api/v1/projects").json()
    assert len(body["results"]) == 15
    admin = api_as(roles.ADMIN)
    anomaly = admin.get("/api/v1/imports/anomalies?rule=IMP-08").json()["results"][0]
    done = admin.patch(
        f"/api/v1/imports/anomalies/{anomaly['id']}",
        {"decision": "ACCETTA", "decision_note": "ok", "expected_version": anomaly["version"]},
        format="json",
    )
    assert done.status_code == 200 and done.json()["decision"] == "ACCETTA"
    from core.models import AdminAuditEvent
    from imports.models import ImportAnomaly

    row = ImportAnomaly.objects.get(pk=anomaly["id"])
    assert row.decided_by.username == "u_admin" and row.decided_at
    assert AdminAuditEvent.objects.filter(action="import.anomaly_decision").exists()
    # i campi originali dell'anomalia non sono modificabili
    again = admin.patch(
        f"/api/v1/imports/anomalies/{anomaly['id']}",
        {"message": "manomesso", "expected_version": row.version},
        format="json",
    )
    assert again.status_code == 200 and ImportAnomaly.objects.get(pk=anomaly["id"]).message != "manomesso"
