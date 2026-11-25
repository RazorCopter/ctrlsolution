"""M3 · Blocco 2: API del cruscotto KPI e dei parametri KPI."""

from __future__ import annotations

import datetime as dt

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from assessments.models import Outcome
from core import roles
from core.models import AdminAuditEvent, KpiSettings
from domain import census, governance
from domain import sessions as sd
from registry.models import ChangeOffice

pytestmark = pytest.mark.django_db
API = "/api/v1/kpi"
D = dt.timedelta


def by_code(session):
    return {
        a.project_control.definition.key.code: a
        for a in session.assessments.select_related("project_control__definition__key")
    }


def evaluate(project, today, outcomes=None, due=None):
    """Valuta ed esegue la prima sessione: tutto Conforme tranne `outcomes` {codice: esito}."""
    first = project.sessions.get(seq=1)
    items = []
    for code, a in by_code(first).items():
        if a.outcome == Outcome.NON_APPLICABILE:
            continue
        item = {"id": a.pk, "outcome": (outcomes or {}).get(code, Outcome.CONFORME), "note": "x"}
        if due and code in due:
            item["due_date"] = due[code]
        items.append(item)
    sd.save_assessments(first, items)
    return sd.execute_session(first, executed_date=today, next_verification_date=today + D(days=30), on=today)


@pytest.fixture
def scenario(census_data, registry, today, users):
    """3 progetti, 2 uffici, 2 architetti: IAA 100,00 · 84,62 · 84,62 → banca 89,74."""
    office2 = ChangeOffice.objects.create(name="Ufficio Due", kind="INTERNO")
    lead, architect = users[roles.LEAD_SOLUTION], users[roles.SOLUTION_ARCHITECT]
    pa = census.create_project(census_data(name="PA"))
    pb = census.create_project(census_data(name="PB", change_office=office2, owner=lead))
    pc = census.create_project(census_data(name="PC"))
    evaluate(pa, today)
    evaluate(pb, today, {"AA-02": Outcome.DA_REVISIONARE, "DOC-01": Outcome.NON_CONFORME}, due={"DOC-01": today + D(days=20)})
    evaluate(pc, today, {"AA-03": Outcome.DA_REVISIONARE, "AA-04": Outcome.DA_REVISIONARE})
    return {"pa": pa, "pb": pb, "pc": pc, "office1": registry["office"], "office2": office2, "lead": lead, "architect": architect}


def get(client, **params):
    return client.get(f"{API}/dashboard", params)


# ── Contenuto e formato ────────────────────────────────────────────────────


def test_dashboard_valori_e_formato(api_as, scenario, today):
    response = get(api_as(roles.MONITORAGGIO), as_of=today.isoformat())
    assert response.status_code == 200
    body = response.json()
    cards = body["cards"]
    assert cards["iaa_banca"]["value"] == "89.74" and cards["iaa_banca"]["projects_with_iaa"] == 3  # percentuale, 2 decimali
    assert isinstance(cards["iaa_banca"]["value"], str)  # mai float
    assert cards["projects"] == {"total": 3, "without_sessions": 0}
    assert cards["blocking"] == {"total": 2, "non_conformi": 0, "da_revisionare": 2, "projects": 2}
    assert cards["coverage"]["covered"] == 3 and cards["coverage"]["pct"] == "100.0"
    # go-live a +90 gg (censimento): PA verde; PB e PC hanno bloccanti aperti oltre la soglia -> arancione
    assert cards["at_risk"] == {"red": 0, "orange": 2, "green": 1, "without_golive": 0, "projects": 3}
    assert body["as_of"] == today.isoformat() and body["applied"]["preset"] == "365"
    assert body["ranking"][0]["code"] == "SOL-2026-002"  # dal peggiore (84,62), a parità per codice
    assert {r["iaa"] for r in body["ranking"]} == {"100.00", "84.62"}
    pb = next(r for r in body["ranking"] if r["name"] == "PB")
    assert pb["blocking_open"] == 1 and pb["blocking_non_conformi"] == 0 and pb["readiness"]["state"] == "ARANCIONE" and pb["readiness"]["golive_missing"] is False
    assert {o["name"] for o in body["options"]["offices"]} == {"Ufficio Prova", "Ufficio Due"}
    assert {a["name"] for a in body["options"]["architects"]} == {"u_lead_solution", "u_solution_architect"}
    doc01 = next(c for c in body["critical_controls"] if c["code"] == "DOC-01")
    assert (doc01["applicable"], doc01["non_conformi"], doc01["da_revisionare"], doc01["critical_pct"]) == (3, 1, 0, "33.33")
    assert body["by_scope"]["DOCUMENTALE"] == "83.33"
    assert body["aging"]["episodes"] == 1 and body["aging"]["open"] == 1 and body["aging"]["mean_days"] == "0.0"


