"""M3 · Blocco 1: caricamento dal DB e valori di accettazione sui dati reali (Excel importato).

Valori attesi: Discovery §4/§5.4 (IAA banca 65,91%, uffici, trend as-of di M0, DOC-01/DOC-02) e
misure della Fase 1 di M3. Il motore nuovo deve coincidere con le funzioni M1 (`project_iaa`, ...).
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

import pytest

from assessments.models import ControlAssessment, Outcome, VerificationSession
from domain import census, governance
from domain import kpi as k
from domain import sessions as sd
from projects.models import Project

D = dt.date
AS_OF = D(2026, 11, 25)
pytestmark = pytest.mark.django_db


def pct(x):
    return None if x is None else k.pct(x)


# ── Caricamento: query fisse e coerenza con le funzioni M1 ─────────────────


def test_loader_poche_query_e_coerente_con_le_funzioni_m1(census_data, today, users, django_assert_max_num_queries):
    projects = [census.create_project(census_data(name=f"P{i}")) for i in range(3)]
    for i, project in enumerate(projects):
        first = project.sessions.get(seq=1)
        items = [
            {"id": a.pk, "outcome": Outcome.CONFORME if n % (i + 2) else Outcome.DA_REVISIONARE, "note": "x"}
            for n, a in enumerate(first.assessments.all())
            if a.outcome != Outcome.NON_APPLICABILE
        ]
        sd.save_assessments(first, items)
        sd.execute_session(first, executed_date=today, next_verification_date=today + dt.timedelta(days=30), on=today)
    with django_assert_max_num_queries(9):  # fisso, indipendente dal numero di progetti
        portfolio = k.load_portfolio()
        board = k.load_board()
    assert len(portfolio) == 3 and board == []
    for pd in portfolio:
        assert pd.sessions and pd.orm.status == "ATTIVO" and len(pd.orm_sessions) == 2
        view = k.view_at(pd, today, k.Filters())
        assert view.iaa == k.project_iaa(pd.orm, today)  # stesso valore delle funzioni M1
    assert k.iaa_banca(k.perimeter(portfolio, today, k.Filters())) == k.portfolio_iaa([p.orm for p in portfolio], today)


def test_loader_debiti_e_stato_corrente_del_board(census_data, today, registry):
    project = census.create_project(census_data(name="Con governance"))
    first = project.sessions.get(seq=1)
    by_code = {a.project_control.definition.key.code: a for a in first.assessments.select_related("project_control__definition__key")}
    debt = governance.create_debt(
        project, by_code["DOC-01"].project_control.definition.key, owner=registry["pm"],
        due_date=today + dt.timedelta(days=40), external_id="#1", assessment=by_code["DOC-01"],
    )  # fmt: skip
    ControlAssessment.objects.filter(pk=by_code["AA-02"].pk).update(outcome=Outcome.NON_CONFORME)
    governance.escalate(ControlAssessment.objects.get(pk=by_code["AA-02"].pk))
    portfolio, board = k.load_portfolio(), k.load_board()
    (pd,) = portfolio
    assert [(d.control, d.owner_ok, d.closed, d.external_id) for d in pd.debts] == [("DOC-01", True, None, "#1")]
    assert pd.debts[0].created == today and debt.pk
    assert [(b.control, b.status) for b in board] == [("AA-02", "IN_ATTESA")]
    res = k.debts_board(portfolio, board, today, today - dt.timedelta(days=30), today)
    assert (res["open"], res["overdue"], res["created"], res["closed"]) == (1, 0, 1, 0)
    assert res["board"]["IN_ATTESA"] == 1


# ── Dati reali: valori di accettazione ─────────────────────────────────────


@pytest.fixture
def real(imported, as_of):
    portfolio = k.load_portfolio()
    return portfolio, k.compute_dashboard(portfolio, as_of=as_of, date_from=D(2026, 1, 1), board=k.load_board())


@pytest.mark.xlsx
def test_reale_iaa_banca_e_uffici(real, as_of):
    portfolio, out = real
    assert as_of == AS_OF
    assert pct(out["cards"]["iaa_banca"]["value"]) == Decimal("65.91")
    assert {g["name"]: pct(g["iaa"]) for g in out["by_office"]} == {
        "Data & BI": Decimal("76.13"), "Gestione Canali": Decimal("72.62"),
        "Canali Diretti IT": Decimal("66.67"), "Rete di Vendita IT": Decimal("53.33"),
    }  # fmt: skip
    assert {g["name"]: g["projects"] for g in out["by_office"]} == {
        "Data & BI": 6, "Gestione Canali": 2, "Canali Diretti IT": 1, "Rete di Vendita IT": 6,
    }  # fmt: skip
    assert out["cards"]["projects"] == {"total": 15, "without_sessions": 0}
    # coincide con le funzioni M1 progetto per progetto
    for pd in portfolio:
        assert k.view_at(pd, as_of, k.Filters()).iaa == k.project_iaa(pd.orm, as_of)
    # i valori dei cinque progetti di accettazione §4.1
    by_sheet = {pd.orm.legacy_sheet_name: pd for pd in portfolio}
    for sheet, atteso in {"0. BCBS239 Risk": "85.71", "1. BCBS239 Profittability": "78.57", "5. BCBS239 Segnaletico": "90.00",
                          "13.Mig. Syb ASE - SUCCESSIONI": "78.57", "10.PAF(Piano Accumulo Familiare": "100.00"}.items():  # fmt: skip
        assert str(pct(k.view_at(by_sheet[sheet], as_of, k.Filters()).iaa)) == atteso


@pytest.mark.xlsx
def test_reale_trend_as_of_come_m0(real, as_of):
    portfolio, out = real
    f = k.Filters()
    expected = {
        D(2026, 5, 31): (2, "66.67"), D(2026, 8, 31): (2, "66.67"), D(2026, 9, 30): (5, "64.00"),
        D(2026, 10, 31): (9, "64.09"), as_of: (15, "65.91"),
    }  # fmt: skip
    for d, (n, value) in expected.items():
        started = [v for v in k.perimeter(portfolio, d, f) if v.session]
        assert (len(started), str(pct(k.iaa_banca(started)))) == (n, value), d
    # la serie del cruscotto: l'ultimo punto è as_of, i progetti avviati non diminuiscono, nessun crollo
    series = [p for p in out["trend"] if p["iaa"] is not None]
    assert out["trend"][-1]["date"] == as_of and pct(out["trend"][-1]["iaa"]) == Decimal("65.91")
    assert [p["projects"] for p in series] == sorted(p["projects"] for p in series)
    assert min(pct(p["iaa"]) for p in series) >= Decimal("60") and max(pct(p["iaa"]) for p in series) <= Decimal("70")


@pytest.mark.xlsx
def test_reale_a5_controlli_critici_doc01_doc02(real):
    _, out = real
    crit = {c["code"]: c for c in out["critical_controls"]}
    d1, d2 = crit["DOC-01"], crit["DOC-02"]
    # 15 progetti, 3 N.A.: 12 applicabili; criticità = NC + DR (non si chiama «non conformi» il totale)
    assert (d1["projects"], d1["applicable"], d1["not_applicable"]) == (15, 12, 3)
    assert (d1["critical"], d1["non_conformi"], d1["da_revisionare"]) == (11, 4, 7)
    assert (d2["critical"], d2["non_conformi"], d2["da_revisionare"]) == (10, 4, 6) and d2["applicable"] == 12
    assert pct(d1["critical_pct"] / 100) == Decimal("91.67") and pct(d2["critical_pct"] / 100) == Decimal("83.33")
    assert [c["code"] for c in out["critical_controls"][:2]] == ["DOC-01", "DOC-02"]


@pytest.mark.xlsx
def test_reale_a2_a3_bloccanti_e_readiness(real):
    _, out = real
    cards = out["cards"]
    # A2: BLOCCANTI ≠ Conforme/N.A. (NC + DR): 33 su 9 progetti, di cui 2 Non conformi
    assert cards["blocking"] == {"total": 33, "non_conformi": 2, "da_revisionare": 31, "projects": 9}
    # A3: nessun go-live compilato -> nessun ROSSO, ma 15/15 «senza go-live» ben visibile
    risk = cards["at_risk"]
    assert risk["red"] == 0 and risk["without_golive"] == 15 and risk["red"] + risk["orange"] + risk["green"] == 15
    reasons = {tuple(r["readiness"]["reasons"]) for r in out["ranking"] if r["blocking_open"]}
    assert all("go-live mancante" in r for r in reasons)
    assert all(r["readiness"]["state"] == "ARANCIONE" for r in out["ranking"] if r["blocking_open"])


@pytest.mark.xlsx
def test_reale_a4_aging_solo_non_conforme(real):
    _, out = real
    a = out["aging"]
    assert (a["episodes"], a["open"], a["closed"]) == (14, 12, 2)
    assert round(a["mean_days"], 1) == Decimal("86.2") and a["median_days"] == 68
    assert all(e["open"] for e in a["open_list"]) and len(a["open_list"]) == 12


@pytest.mark.xlsx
def test_reale_copertura_ricicli_effort_debiti_completezza(real, as_of):
    portfolio, out = real
    cov = out["cards"]["coverage"]
    assert (cov["covered"], cov["total"]) == (14, 15) and len(cov["without_next_verification"]) == 12
    ranking = {r["code"]: r for r in out["ranking"]}
    profit = next(pd for pd in portfolio if pd.orm.legacy_sheet_name == "1. BCBS239 Profittability")
    assert ranking[profit.code]["ricicli"] == 3  # la S4 del 21/12 è pianificata (R1)
    assert sum(r["ricicli"] for r in out["ranking"]) == VerificationSession.objects.filter(status="ESEGUITA").count() == 27
    assert {e["name"]: e["sessions"] for e in out["effort"] if e["sessions"]} == {
        "Fabio Borsotti": 14, "Salvatore Angelo Di Salvo": 6, "Nadia Barulli": 5, "Gabriele Cataldo": 1, "Gianvito Bleve": 1,
    }  # fmt: skip
    assert out["cards"]["debts"] == {"open": 1, "overdue": 0}  # il debito #306234 di Profittability
    target = next(pd for pd in portfolio if pd.orm.legacy_sheet_name == "7. TARGET MARKET")
    assert pct(ranking[target.code]["completeness"]) == Decimal("6.67") and pct(ranking[target.code]["iaa"]) == Decimal("6.67")


@pytest.mark.xlsx
def test_reale_ponderato_confrontato_con_un_calcolo_indipendente(real, as_of):
    _, out = real
    params = k.KpiParams.from_settings()
    assert (params.weight_blocking, params.weight_non_blocking) == (2, 1)
    values = []
    for p in Project.objects.all():  # ricalcolo diretto dal DB, senza il motore
        session = k.last_executed_session(p, as_of)
        applicable = [
            a for a in session.assessments.select_related("project_control__definition") if a.outcome != "NON_APPLICABILE"
        ]
        weight = lambda a: 2 if a.project_control.definition.priority == "BLOCCANTE" else 1  # noqa: E731
        values.append(Decimal(sum(weight(a) for a in applicable if a.outcome == "CONFORME")) / Decimal(sum(weight(a) for a in applicable)))
    assert out["cards"]["iaa_weighted_banca"] == sum(values, Decimal(0)) / len(values)


@pytest.mark.xlsx
def test_reale_filtri_e_valori_di_stato_non_dipendono_da_from(real, as_of):
    portfolio, _ = real
    data_bi = k.compute_dashboard(
        portfolio, as_of=as_of, date_from=D(2026, 1, 1),
        filters=k.Filters(offices=frozenset({next(p.office_id for p in portfolio if p.office_name == "Data & BI")})),
    )  # fmt: skip
    assert data_bi["cards"]["projects"]["total"] == 6 and pct(data_bi["cards"]["iaa_banca"]["value"]) == Decimal("76.13")
    late = k.compute_dashboard(portfolio, as_of=as_of, date_from=D(2026, 11, 1))
    full = k.compute_dashboard(portfolio, as_of=as_of, date_from=D(2026, 1, 1))
    assert late["cards"]["iaa_banca"] == full["cards"]["iaa_banca"] and late["cards"]["blocking"] == full["cards"]["blocking"]
    # as_of nel passato (A8: gli indicatori di stato fotografano `to`): al 30/9 solo 5 progetti avviati
    past = k.compute_dashboard(portfolio, as_of=D(2026, 9, 30), date_from=D(2026, 1, 1))
    assert sum(1 for r in past["ranking"] if r["last_date"]) == 5 and pct(past["cards"]["iaa_banca"]["value"]) == Decimal("64.00")
