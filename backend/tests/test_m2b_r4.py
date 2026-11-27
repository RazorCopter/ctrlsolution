"""M2b · R4: debiti tecnici, escalation Board, scadenzario dei rientri."""

from __future__ import annotations

import datetime as dt

import pytest

from assessments.models import BoardDecision, Outcome, TechnicalDebt
from catalog.models import ControlKey
from core import roles
from core.exceptions import RuleViolation
from core.models import AdminAuditEvent
from domain import governance
from domain import sessions as sd
from registry.models import Person

pytestmark = pytest.mark.django_db
D = dt.timedelta
API = "/api/v1"


def rows(session):
    return {
        a.project_control.definition.key.code: a
        for a in session.assessments.select_related("project_control__definition__key")
    }


def set_outcome(session, code, outcome, **extra):
    a = rows(session)[code]
    sd.save_assessments(session, [{"id": a.pk, "outcome": outcome, "note": "x", **extra}])
    return rows(session)[code]


def execute(session, today):
    return sd.execute_session(
        session, executed_date=today, next_verification_date=today + D(days=30), on=today
    )


@pytest.fixture
def owner(registry):
    return registry["pm"]


@pytest.fixture
def first(project):
    return project.sessions.get(seq=1)


# ── R4 al momento dell'esecuzione ──────────────────────────────────────────


def test_r4_bloccante_non_conforme_richiede_escalation_board(first, today):
    a = set_outcome(first, "AA-02", Outcome.NON_CONFORME)  # BLOCCANTE
    with pytest.raises(RuleViolation) as exc:
        execute(first, today)
    assert exc.value.error_code == "regola-r4" and "AA-02" in str(exc.value.detail)
    assert "Board" in str(exc.value.detail)
    decision = governance.escalate(a)
    assert decision.status == BoardDecision.Status.IN_ATTESA  # basta «almeno IN_ATTESA»
    done, _ = execute(first, today)
    assert done.status == "ESEGUITA"


def test_r4_non_bloccante_richiede_debito_valido_o_data_di_rientro(first, today, owner):
    a = set_outcome(first, "DOC-01", Outcome.NON_CONFORME)  # NON BLOCCANTE
    with pytest.raises(RuleViolation) as exc:
        execute(first, today)
    assert "DOC-01" in str(exc.value.detail) and "debito" in str(exc.value.detail)
    # un debito chiuso non conta
    debt = governance.create_debt(
        first.project, a.project_control.definition.key, owner=owner, due_date=today + D(days=20), assessment=a
    )
    governance.close_debt(debt)
    type(a).objects.filter(pk=a.pk).update(due_date=None)  # il debito creava anche il rientro
    with pytest.raises(RuleViolation):
        execute(first, today)
    # la sola data di rientro sull'esito basta
    type(a).objects.filter(pk=a.pk).update(technical_debt=None, due_date=today + D(days=15))
    done, _ = execute(first, today)
    assert done.status == "ESEGUITA"


def test_r4_debito_con_owner_e_scadenza(first, today, owner):
    a = set_outcome(first, "DOC-02", Outcome.NON_CONFORME)
    debt = governance.create_debt(
        first.project, a.project_control.definition.key, owner=owner, due_date=today + D(days=45),
        external_id="#310001", description="TF100 mancante", assessment=a,
    )  # fmt: skip
    assert governance.r4_gaps(first) == []
    _, upcoming = execute(first, today)
    # la copia-avanti porta con sé il debito: la sessione successiva è già in regola
    assert rows(upcoming)["DOC-02"].technical_debt_id == debt.pk
    assert governance.r4_gaps(upcoming) == []


def test_r4_da_revisionare_e_conformi_non_richiedono_governance(first, today):
    set_outcome(first, "AA-02", Outcome.DA_REVISIONARE)  # BLOCCANTE ma solo «da revisionare»
    set_outcome(first, "AA-03", Outcome.CONFORME)
    assert governance.r4_gaps(first) == []
    execute(first, today)