def test_tutti_i_ruoli_leggono_e_l_anonimo_no(api_as, client, scenario, today):
    assert client.get(f"{API}/dashboard").status_code in (401, 403)
    assert client.get(f"{API}/settings").status_code in (401, 403)
    for role in roles.ALL_ROLES:
        assert get(api_as(role), as_of=today.isoformat()).status_code == 200


# ── Filtri ─────────────────────────────────────────────────────────────────


def test_filtri_stato_ufficio_architetto(api_as, scenario, today):
    client = api_as(roles.LEAD_SOLUTION)
    only = lambda **p: get(client, as_of=today.isoformat(), **p).json()  # noqa: E731
    office2 = only(office=str(scenario["office2"].pk))
    assert office2["cards"]["projects"]["total"] == 1 and office2["cards"]["iaa_banca"]["value"] == "84.62"
    by_lead = only(architect=str(scenario["lead"].pk))
    assert [r["name"] for r in by_lead["ranking"]] == ["PB"]
    assert only(architect=f"{scenario['lead'].pk},{scenario['architect'].pk}")["cards"]["projects"]["total"] == 3
    assert only(status="SOSPESO")["cards"]["projects"]["total"] == 0
    assert only(status="SOSPESO")["cards"]["iaa_banca"]["value"] is None  # nessun dato: n.d., non zero
    assert only(status="ATTIVO,SOSPESO")["cards"]["projects"]["total"] == 3
    assert only()["applied"]["statuses"] == ["ATTIVO", "IN_CHIUSURA", "SOSPESO"]  # perimetro di default (A1)


def test_filtri_ambito_e_priorita_restringono_il_calcolo(api_as, scenario, today):
    client = api_as(roles.MONITORAGGIO)
    doc = get(client, as_of=today.isoformat(), scope="DOCUMENTALE").json()
    assert doc["cards"]["iaa_banca"]["value"] == "83.33"  # PB: DOC-01 NC → 50%; PA e PC 100%
    assert set(doc["by_scope"]) == {"DOCUMENTALE"} and doc["cards"]["blocking"]["total"] == 0
    assert {c["scope"] for c in doc["critical_controls"]} == {"DOCUMENTALE"}
    blocking = get(client, as_of=today.isoformat(), priority="BLOCCANTE").json()
    assert blocking["cards"]["iaa_banca"]["value"] == "88.89"  # (100 + 5/6 + 5/6) / 3
    assert {c["priority"] for c in blocking["critical_controls"]} == {"BLOCCANTE"}


def test_validazione_parametri(api_as, scenario, today):
    client = api_as(roles.MONITORAGGIO)
    for params in (
        {"office": "non-un-uuid"}, {"architect": "x"}, {"status": "BOH"}, {"scope": "BOH"}, {"priority": "BOH"},
        {"preset": "7"}, {"as_of": "ieri"},
    ):  # fmt: skip
        assert get(client, **params).status_code == 400, params
    future = get(client, as_of=(today + D(days=1)).isoformat())
    assert future.status_code == 400 and future.json()["code"] == "regola-r1"
    assert get(client, preset="custom").status_code == 400
    assert get(client, **{"as_of": today.isoformat(), "from": (today + D(days=0)).isoformat(), "preset": "custom"}).status_code == 200
    late = client.get(f"{API}/dashboard", {"as_of": "2026-03-01", "from": "2026-03-02"})
    assert late.status_code == 400 and "iniziale" in late.json()["detail"]


def test_periodo_preset_e_from_solo_per_trend_e_flussi(api_as, scenario, today):
    client = api_as(roles.MONITORAGGIO)
    for preset, days in (("30", 30), ("90", 90), ("365", 365)):
        body = get(client, as_of=today.isoformat(), preset=preset).json()
        assert body["from"] == (today - D(days=days)).isoformat()
    assert get(client, as_of=today.isoformat(), preset="ytd").json()["from"] == f"{today.year}-01-01"
    custom = get(client, as_of=today.isoformat(), **{"from": (today - D(days=10)).isoformat()}).json()
    assert custom["applied"]["preset"] == "custom" and custom["from"] == (today - D(days=10)).isoformat()
    wide, narrow = (get(client, as_of=today.isoformat(), preset=p).json() for p in ("365", "30"))
    for key in ("iaa_banca", "blocking", "coverage", "at_risk", "projects"):
        assert wide["cards"][key] == narrow["cards"][key]  # A8: gli indicatori di stato fotografano `to`
    assert len(narrow["trend"]) < len(wide["trend"])
    past = get(client, as_of=(today - D(days=1)).isoformat()).json()
    assert past["cards"]["projects"]["total"] == 3 and past["cards"]["iaa_banca"]["value"] is None  # nessuna sessione ≤ ieri


