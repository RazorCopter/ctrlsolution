"""M5 B2.2 · Amministrazione operativa, Blocco A: progetti (elimina/archivia), anagrafiche
(elimina quando non referenziate), accessi (sessioni revocate dalla disattivazione)."""

from __future__ import annotations

import datetime as dt

import pytest

from core import roles
from core.models import AdminAuditEvent
from domain import sessions as session_domain
from projects.models import Project

pytestmark = pytest.mark.django_db
API = "/api/v1"


# ── 1. Progetti: elimina/archivia ───────────────────────────────────────────


def test_progetto_senza_storico_e_eliminabile_solo_da_admin(api_as, project):
    non_admin = api_as(roles.LEAD_SOLUTION)
    response = non_admin.delete(f"{API}/projects/{project.pk}", {"reason": "creato per errore"}, format="json")
    assert response.status_code == 403

    admin = api_as(roles.ADMIN)
    detail = admin.get(f"{API}/projects/{project.pk}").json()
    assert detail["can_delete"] is True and detail["delete_blockers"] == []

    response = admin.delete(
        f"{API}/projects/{project.pk}",
        {"reason": "progetto duplicato per errore", "expected_version": detail["version"]},
        format="json",
    )
    assert response.status_code == 204
    assert not Project.objects.filter(pk=project.pk).exists()
    assert AdminAuditEvent.objects.filter(action="project.deleted", target_id=str(project.pk)).exists()


def test_eliminazione_rifiuta_senza_motivo_valido(api_as, project):
    admin = api_as(roles.ADMIN)
    detail = admin.get(f"{API}/projects/{project.pk}").json()
    response = admin.delete(
        f"{API}/projects/{project.pk}",
        {"reason": "no", "expected_version": detail["version"]},
        format="json",
    )
    assert response.status_code == 400
    assert Project.objects.filter(pk=project.pk).exists()


def test_progetto_con_sessione_eseguita_non_e_eliminabile_solo_archiviabile(api_as, project, today):
    admin = api_as(roles.ADMIN)
    first = project.sessions.get(seq=1)
    session_domain.execute_session(
        first, executed_date=today, next_verification_date=today + dt.timedelta(days=30), on=today
    )
    detail = admin.get(f"{API}/projects/{project.pk}").json()
    assert detail["can_delete"] is False
    assert any("eseguita" in b for b in detail["delete_blockers"])

    delete_resp = admin.delete(
        f"{API}/projects/{project.pk}",
        {"reason": "tentativo di eliminazione", "expected_version": detail["version"]},
        format="json",
    )
    assert delete_resp.status_code == 400
    assert Project.objects.filter(pk=project.pk).exists()

    archive_resp = admin.post(
        f"{API}/projects/{project.pk}/archive", {"reason": "progetto concluso, si conserva lo storico"}, format="json"
    )
    assert archive_resp.status_code == 200
    body = archive_resp.json()
    assert body["archived"] is True and body["archived_reason"]
    project.refresh_from_db()
    assert project.archived is True and project.managed_in_app is True


def test_archiviazione_e_riservata_ad_admin_e_reversibile(api_as, project):
    lead = api_as(roles.LEAD_SOLUTION)
    assert lead.post(f"{API}/projects/{project.pk}/archive", {"reason": "qualunque motivo valido"}, format="json").status_code == 403

    admin = api_as(roles.ADMIN)
    assert admin.post(f"{API}/projects/{project.pk}/archive", {"reason": "qualunque motivo valido"}, format="json").status_code == 200
    project.refresh_from_db()
    assert project.archived is True

    assert lead.post(f"{API}/projects/{project.pk}/unarchive", format="json").status_code == 403
    unarch = admin.post(f"{API}/projects/{project.pk}/unarchive", format="json")
    assert unarch.status_code == 200 and unarch.json()["archived"] is False


def test_progetti_archiviati_escono_dalle_viste_operative_e_dai_kpi(api_as, project):
    admin = api_as(roles.ADMIN)
    admin.post(f"{API}/projects/{project.pk}/archive", {"reason": "fuori dal perimetro corrente"}, format="json")

    elenco = admin.get(f"{API}/projects").json()
    codici = [p["code"] for p in elenco.get("results", elenco)]
    assert project.code not in codici

    elenco_con_archiviati = admin.get(f"{API}/projects?archived=true").json()
    codici_archiviati = [p["code"] for p in elenco_con_archiviati.get("results", elenco_con_archiviati)]
    assert project.code in codici_archiviati

    dashboard = admin.get(f"{API}/kpi/dashboard").json()
    assert project.code not in {p.get("code") for p in dashboard.get("by_project", [])}

    # Il dettaglio resta raggiungibile per id (non sparisce, solo fuori dalle viste operative).
    assert admin.get(f"{API}/projects/{project.pk}").status_code == 200