def test_r4_gaps_in_dettaglio_sessione(api_as, first):
    set_outcome(first, "AA-02", Outcome.NON_CONFORME)
    body = api_as(roles.SOLUTION_ARCHITECT).get(f"{API}/sessions/{first.pk}").json()
    assert [(g["code"], g["need"]) for g in body["r4_gaps"]] == [("AA-02", "board")]


# ── Debiti ─────────────────────────────────────────────────────────────────


def test_debito_validazioni(first, today, owner):
    a = rows(first)["AA-04"]
    key = a.project_control.definition.key
    project = first.project
    with pytest.raises(RuleViolation):
        governance.create_debt(project, key, owner=None, due_date=today + D(days=5))
    with pytest.raises(RuleViolation):
        governance.create_debt(project, key, owner=owner, due_date=None)
    with pytest.raises(RuleViolation):
        governance.create_debt(project, key, owner=owner, due_date=today - D(days=1))
    debt = governance.create_debt(project, key, owner=owner, due_date=today + D(days=5), external_id="#1")
    # lo stesso controllo non genera un secondo debito aperto: si aggiorna quello esistente
    again = governance.create_debt(project, key, owner=owner, due_date=today + D(days=9), description="agg.")
    assert again.pk == debt.pk and again.due_date == today + D(days=9)
    assert TechnicalDebt.objects.filter(project=project).count() == 1
    other = ControlKey.objects.get(code="AA-05")
    with pytest.raises(RuleViolation):  # identificativo duplicato nel progetto
        governance.create_debt(project, other, owner=owner, due_date=today + D(days=5), external_id="#1")
    assert AdminAuditEvent.objects.filter(action="debt.created").count() == 1


def test_debito_non_si_collega_a_sessione_eseguita(first, today, owner):
    a = rows(first)["AA-04"]
    done, _ = execute(first, today)
    with pytest.raises(RuleViolation) as exc:
        governance.create_debt(
            first.project, a.project_control.definition.key, owner=owner, due_date=today + D(days=9),
            assessment=rows(done)["AA-04"],
        )  # fmt: skip
    assert "nuova sessione" in str(exc.value.detail)


def test_debito_aggiorna_e_chiude(first, today, owner):
    key = ControlKey.objects.get(code="AA-05")
    debt = governance.create_debt(first.project, key, owner=owner, due_date=today + D(days=9))
    with pytest.raises(RuleViolation):
        governance.update_debt(debt, {"due_date": today - D(days=2)}, on=today)
    governance.update_debt(debt, {"due_date": today + D(days=40), "external_id": "#77"}, on=today)
    debt.refresh_from_db()
    assert debt.due_date == today + D(days=40) and debt.external_id == "#77"
    governance.close_debt(debt, "rientrato")
    debt.refresh_from_db()
    assert debt.status == "CHIUSO" and debt.closed_at and "rientrato" in debt.description
    with pytest.raises(RuleViolation):
        governance.close_debt(debt)
    assert AdminAuditEvent.objects.filter(action="debt.closed").exists()


# ── Board ──────────────────────────────────────────────────────────────────


def test_board_solo_bloccanti_e_riuso_della_decisione(first, today):
    with pytest.raises(RuleViolation):
        governance.escalate(rows(first)["AA-01"])  # NON BLOCCANTE
    a = set_outcome(first, "AA-02", Outcome.NON_CONFORME)
    decision = governance.escalate(a, "motivazione")
    assert governance.escalate(a).pk == decision.pk and BoardDecision.objects.count() == 1
    _, upcoming = execute(first, today)
    nxt = rows(upcoming)["AA-02"]
    assert nxt.board_escalation_id == decision.pk  # copia-avanti
    assert governance.escalate(nxt).pk == decision.pk  # nessuna escalation doppia


