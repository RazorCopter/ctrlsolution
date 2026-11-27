"""Test API Audit (/api/v1/admin/audit) e tracciamento login/logout."""

from __future__ import annotations

import datetime as dt

import pytest
from django.utils import timezone

from core import roles
from core.models import AdminAuditEvent

pytestmark = pytest.mark.django_db
API = "/api/v1/admin/audit"


def test_audit_solo_admin(api, api_as):
    assert api.get(API).status_code == 401
    for role in (roles.SOLUTION_ARCHITECT, roles.LEAD_SOLUTION, roles.MONITORAGGIO):
        assert api_as(role).get(API).status_code == 403
    assert api_as(roles.ADMIN).get(API).status_code == 200


def test_audit_filtri_utente_periodo_e_azione(api_as, users):
    now = timezone.now()
    u_arch = users[roles.SOLUTION_ARCHITECT]
    u_lead = users[roles.LEAD_SOLUTION]

    e1 = AdminAuditEvent.record(
        "project.created", "Project", "p1", "SOL-2026-001", {"name": "Alfa"}, actor=u_arch
    )
    e2 = AdminAuditEvent.record(
        "session.executed", "VerificationSession", "s1", "SOL-2026-001 S1", actor=u_lead
    )
    e3 = AdminAuditEvent.record(
        "report.downloaded", "ReportSnapshot", "r1", "Report portafoglio", actor=u_arch
    )
    old_ts = now - dt.timedelta(days=10)
    AdminAuditEvent.objects.filter(pk=e1.pk).update(created_at=old_ts)
    AdminAuditEvent.objects.filter(pk=e2.pk).update(created_at=now - dt.timedelta(days=2))
    AdminAuditEvent.objects.filter(pk=e3.pk).update(created_at=now)

    client = api_as(roles.ADMIN)
    all_rows = client.get(API).json()["results"]
    assert [r["id"] for r in all_rows[:3]] == [e3.id, e2.id, e1.id]

    by_user = client.get(API, {"user": u_arch.pk}).json()["results"]
    assert {r["id"] for r in by_user} == {e1.id, e3.id}

    by_period = client.get(
        API,
        {
            "from": (timezone.localdate(now) - dt.timedelta(days=3)).isoformat(),
            "to": timezone.localdate(now).isoformat(),
        },
    ).json()["results"]
    assert {r["id"] for r in by_period} == {e2.id, e3.id}

    by_action = client.get(API, {"action": "report."}).json()["results"]
    assert [r["id"] for r in by_action] == [e3.id]

    by_q = client.get(API, {"q": "SOL-2026-001"}).json()["results"]
    assert {r["id"] for r in by_q} == {e1.id, e2.id}

    assert client.get(API, {"from": "2026-11-20", "to": "2026-11-10"}).status_code == 400
    assert client.get(API, {"from": "non-una-data"}).status_code == 400
    assert client.get(API, {"user": "abc"}).status_code == 400


def test_login_e_logout_registrati_in_audit(api, make_user):
    user = make_user("utente_audit", roles.SOLUTION_ARCHITECT)
    user.set_password("PasswordSicura-2026!")
    user.save()

    res = api.post(
        "/api/v1/auth/login",
        {"username": "utente_audit", "password": "PasswordSicura-2026!"},
        format="json",
    )
    assert res.status_code == 200
    login_ev = AdminAuditEvent.objects.filter(action="auth.login", actor=user).get()
    assert "password" not in str(login_ev.details).lower()

    out = api.post("/api/v1/auth/logout")
    assert out.status_code == 204
    assert AdminAuditEvent.objects.filter(action="auth.logout", actor=user).exists()