# ── 2. Anagrafiche: elimina quando non referenziato, disattiva altrimenti ──


def test_anagrafica_referenziata_si_disattiva_non_si_elimina(api_as, project):
    lead = api_as(roles.LEAD_SOLUTION)
    office_id = str(project.change_office_id)
    detail = lead.get(f"{API}/registry/offices/{office_id}").json()
    response = lead.delete(
        f"{API}/registry/offices/{office_id}", HTTP_IF_MATCH=f'W/"{office_id}-{detail["version"]}"'
    )
    assert response.status_code == 200
    body = response.json()
    assert body["deleted"] is False and body["deactivated"] is True
    assert any("project" in r.lower() for r in body["references"])

    still_there = lead.get(f"{API}/registry/offices/{office_id}").json()
    assert still_there["active"] is False  # disattivato, non eliminato: i riferimenti storici restano


def test_anagrafica_disattivata_esclusa_da_nuove_assegnazioni_ma_visibile(api_as, project):
    lead = api_as(roles.LEAD_SOLUTION)
    office_id = str(project.change_office_id)
    detail = lead.get(f"{API}/registry/offices/{office_id}").json()
    deactivate = lead.delete(
        f"{API}/registry/offices/{office_id}", HTTP_IF_MATCH=f'W/"{office_id}-{detail["version"]}"'
    )
    assert deactivate.status_code == 200 and deactivate.json()["deactivated"] is True

    attivi = lead.get(f"{API}/registry/offices?active=true").json()
    assert office_id not in {o["id"] for o in attivi}
    tutti = lead.get(f"{API}/registry/offices").json()
    assert office_id in {o["id"] for o in tutti}  # il riferimento storico resta visibile


# ── 3. Accessi: revoca/disattivazione applicata anche a sessioni già aperte ─


def test_disattivazione_blocca_subito_le_sessioni_gia_aperte(client, make_user):
    """Non `api_as`/APIClient di DRF Request-scoped: qui serve lo stesso client Django riusato
    su due richieste successive, per simulare una sessione browser già aperta."""
    target = make_user("utente.da.disattivare", roles.SOLUTION_ARCHITECT)
    client.force_login(target)
    assert client.get(f"{API}/auth/session").status_code == 200

    admin_user = make_user("admin.per.disattivazione", roles.ADMIN)
    from django.test import Client

    admin_client = Client()
    admin_client.force_login(admin_user)
    resp = admin_client.patch(
        f"{API}/admin/users/{target.pk}", {"is_active": False}, content_type="application/json"
    )
    assert resp.status_code == 200

    # La sessione del browser di `target` è ancora "viva" (cookie valido): la prossima richiesta
    # con quella stessa sessione deve essere rifiutata subito, non solo al prossimo login.
    # 401 (non più autenticato), non 403: `SessionAuthentication` di DRF già verifica `is_active`
    # a livello di autenticazione, prima ancora del controllo di permesso - difesa aggiuntiva in
    # `IsAuthenticatedRole` per ogni altro punto che non passi da quella stessa autenticazione.
    assert client.get(f"{API}/auth/session").status_code == 401
    assert client.get(f"{API}/projects").status_code == 401


def test_revoca_ruolo_si_applica_alla_richiesta_successiva(api_as, make_user):
    import json

    from django.contrib.auth.models import Group

    target = make_user("utente.da.revocare", roles.LEAD_SOLUTION)
    admin = api_as(roles.ADMIN)
    from rest_framework.test import APIClient

    target_client = APIClient()
    target_client.force_login(target)
    assert target_client.post(f"{API}/projects", {}, format="json").status_code in (400, 403)
    assert target_client.get(f"{API}/catalog/versions").status_code == 200

    resp = admin.patch(f"{API}/admin/users/{target.pk}", {"roles": []}, format="json")
    assert resp.status_code == 200
    assert not Group.objects.get(name=roles.LEAD_SOLUTION).user_set.filter(pk=target.pk).exists()

    # Nessuna capability residua sulla richiesta immediatamente successiva (nessuna cache).
    denied = target_client.post(f"{API}/catalog/versions", {"code": "x"}, format="json")
    assert denied.status_code == 403
    _ = json  # usato solo se servisse decodificare corpi JSON nelle asserzioni sopra