def test_as_of_nel_passato_ignora_le_sessioni_successive(api_as, scenario, today):
    body = get(api_as(roles.MONITORAGGIO), as_of=(today - D(days=1)).isoformat()).json()
    assert [r["last_date"] for r in body["ranking"]] == [None, None, None] and body["heatmap"]["projects"] == []


# ── Drill-down ─────────────────────────────────────────────────────────────


def test_drill_down_verso_progetti_e_sessioni(api_as, scenario, today):
    client = api_as(roles.MONITORAGGIO)
    body = get(client, as_of=today.isoformat()).json()
    code = body["heatmap"]["projects"][0]
    session = client.get(f"/api/v1/sessions/{body['heatmap']['sessions'][code]}")
    assert session.status_code == 200 and session.json()["project"]["code"] == code
    assert client.get(f"/api/v1/projects/{body['heatmap']['project_ids'][code]}").json()["code"] == code
    detail = body["blocking_detail"]
    assert {(b["project"], b["code"], b["outcome"]) for b in detail} == {
        ("SOL-2026-002", "AA-02", "DA_REVISIONARE"), ("SOL-2026-003", "AA-03", "DA_REVISIONARE"),
    }  # fmt: skip
    assert client.get(f"/api/v1/projects/{detail[0]['project_id']}").status_code == 200
    assert {r["id"] for r in body["ranking"]} >= {d["project_id"] for d in detail}
    cell = body["heatmap"]["cells"]["SOL-2026-002"]
    assert cell["AA-02"] == "DA_REVISIONARE" and cell["DOC-01"] == "NON_CONFORME" and cell["RES-01"] == "NON_APPLICABILE"


def test_debiti_e_board_nel_cruscotto(api_as, scenario, today, registry):
    pb = scenario["pb"]
    first = pb.sessions.get(seq=2)  # sessione successiva pianificata (copia-avanti)
    a = by_code(first)["DOC-01"]
    governance.create_debt(pb, a.project_control.definition.key, owner=registry["pm"], due_date=today + D(days=40), assessment=a)
    body = get(api_as(roles.MONITORAGGIO), as_of=today.isoformat()).json()
    assert body["cards"]["debts"] == {"open": 1, "overdue": 0}
    assert body["debts_board"]["created"] == 1 and body["debts_board"]["board"]["IN_ATTESA"] == 0


# ── Prestazioni ────────────────────────────────────────────────────────────


def test_numero_di_query_fisso_al_crescere_dei_progetti(api_as, scenario, census_data, today):
    client = api_as(roles.MONITORAGGIO)
    with CaptureQueriesContext(connection) as small:
        assert get(client, as_of=today.isoformat()).status_code == 200
    for i in range(4):
        evaluate(census.create_project(census_data(name=f"Extra {i}")), today)
    with CaptureQueriesContext(connection) as large:
        body = get(client, as_of=today.isoformat()).json()
    assert body["cards"]["projects"]["total"] == 7
    assert len(large) == len(small) and len(large) <= 20


# ── Parametri KPI ──────────────────────────────────────────────────────────


def test_parametri_lettura_e_permessi_di_modifica(api_as):
    for role in roles.ALL_ROLES:
        body = api_as(role).get(f"{API}/settings").json()
        assert (body["weight_blocking"], body["weight_non_blocking"], body["readiness_days"], body["coverage_days"]) == (2, 1, 30, 45)
    version = api_as(roles.ADMIN).get(f"{API}/settings").json()["version"]
    for role in (roles.LEAD_SOLUTION, roles.SOLUTION_ARCHITECT, roles.MONITORAGGIO):
        denied = api_as(role).patch(f"{API}/settings", {"readiness_days": 10, "expected_version": version}, format="json")
        assert denied.status_code == 403
    assert KpiSettings.get_solo().readiness_days == 30