def test_board_decisione_regole(first, today):
    a = set_outcome(first, "AA-02", Outcome.NON_CONFORME)
    decision = governance.escalate(a)
    with pytest.raises(RuleViolation):  # la deroga approvata richiede un riferimento
        governance.decide_board(decision, "APPROVATA_DEROGA", on=today)
    with pytest.raises(RuleViolation):
        governance.decide_board(decision, "APPROVATA_DEROGA", reference="V1", decision_date=today + D(days=1), on=today)
    with pytest.raises(RuleViolation):
        governance.decide_board(decision, "IN_ATTESA", on=today)
    governance.decide_board(decision, "APPROVATA_DEROGA", reference="Verbale Board 12/2026", on=today)
    decision.refresh_from_db()
    assert decision.status == "APPROVATA_DEROGA" and decision.decision_date == today
    # IL-030: una decisione presa si può modificare, ma solo con un motivo, e lascia l'audit prima/dopo
    with pytest.raises(RuleViolation) as exc:
        governance.decide_board(decision, "RESPINTA", on=today)
    assert "motivo" in str(exc.value.detail)
    governance.decide_board(decision, "RESPINTA", notes="revoca", reason="Il Board ha ritirato la deroga", on=today)
    decision.refresh_from_db()
    assert decision.status == "RESPINTA" and decision.reference == ""
    event = AdminAuditEvent.objects.get(action="board.decision_changed")
    assert event.details["reason"] == "Il Board ha ritirato la deroga"
    assert event.details["before"]["status"] == "APPROVATA_DEROGA"
    assert event.details["before"]["reference"] == "Verbale Board 12/2026" and event.details["status"] == "RESPINTA"
    assert decision.history.count() >= 3  # storico del modello: escalation, decisione, modifica    # una decisione respinta non si riusa: una nuova escalation crea una nuova richiesta
    other = governance.escalate(set_outcome(first, "AA-03", Outcome.NON_CONFORME))
    governance.decide_board(other, "RESPINTA", notes="non motivata", on=today)
    again = governance.escalate(rows(first)["AA-03"])
    assert again.pk != other.pk and again.status == "IN_ATTESA"


# ── Scadenzario ────────────────────────────────────────────────────────────


def test_scadenzario_raggruppa_per_scadenza(first, today, owner):
    project = first.project
    keys = {c: ControlKey.objects.get(code=c) for c in ("AA-04", "AA-05", "AA-06", "DOC-01")}
    governance.create_debt(project, keys["AA-04"], owner=owner, due_date=today + D(days=5), external_id="#a")
    governance.create_debt(project, keys["AA-05"], owner=owner, due_date=today + D(days=90), external_id="#b")
    late = governance.create_debt(project, keys["AA-06"], owner=owner, due_date=today + D(days=2), external_id="#c")
    TechnicalDebt.objects.filter(pk=late.pk).update(due_date=today - D(days=4))  # scaduto
    a = set_outcome(first, "DOC-01", Outcome.NON_CONFORME, due_date=today + D(days=12))
    execute(first, today)
    rows_ = governance.schedule_rows([project], today)
    assert [(r["kind"], r["control_code"], r["bucket"]) for r in rows_] == [
        ("DEBITO", "AA-06", "SCADUTI"),
        ("DEBITO", "AA-04", "ENTRO_30_GIORNI"),
        ("RIENTRO", "DOC-01", "ENTRO_30_GIORNI"),
        ("DEBITO", "AA-05", "OLTRE"),
    ]
    assert a.pk and rows_[0]["days_to_due"] == -4


# ── API ────────────────────────────────────────────────────────────────────