def test_parametri_validazione_lock_e_audit(api_as):
    admin = api_as(roles.ADMIN)
    version = admin.get(f"{API}/settings").json()["version"]
    assert admin.patch(f"{API}/settings", {"readiness_days": 10}, format="json").status_code == 428
    assert admin.patch(f"{API}/settings", {"readiness_days": 10, "expected_version": version + 5}, format="json").status_code == 409
    for bad in ({"readiness_days": 0}, {"coverage_days": 400}, {"weight_blocking": 0}, {"weight_non_blocking": 11}, {"weight_blocking": "x"}):
        assert admin.patch(f"{API}/settings", {**bad, "expected_version": version}, format="json").status_code == 400, bad
    ok = admin.patch(f"{API}/settings", {"readiness_days": 14, "weight_blocking": 3, "expected_version": version}, format="json")
    assert ok.status_code == 200
    body = ok.json()
    assert (body["readiness_days"], body["weight_blocking"], body["coverage_days"]) == (14, 3, 45)
    assert body["version"] == version + 1 and body["updated_by"] == "u_admin"
    event = AdminAuditEvent.objects.get(action="kpi.settings_changed")
    assert event.details["changes"] == {"readiness_days": {"from": 30, "to": 14}, "weight_blocking": {"from": 2, "to": 3}}
    # stesso valore: nessun cambio, nessuna versione, nessun audit
    same = admin.patch(f"{API}/settings", {"readiness_days": 14, "expected_version": body["version"]}, format="json").json()
    assert same["version"] == body["version"] and AdminAuditEvent.objects.filter(action="kpi.settings_changed").count() == 1
    assert admin.patch(f"{API}/settings", {"readiness_days": 15, "expected_version": version}, format="json").status_code == 409  # versione vecchia


def test_i_parametri_cambiano_i_risultati(api_as, scenario, today):
    admin, monitor = api_as(roles.ADMIN), api_as(roles.MONITORAGGIO)
    before = get(monitor, as_of=today.isoformat()).json()
    pb_before = next(r for r in before["ranking"] if r["name"] == "PB")
    version = admin.get(f"{API}/settings").json()["version"]
    assert admin.patch(
        f"{API}/settings", {"weight_blocking": 5, "coverage_days": 1, "expected_version": version}, format="json"
    ).status_code == 200  # fmt: skip
    after = get(monitor, as_of=today.isoformat()).json()
    pb_after = next(r for r in after["ranking"] if r["name"] == "PB")
    assert after["applied"]["weight_blocking"] == 5 and after["applied"]["coverage_days"] == 1
    assert pb_after["iaa_weighted"] != pb_before["iaa_weighted"] and pb_after["iaa"] == pb_before["iaa"]  # solo il ponderato
    assert after["cards"]["iaa_banca"] == before["cards"]["iaa_banca"]
    # coperture a 1 giorno: le sessioni di oggi sono ancora coperte; da domani no
    assert after["cards"]["coverage"]["covered"] == 3
    tomorrow_cov = kpi_coverage_after(scenario, today)
    assert tomorrow_cov == 0


def kpi_coverage_after(scenario, today):
    """Copertura con coverage_days=1 calcolata direttamente a due giorni dall'ultima sessione."""
    from domain import kpi

    views = kpi.perimeter(kpi.load_portfolio(), today + D(days=2), kpi.Filters())
    return kpi.coverage(views, today + D(days=2), kpi.KpiParams.from_settings())["covered"]


# ── Dati reali ─────────────────────────────────────────────────────────────


@pytest.mark.xlsx
def test_api_sui_dati_reali(api_as, imported, as_of):
    client = api_as(roles.MONITORAGGIO)
    body = get(client, as_of=as_of.isoformat(), preset="365").json()
    assert body["cards"]["iaa_banca"]["value"] == "65.91" and body["cards"]["iaa_banca"]["pooled"] == "56.21"
    assert body["cards"]["blocking"] == {"total": 33, "non_conformi": 2, "da_revisionare": 31, "projects": 9}
    assert body["cards"]["at_risk"]["without_golive"] == 15 and body["cards"]["at_risk"]["red"] == 0
    assert {g["name"]: g["iaa"] for g in body["by_office"]} == {
        "Data & BI": "76.13", "Gestione Canali": "72.62", "Canali Diretti IT": "66.67", "Rete di Vendita IT": "53.33",
    }  # fmt: skip
    doc01 = next(c for c in body["critical_controls"] if c["code"] == "DOC-01")
    assert (doc01["critical"], doc01["applicable"], doc01["non_conformi"], doc01["da_revisionare"], doc01["not_applicable"]) == (11, 12, 4, 7, 3)
    assert body["aging"]["mean_days"] == "86.2" and body["aging"]["median_days"] == "68.0"
    assert body["trend"][-1] == {**body["trend"][-1], "date": as_of.isoformat(), "projects": 15, "iaa": "65.91"}
    data_bi = next(o["id"] for o in body["options"]["offices"] if o["name"] == "Data & BI")
    filtered = get(client, as_of=as_of.isoformat(), office=data_bi).json()
    assert filtered["cards"]["projects"]["total"] == 6 and filtered["cards"]["iaa_banca"]["value"] == "76.13"
    past = get(client, as_of="2026-09-30").json()
    assert past["cards"]["iaa_banca"]["value"] == "64.00" and sum(1 for r in past["ranking"] if r["last_date"]) == 5