def test_api_debiti_e_board(api_as, first, today, owner, make_user):
    from rest_framework.test import APIClient

    a = rows(first)["DOC-01"]
    architect = api_as(roles.SOLUTION_ARCHITECT)
    lead = api_as(roles.LEAD_SOLUTION)
    payload = {"assessment": str(a.pk), "owner": str(owner.pk), "due_date": (today + D(days=30)).isoformat(),
               "external_id": "#900", "description": "TE210 mancanti"}  # fmt: skip
    stranger = APIClient()
    stranger.force_login(make_user("estraneo4", roles.SOLUTION_ARCHITECT))
    assert stranger.post(f"{API}/debts", payload, format="json").status_code == 403
    assert api_as(roles.MONITORAGGIO).post(f"{API}/debts", payload, format="json").status_code == 403
    assert architect.post(f"{API}/debts", {**payload, "due_date": (today - D(days=1)).isoformat()}, format="json").status_code == 400
    created = architect.post(f"{API}/debts", payload, format="json")
    assert created.status_code == 201
    debt = created.json()
    assert debt["control_code"] == "DOC-01" and debt["owner_name"] == "Paola Prova" and debt["overdue"] is False
    assert rows(first)["DOC-01"].technical_debt_id is not None

    listing = api_as(roles.MONITORAGGIO).get(f"{API}/debts").json()["results"]
    assert [d["external_id"] for d in listing] == ["#900"]
    url = f"{API}/debts/{debt['id']}"
    assert architect.patch(url, {"description": "x"}, format="json").status_code == 428
    ok = architect.patch(url, {"description": "agg.", "expected_version": debt["version"]}, format="json")
    assert ok.status_code == 200 and ok.json()["description"] == "agg."
    assert architect.patch(url, {"description": "y", "expected_version": debt["version"]}, format="json").status_code == 409
    assert stranger.post(f"{url}/close", {}, format="json").status_code == 403
    closed = architect.post(f"{url}/close", {"note": "chiuso"}, format="json")
    assert closed.status_code == 200 and closed.json()["status"] == "CHIUSO"

    # schedule
    schedule = api_as(roles.MONITORAGGIO).get(f"{API}/debts/schedule").json()
    assert schedule["rows"] == [] and schedule["buckets"] == {}

    # board
    b = rows(first)["AA-02"]
    assert stranger.post(f"{API}/board", {"assessment": str(b.pk)}, format="json").status_code == 403
    esc = architect.post(f"{API}/board", {"assessment": str(b.pk), "notes": "n"}, format="json")
    assert esc.status_code == 201
    decision = esc.json()
    burl = f"{API}/board/{decision['id']}"
    # IL-030: l'architetto (anche owner del progetto) chiede l'escalation ma non registra la decisione
    forbidden = architect.patch(
        burl,
        {"status": "APPROVATA_DEROGA", "reference": "V1", "expected_version": decision["version"]},
        format="json",
    )
    assert forbidden.status_code == 403
    assert BoardDecision.objects.get(pk=decision["id"]).status == "IN_ATTESA"
    no_ref = lead.patch(burl, {"status": "APPROVATA_DEROGA", "expected_version": decision["version"]}, format="json")
    assert no_ref.status_code == 400  # senza riferimento
    approved = lead.patch(
        burl,
        {"status": "APPROVATA_DEROGA", "reference": "Verbale 5/2026", "expected_version": decision["version"]},
        format="json",
    )
    assert approved.status_code == 200 and approved.json()["status"] == "APPROVATA_DEROGA"
    assert approved.json()["decided_by_name"] == "u_lead_solution"
    version = approved.json()["version"]
    # modifica di una decisione già presa: solo Lead, con motivo
    assert architect.patch(burl, {"status": "RESPINTA", "reason": "ripensamento", "expected_version": version}, format="json").status_code == 403
    assert lead.patch(burl, {"status": "RESPINTA", "expected_version": version}, format="json").status_code == 400
    changed = lead.patch(burl, {"status": "RESPINTA", "reason": "Il Board ha respinto in seduta", "expected_version": version}, format="json")
    assert changed.status_code == 200 and changed.json()["status"] == "RESPINTA"
    assert AdminAuditEvent.objects.filter(action="board.decision_changed", details__reason="Il Board ha respinto in seduta").exists()
    version = changed.json()["version"]
    assert api_as(roles.MONITORAGGIO).patch(burl, {"status": "RESPINTA", "reason": "non dovrei", "expected_version": version}, format="json").status_code == 403
    assert len(api_as(roles.MONITORAGGIO).get(f"{API}/board").json()["results"]) == 1
    assert Person.objects.filter(pk=owner.pk).exists() and BoardDecision.objects.count() == 1


# ── Censimento libero dalla scheda progetto, modifica, eliminazione (v1.2) ──


def test_debito_libero_dal_progetto_senza_esito(project, today, owner):
    """Un debito può nascere direttamente da progetto + controllo, senza passare da un esito."""
    debt = governance.create_debt(project, ControlKey.objects.get(code="AA-02"), owner=owner, due_date=today + D(days=30))
    assert debt.origin_assessment_id is None and debt.status == TechnicalDebt.Status.APERTO


def test_eliminazione_debito_solo_se_aperto(project, today, owner):
    debt = governance.create_debt(project, ControlKey.objects.get(code="AA-02"), owner=owner, due_date=today + D(days=30))
    governance.close_debt(debt)
    with pytest.raises(RuleViolation):
        governance.delete_debt(debt)
    debt2 = governance.create_debt(project, ControlKey.objects.get(code="AA-03"), owner=owner, due_date=today + D(days=30))
    debt_id = debt2.pk
    governance.delete_debt(debt2)
    assert not TechnicalDebt.objects.filter(pk=debt_id).exists()
    assert AdminAuditEvent.objects.filter(action="debt.deleted", details__control="AA-03").exists()


def test_eliminazione_sgancia_l_esito_collegato(first, today, owner):
    a = rows(first)["AA-02"]
    debt = governance.create_debt(
        project=first.project, control_key=a.project_control.definition.key, owner=owner,
        due_date=today + D(days=30), assessment=a,
    )  # fmt: skip
    governance.delete_debt(debt)
    a.refresh_from_db()
    assert a.technical_debt_id is None


def test_api_debito_libero_eliminazione_e_applicabilita(api_as, project, today, owner, make_user):
    from rest_framework.test import APIClient

    architect = api_as(roles.SOLUTION_ARCHITECT)
    payload = {
        "project": str(project.pk), "control": "AA-02", "owner": str(owner.pk),
        "due_date": (today + D(days=30)).isoformat(),
    }  # fmt: skip
    stranger = APIClient()
    stranger.force_login(make_user("estraneo6", roles.SOLUTION_ARCHITECT))
    assert stranger.post(f"{API}/debts", payload, format="json").status_code == 403
    created = architect.post(f"{API}/debts", payload, format="json")
    assert created.status_code == 201
    debt = created.json()
    assert debt["control_code"] == "AA-02"

    # controllo non applicabile a questo progetto: rifiutato
    project.controls.filter(definition__key__code="AA-04").update(
        applicable=False, na_reason="Non in perimetro per questo progetto"
    )
    rejected = architect.post(
        f"{API}/debts",
        {**payload, "control": "AA-04", "external_id": "#x"},
        format="json",
    )
    assert rejected.status_code == 400

    # eliminazione: estraneo no, owner/architetto sì, solo se APERTO
    url = f"{API}/debts/{debt['id']}"
    etag = f'W/"{debt["id"]}-{debt["version"]}"'
    assert stranger.delete(url, HTTP_IF_MATCH=etag).status_code == 403
    assert architect.delete(url, HTTP_IF_MATCH=etag).status_code == 204
    assert not TechnicalDebt.objects.filter(pk=debt["id"]).exists()

    closed_payload = {**payload, "control": "AA-03"}
    created2 = architect.post(f"{API}/debts", closed_payload, format="json")
    debt2 = created2.json()
    closed_url = f"{API}/debts/{debt2['id']}"
    closed = architect.post(f"{closed_url}/close", {}, format="json").json()
    assert (
        architect.delete(closed_url, HTTP_IF_MATCH=f'W/"{debt2["id"]}-{closed["version"]}"').status_code
        == 400
    )
