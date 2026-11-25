"""M3 · Blocco 1: motore KPI. Test sintetici e deterministici (strutture in memoria, niente DB).

Si verificano le decisioni di Fase 1: A2 (bloccanti aperti = NC + DR), A3 (go-live mancante =
ARANCIONE), A4 (aging solo da Non conforme), A5 (controlli critici sugli applicabili, split NC/DR),
A8 (`to` = `as_of`, `from` solo per i flussi) e i confini temporali (date inclusive).
"""

from __future__ import annotations

import datetime as dt
import itertools
from decimal import Decimal
from types import SimpleNamespace

import pytest

from catalog.seed import SEED_2026_1
from domain import kpi
from domain.kpi import (
    ARANCIONE,
    ROSSO,
    VERDE,
    BoardData,
    DebtData,
    Filters,
    KpiParams,
    ProjectData,
    Row,
    SessionData,
)

D = dt.date
AS_OF = D(2026, 11, 25)
META = {s.code: (s.scope, s.priority) for s in SEED_2026_1}
BLOCKING = [c for c, (_, prio) in META.items() if prio == "BLOCCANTE"]
OK, NC, DR, NA = "CONFORME", "NON_CONFORME", "DA_REVISIONARE", "NON_APPLICABILE"


def rows(default: str = OK, **by_code: str) -> tuple[Row, ...]:
    """Una riga per ciascuno dei 15 controlli; `AA_02="NON_CONFORME"` imposta un esito."""
    over = {k.replace("_", "-"): v for k, v in by_code.items()}
    return tuple(Row(c, *META[c], over.get(c, default)) for c in META)


def sess(date, outcomes=None, *, seq=1, default=OK, office=(1, "Ufficio 1"), architect=(1, "Arch 1"), due=None):
    r = tuple(Row(x.code, x.scope, x.priority, x.outcome, due.get(x.code) if due else None) for x in rows(default, **(outcomes or {})))
    return SessionData(seq, date, architect[0] if architect else None, architect[1] if architect else "",
                       office[0] if office else None, office[1] if office else "", r)  # fmt: skip


def planned(date):
    return SimpleNamespace(status="PIANIFICATA", planned_date=date, executed_date=None, seq=99, next_verification_date=None)


def project(code, sessions=(), *, status="ATTIVO", golive=None, owner=(1, "Arch 1"), office=(1, "Ufficio 1"),
            debts=(), plan=(), next_verification=None):  # fmt: skip
    ordered = sorted(sessions, key=lambda s: (s.date, s.seq))
    orm_sessions = [
        SimpleNamespace(status="ESEGUITA", planned_date=None, executed_date=s.date, seq=s.seq,
                        next_verification_date=next_verification)
        for s in ordered
    ] + [planned(d) for d in plan]  # fmt: skip
    return ProjectData(
        id=code, code=code, name=f"Progetto {code}", status=status, office_id=office[0], office_name=office[1],
        owner_id=owner[0], owner_name=owner[1], pm_name="PM", golive=golive, sessions=ordered, debts=list(debts),
        orm=SimpleNamespace(status=status), orm_sessions=orm_sessions,
    )  # fmt: skip


def pct(x):
    return None if x is None else kpi.pct(x)


# ── IAA, ponderato, completezza ────────────────────────────────────────────

# 11 Conformi, 14 applicabili: AA-04 N.A., AA-02/AA-03/AA-05 aperti (NC, DR, DR) -> 11/14 = 78,57%
MIXED = rows(AA_02=NC, AA_03=DR, AA_04=NA, AA_05=DR)


def test_iaa_formula_conformi_su_applicabili():
    assert pct(kpi.rows_iaa(MIXED)) == Decimal("78.57")
    assert kpi.rows_iaa(rows(NA)) is None  # nessun controllo applicabile
    assert kpi.rows_iaa(()) is None
    assert kpi.rows_iaa(rows(DR)) == 0  # Da revisionare vale come non conforme


def test_iaa_ponderato_pesi_da_parametri():
    # bloccanti applicabili 8 (6 conformi), non bloccanti applicabili 6 (5 conformi): (6·2+5)/(8·2+6)
    assert kpi.rows_iaa_weighted(MIXED, KpiParams()) == Decimal(17) / Decimal(22)
    assert kpi.rows_iaa_weighted(MIXED, KpiParams(weight_blocking=Decimal(3))) == Decimal(23) / Decimal(30)
    # con pesi uguali coincide con l'IAA semplice
    assert kpi.rows_iaa_weighted(MIXED, KpiParams(Decimal(1), Decimal(1))) == kpi.rows_iaa(MIXED)
    assert kpi.rows_iaa_weighted(rows(NA), KpiParams()) is None


def test_completezza_valutazione_q4():
    assert pct(kpi.rows_completeness(rows(DR, AA_01=OK))) == Decimal("6.67")
    assert kpi.rows_completeness(rows(OK)) == 1 and kpi.rows_completeness(()) is None


def test_banca_media_semplice_e_pooled_differiscono():
    p1 = project("P1", [sess(D(2026, 11, 1), default=OK)])  # 100%
    p2 = project("P2", [sess(D(2026, 11, 1), {"AA_01": NA, **{c.replace("-", "_"): NC for c in list(META)[1:6]}})])
    views = kpi.perimeter([p1, p2], AS_OF, Filters())
    simple = kpi.iaa_banca(views)
    assert simple == (Decimal(1) + kpi.rows_iaa(p2.sessions[0].rows)) / 2
    assert kpi.iaa_pooled(views) != simple  # progetti con denominatori diversi: pooled ≠ media semplice


# ── A2: bloccanti aperti ───────────────────────────────────────────────────


def test_a2_bloccanti_aperti_nc_piu_dr_distinti():
    r = rows(AA_02=NC, AA_03=DR, PRE_01=DR, PRE_02=NA, PRE_04=OK, DOC_01=NC, AA_05=DR)
    b = kpi.blocking_open(r)
    # AA-02 NC, AA-03 DR, PRE-01 DR sono bloccanti aperti; PRE-02 N.A. e PRE-04 Conforme no; i non bloccanti non contano
    assert (b["total"], b["non_conformi"], b["da_revisionare"]) == (3, 1, 2)
    assert {c["code"] for c in b["controls"]} == {"AA-02", "AA-03", "PRE-01"}
    assert kpi.blocking_open(rows(OK))["total"] == 0


def test_a2_card_bloccanti_totale_e_di_cui_non_conformi():
    p1 = project("P1", [sess(D(2026, 11, 1), {"AA_02": NC, "AA_03": DR})])
    p2 = project("P2", [sess(D(2026, 11, 1), {"PRE_01": DR})])
    p3 = project("P3", [sess(D(2026, 11, 1))])
    card = kpi.compute_dashboard([p1, p2, p3], as_of=AS_OF, date_from=D(2026, 1, 1))["cards"]["blocking"]
    assert card == {"total": 3, "non_conformi": 1, "da_revisionare": 2, "projects": 2}


# ── A3: readiness ──────────────────────────────────────────────────────────

NEXT_OK = {"plan": [AS_OF + dt.timedelta(days=10)]}


def ready(proj, params=KpiParams()):
    view = kpi.view_at(proj, AS_OF, Filters())
    return kpi.readiness(view, AS_OF, params)


def blocked(golive, **extra):
    return project("P", [sess(D(2026, 11, 1), {"AA_02": DR})], golive=golive, **NEXT_OK, **extra)


def test_a3_golive_mancante_non_e_rosso_ma_arancione():
    r = ready(blocked(None))
    assert r["state"] == ARANCIONE and "go-live mancante" in r["reasons"] and r["golive_missing"] is True


@pytest.mark.parametrize(
    ("offset", "expected"),
    [(-30, ROSSO), (-1, ROSSO), (0, ROSSO), (29, ROSSO), (30, ROSSO), (31, ARANCIONE), (90, ARANCIONE)],
)
def test_a3_soglia_go_live_con_confini_inclusivi(offset, expected):
    r = ready(blocked(AS_OF + dt.timedelta(days=offset)))
    assert r["state"] == expected and r["golive_missing"] is False


def test_a3_soglia_da_parametri():
    proj = blocked(AS_OF + dt.timedelta(days=45))
    assert ready(proj)["state"] == ARANCIONE
    assert ready(proj, KpiParams(readiness_days=45))["state"] == ROSSO


def test_a3_non_bloccanti_aperti_senza_debito_arancione():
    sessions = [sess(D(2026, 11, 1), {"DOC_01": NC})]
    assert ready(project("P", sessions, **NEXT_OK))["state"] == ARANCIONE
    valid = DebtData("DOC-01", D(2026, 10, 1), None, True, AS_OF + dt.timedelta(days=20))
    assert ready(project("P", sessions, debts=[valid], **NEXT_OK))["state"] == VERDE
    no_owner = DebtData("DOC-01", D(2026, 10, 1), None, False, AS_OF + dt.timedelta(days=20))
    assert ready(project("P", sessions, debts=[no_owner], **NEXT_OK))["state"] == ARANCIONE
    # debito chiuso il giorno `as_of`: non più aperto; chiuso il giorno dopo: ancora aperto a `as_of`
    closed_today = DebtData("DOC-01", D(2026, 10, 1), AS_OF, True, AS_OF + dt.timedelta(days=20))
    closed_tomorrow = DebtData("DOC-01", D(2026, 10, 1), AS_OF + dt.timedelta(days=1), True, AS_OF)
    assert ready(project("P", sessions, debts=[closed_today], **NEXT_OK))["state"] == ARANCIONE
    assert ready(project("P", sessions, debts=[closed_tomorrow], **NEXT_OK))["state"] == VERDE
    # la sola data di rientro sull'esito copre (stesso criterio di R4)
    due = [sess(D(2026, 11, 1), {"DOC_01": NC}, due={"DOC-01": AS_OF + dt.timedelta(days=9)})]
    assert ready(project("P", due, **NEXT_OK))["state"] == VERDE


def test_a3_prossima_verifica_e_stati_particolari():
    ok = [sess(D(2026, 11, 1))]
    assert ready(project("P", ok, **NEXT_OK))["state"] == VERDE
    assert ready(project("P", ok))["state"] == ARANCIONE  # nessuna prossima verifica
    assert ready(project("P", ok, plan=[AS_OF - dt.timedelta(days=1)]))["state"] == ARANCIONE  # scaduta
    assert ready(project("P", ok, status="SOSPESO"))["state"] == VERDE  # non richiesta
    assert ready(project("P", [], **NEXT_OK))["state"] == ARANCIONE  # nessuna sessione eseguita


def test_a3_tile_a_rischio_conta_i_rossi_e_segnala_i_senza_golive():
    near = AS_OF + dt.timedelta(days=5)
    projects = [
        project("RED", [sess(D(2026, 11, 1), {"AA_02": NC})], golive=near, **NEXT_OK),
        project("NOGO", [sess(D(2026, 11, 1), {"AA_02": NC})], golive=None, **NEXT_OK),
        project("NOGO2", [sess(D(2026, 11, 1))], golive=None, **NEXT_OK),
        project("GREEN", [sess(D(2026, 11, 1))], golive=AS_OF + dt.timedelta(days=200), **NEXT_OK),
    ]
    card = kpi.compute_dashboard(projects, as_of=AS_OF, date_from=D(2026, 1, 1))["cards"]["at_risk"]
    assert card == {"red": 1, "orange": 1, "green": 2, "without_golive": 2, "projects": 4}
    # tutti senza go-live: «0 a rischio» non nasconde che mancano le date
    nogo = [project(f"N{i}", [sess(D(2026, 11, 1), {"AA_02": DR})], **NEXT_OK) for i in range(3)]
    card = kpi.compute_dashboard(nogo, as_of=AS_OF, date_from=D(2026, 1, 1))["cards"]["at_risk"]
    assert card["red"] == 0 and card["without_golive"] == 3 and card["orange"] == 3


# ── A4: aging ──────────────────────────────────────────────────────────────


def aging_project():
    series = [  # AA-02: DR, NC, DR, Conforme, NC, NA, NC, NC
        (D(2026, 1, 10), DR), (D(2026, 2, 10), NC), (D(2026, 3, 10), DR), (D(2026, 4, 10), OK),
        (D(2026, 5, 10), NC), (D(2026, 6, 10), NA), (D(2026, 7, 10), NC), (D(2026, 8, 10), NC),
    ]  # fmt: skip
    return project("A", [sess(d, {"AA_02": o}, seq=i) for i, (d, o) in enumerate(series, start=1)])


def test_a4_aging_parte_solo_da_non_conforme():
    eps = kpi.aging_episodes(aging_project(), D(2026, 9, 1))
    assert [(e["start"], e["end"], e["open"]) for e in eps if e["control"] == "AA-02"] == [
        (D(2026, 2, 10), D(2026, 4, 10), False),  # il DR di gennaio non apre; il DR di marzo non chiude
        (D(2026, 5, 10), D(2026, 6, 10), False),  # chiude con N.A.; ricaduta = nuovo episodio
        (D(2026, 7, 10), None, True),  # aperto fino a as_of
    ]
    days = [e["days"] for e in eps]
    assert days == [
        (D(2026, 4, 10) - D(2026, 2, 10)).days, (D(2026, 6, 10) - D(2026, 5, 10)).days, (D(2026, 9, 1) - D(2026, 7, 10)).days,
    ]  # fmt: skip
    # il secondo NC dell'8/10 appartiene all'episodio già aperto: nessun episodio extra
    assert len(eps) == 3


def test_a4_da_revisionare_non_apre_ne_risolve():
    only_dr = project("D", [sess(D(2026, 3, d), default=DR, seq=d) for d in (1, 2, 3)])
    assert kpi.aging_episodes(only_dr, AS_OF) == []
    views = kpi.perimeter([only_dr], AS_OF, Filters())
    assert kpi.aging(views, AS_OF)["episodes"] == 0 and kpi.aging(views, AS_OF)["mean_days"] is None


def test_a4_boundary_temporali_as_of_inclusivo():
    proj = aging_project()
    on = kpi.aging_episodes(proj, D(2026, 7, 10))  # sessione del 10/7 inclusa: episodio aperto di 0 giorni
    assert next(e for e in on if e["open"])["days"] == 0
    before = kpi.aging_episodes(proj, D(2026, 7, 9))  # il 10/7 non esiste ancora
    assert not any(e["open"] for e in before) and len(before) == 2
    assert kpi.aging_episodes(proj, D(2026, 2, 9)) == []  # prima del primo NC


def test_a4_media_e_mediana():
    views = kpi.perimeter([aging_project()], D(2026, 9, 1), Filters())
    a = kpi.aging(views, D(2026, 9, 1))
    days = sorted([(D(2026, 4, 10) - D(2026, 2, 10)).days, 31, (D(2026, 9, 1) - D(2026, 7, 10)).days])
    assert (a["episodes"], a["open"], a["closed"]) == (3, 1, 2)
    assert a["mean_days"] == Decimal(sum(days)) / 3 and a["median_days"] == days[1]
    assert a["open_list"][0]["control"] == "AA-02"


# ── A5: controlli critici ──────────────────────────────────────────────────


def test_a5_critici_su_applicabili_con_split_nc_dr_e_na_nel_dettaglio():
    ps = [
        project("P1", [sess(D(2026, 11, 1), {"DOC_01": NC})]),
        project("P2", [sess(D(2026, 11, 1), {"DOC_01": DR})]),
        project("P3", [sess(D(2026, 11, 1), {"DOC_01": OK})]),
        project("P4", [sess(D(2026, 11, 1), {"DOC_01": NA})]),
        project("P5", []),  # nessuna sessione: non entra nel denominatore
    ]
    views = [v for v in kpi.perimeter(ps, AS_OF, Filters()) if v.session]
    crit = {c["code"]: c for c in kpi.critical_controls(views)}
    d = crit["DOC-01"]
    assert (d["applicable"], d["critical"], d["non_conformi"], d["da_revisionare"], d["not_applicable"]) == (3, 2, 1, 1, 1)
    assert d["projects"] == 4 and pct(d["critical_pct"] / 100) == Decimal("66.67")
    assert crit["PRE-03"]["critical"] == 0 and crit["PRE-03"]["critical_pct"] == 0
    assert kpi.critical_controls(views)[0]["code"] == "DOC-01"  # ordinati per criticità


def test_a5_controllo_na_ovunque_non_ha_percentuale():
    ps = [project("P1", [sess(D(2026, 11, 1), {"RES_02": NA})]), project("P2", [sess(D(2026, 11, 1), {"RES_02": NA})])]
    crit = {c["code"]: c for c in kpi.critical_controls(kpi.perimeter(ps, AS_OF, Filters()))}
    assert crit["RES-02"]["applicable"] == 0 and crit["RES-02"]["critical_pct"] is None


# ── Copertura ──────────────────────────────────────────────────────────────


def test_copertura_confini_e_denominatore():
    def active(code, days_ago):
        return project(code, [sess(AS_OF - dt.timedelta(days=days_ago))], **NEXT_OK)

    ps = [
        active("A44", 44), active("A45", 45), active("A46", 46),
        project("NEVER", [], **NEXT_OK),  # attivo mai eseguito: nel denominatore, non coperto
        project("PAUSED", [sess(AS_OF)], status="SOSPESO"),  # non ATTIVO: fuori
    ]  # fmt: skip
    cov = kpi.coverage(kpi.perimeter(ps, AS_OF, Filters()), AS_OF, KpiParams())
    assert (cov["covered"], cov["total"]) == (2, 4) and cov["pct"] == 50  # 44 e 45 gg (inclusivo)
    assert kpi.coverage(kpi.perimeter(ps, AS_OF, Filters()), AS_OF, KpiParams(coverage_days=46))["covered"] == 3
    nonext = kpi.coverage(kpi.perimeter([project("X", [sess(AS_OF)])], AS_OF, Filters()), AS_OF, KpiParams())
    assert nonext["without_next_verification"] == ["X"] and kpi.coverage([], AS_OF, KpiParams())["pct"] is None


# ── Confini temporali, filtri, gruppi ──────────────────────────────────────


def two_projects():
    p1 = project("P1", [sess(D(2026, 1, 10), {c.replace("-", "_"): NC for c in list(META)[:5]}, seq=1), sess(D(2026, 3, 10), seq=2)])
    p2 = project(
        "P2",
        [sess(D(2026, 2, 10), {c.replace("-", "_"): NC for c in list(META)[:3]}, office=(2, "Ufficio 2"), architect=(2, "Arch 2"))],
        office=(2, "Ufficio 2"),
    )
    return [p1, p2]


def banca(portfolio, d, filters=None):
    return kpi.iaa_banca(kpi.perimeter(portfolio, d, filters or Filters()))


def test_as_of_la_sessione_del_giorno_e_inclusa_quella_successiva_no():
    ps = two_projects()
    assert pct(banca(ps, D(2026, 3, 9))) == Decimal("73.33")  # P1 ancora al 10/15, P2 12/15 -> (66,67+80)/2
    assert pct(banca(ps, D(2026, 3, 10))) == Decimal("90.00")  # la sessione del 10/3 di P1 (100%) è inclusa
    assert pct(banca(ps, D(2026, 2, 10))) == Decimal("73.33")  # P2 parte il 10/2 (incluso)
    assert pct(banca(ps, D(2026, 2, 9))) == Decimal("66.67")  # P2 non è ancora avviato
    assert banca(ps, D(2026, 1, 9)) is None  # nessun progetto avviato


def test_trend_date_settimanali_e_mensili():
    weekly = kpi.trend_dates(D(2026, 1, 1), D(2026, 3, 10))
    assert weekly[-1] == D(2026, 3, 10) and weekly[0] == D(2026, 1, 6)
    assert all((b - a).days == 7 for a, b in itertools.pairwise(weekly))
    monthly = kpi.trend_dates(D(2026, 1, 15), D(2026, 11, 25))
    assert monthly[0] == D(2026, 1, 31) and monthly[-1] == D(2026, 11, 25) and len(monthly) == 11
    assert kpi.trend_dates(D(2026, 1, 15), D(2026, 10, 31))[-2:] == [D(2026, 9, 30), D(2026, 10, 31)]  # niente duplicati
    assert kpi.trend_dates(D(2026, 3, 1), D(2026, 2, 1)) == []


def test_trend_valori_e_progetti_avviati():
    pts = {p["date"]: p for p in kpi.trend(two_projects(), D(2026, 1, 1), D(2026, 3, 10), Filters())}
    assert pts[D(2026, 2, 3)]["projects"] == 1 and pct(pts[D(2026, 2, 3)]["iaa"]) == Decimal("66.67")
    assert pts[D(2026, 2, 10)]["projects"] == 2 and pct(pts[D(2026, 2, 10)]["iaa"]) == Decimal("73.33")
    assert pct(pts[D(2026, 3, 10)]["iaa"]) == Decimal("90.00") and set(pts[D(2026, 3, 10)]["scopes"]) == {
        "ADERENZA", "DOCUMENTALE", "PRESIDIO", "RESILIENZA"
    }  # fmt: skip
    assert pts[D(2026, 1, 6)]["projects"] == 0 and pts[D(2026, 1, 6)]["iaa"] is None


def test_variazione_in_punti_percentuali_a_30_giorni():
    delta = kpi.iaa_delta_pp(two_projects(), D(2026, 3, 10), Filters())
    assert delta is not None and round(delta, 2) == Decimal("23.33")  # 90,00 - 66,67 (P2 non c'era ancora)
    assert kpi.iaa_delta_pp(two_projects(), D(2026, 1, 20), Filters()) is None  # nessun dato 30 gg prima


def test_filtri_stato_ufficio_architetto():
    ps = [*two_projects(), project("CLOSED", [sess(D(2026, 2, 1))], status="CHIUSO"), project("DRAFT", [], status="BOZZA")]
    assert [v.project.code for v in kpi.perimeter(ps, AS_OF, Filters())] == ["P1", "P2"]  # A1: perimetro di default
    assert len(kpi.perimeter(ps, AS_OF, Filters(statuses=frozenset({"CHIUSO", "BOZZA"})))) == 2
    assert [v.project.code for v in kpi.perimeter(ps, AS_OF, Filters(offices=frozenset({2})))] == ["P2"]
    assert [v.project.code for v in kpi.perimeter(ps, AS_OF, Filters(architects=frozenset({1})))] == ["P1"]
    # progetto senza sessioni: ufficio e architetto di ripiego dal progetto (owner)
    nosess = project("N", [], office=(3, "Ufficio 3"), owner=(7, "Owner"))
    only = kpi.perimeter([nosess], AS_OF, Filters(offices=frozenset({3}), architects=frozenset({7})))
    assert [v.office_name for v in only] == ["Ufficio 3"] and only[0].architect_name == "Owner"


def test_ufficio_e_architetto_sono_quelli_dell_ultima_sessione_a_quella_data():
    p = project("P", [sess(D(2026, 1, 10), office=(1, "Vecchio"), architect=(1, "A1")),
                      sess(D(2026, 6, 10), seq=2, office=(2, "Nuovo"), architect=(2, "A2"))])  # fmt: skip
    assert kpi.view_at(p, D(2026, 3, 1), Filters()).office_name == "Vecchio"
    assert kpi.view_at(p, D(2026, 6, 10), Filters()).office_name == "Nuovo"
    assert [v.project.code for v in kpi.perimeter([p], D(2026, 3, 1), Filters(offices=frozenset({1})))] == ["P"]
    assert kpi.perimeter([p], D(2026, 7, 1), Filters(offices=frozenset({1}))) == []


def test_filtri_ambito_e_priorita_restringono_il_calcolo():
    # solo i DOCUMENTALI (non bloccanti) sono Non conformi
    p = project("P", [sess(D(2026, 11, 1), {"DOC_01": NC, "DOC_02": NC})])
    assert pct(banca([p], AS_OF)) == Decimal("86.67")
    assert pct(banca([p], AS_OF, Filters(scopes=frozenset({"ADERENZA"})))) == Decimal("100.00")
    assert pct(banca([p], AS_OF, Filters(scopes=frozenset({"DOCUMENTALE"})))) == Decimal("0.00")
    assert pct(banca([p], AS_OF, Filters(priorities=frozenset({"BLOCCANTE"})))) == Decimal("100.00")
    by_scope = kpi.iaa_by_scope([p], AS_OF, Filters())
    assert {k: pct(v) for k, v in by_scope.items()} == {
        "ADERENZA": Decimal("100.00"), "DOCUMENTALE": Decimal("0.00"),
        "PRESIDIO": Decimal("100.00"), "RESILIENZA": Decimal("100.00"),
    }  # fmt: skip
    assert list(kpi.iaa_by_scope([p], AS_OF, Filters(scopes=frozenset({"PRESIDIO"})))) == ["PRESIDIO"]


def test_ambito_senza_controlli_applicabili_esclude_il_progetto_dalla_media():
    p1 = project("P1", [sess(D(2026, 11, 1), {"DOC_01": NC, "DOC_02": NC})])
    p2 = project("P2", [sess(D(2026, 11, 1), {"DOC_01": NA, "DOC_02": NA})])  # nessun applicabile in DOCUMENTALE
    assert pct(kpi.iaa_by_scope([p1, p2], AS_OF, Filters())["DOCUMENTALE"]) == Decimal("0.00")  # non 50


def test_iaa_per_ufficio_e_architetto():
    by_office = {g["name"]: (g["projects"], pct(g["iaa"])) for g in kpi.iaa_group(kpi.perimeter(two_projects(), AS_OF, Filters()), "office")}
    assert by_office == {"Ufficio 1": (1, Decimal("100.00")), "Ufficio 2": (1, Decimal("80.00"))}
    assert [g["name"] for g in kpi.iaa_group(kpi.perimeter(two_projects(), AS_OF, Filters()), "architect")] == ["Arch 1", "Arch 2"]


# ── Ricicli, effort, debiti e Board ────────────────────────────────────────


def test_ricicli_contano_solo_le_sessioni_eseguite_fino_a_as_of():
    p = project("P", [sess(D(2026, 1, 10), seq=1), sess(D(2026, 3, 10), seq=2), sess(D(2026, 5, 10), seq=3)], **NEXT_OK)
    rk = kpi.compute_dashboard([p], as_of=D(2026, 3, 10), date_from=D(2026, 1, 1))["ranking"]
    assert rk[0]["ricicli"] == 2  # la sessione di as_of è inclusa, quella del 10/5 no


def test_effort_periodo_inclusivo_e_architetto_assente():
    p1 = project("P1", [sess(D(2026, 1, 10), seq=1), sess(D(2026, 3, 10), seq=2, architect=(2, "Arch 2"))], owner=(1, "Arch 1"))
    p2 = project("P2", [sess(D(2026, 2, 10), architect=None)], owner=(2, "Arch 2"))
    portfolio = [p1, p2]
    views = kpi.perimeter(portfolio, D(2026, 3, 10), Filters())
    res = {e["name"]: e for e in kpi.effort(portfolio, views, D(2026, 1, 10), D(2026, 2, 10))}
    assert res["Arch 1"]["sessions"] == 1 and res["Arch 1"]["projects"] == 1 and res["Arch 1"]["owned"] == 1
    assert res["n.d."]["sessions"] == 1  # architetto assente: etichetta neutra
    assert res["Arch 2"]["sessions"] == 0 and res["Arch 2"]["owned"] == 1  # la sessione del 10/3 è fuori periodo
    wide = {e["name"]: e["sessions"] for e in kpi.effort(portfolio, views, D(2026, 1, 1), D(2026, 3, 10))}
    assert wide == {"Arch 1": 1, "Arch 2": 1, "n.d.": 1}


def test_debiti_stock_a_as_of_e_flussi_nel_periodo():
    debts = [
        DebtData("AA-01", D(2026, 10, 1), None, True, D(2026, 11, 20)),  # aperto e scaduto; creato il giorno `from`
        DebtData("AA-04", D(2026, 9, 1), AS_OF, True, D(2026, 12, 1)),  # chiuso il giorno as_of: non più aperto
        DebtData("AA-05", D(2026, 11, 25), None, True, D(2026, 12, 30)),  # creato il giorno as_of: aperto
        DebtData("AA-06", D(2026, 8, 1), D(2026, 10, 15), True, D(2026, 9, 1)),  # chiuso prima di as_of
        DebtData("DOC-01", D(2026, 10, 20), AS_OF + dt.timedelta(days=1), True, AS_OF),  # chiuso dopo as_of: aperto, scade oggi
    ]
    p = project("P", [sess(D(2026, 11, 1))], debts=debts)
    board = [BoardData("P", "AA-02", "IN_ATTESA"), BoardData("P", "AA-03", "APPROVATA_DEROGA"), BoardData("X", "AA-03", "RESPINTA")]
    res = kpi.debts_board([p], board, AS_OF, D(2026, 10, 1), AS_OF)
    assert res["open"] == 3 and res["overdue"] == 1  # scaduto = scadenza < as_of (DOC-01 scade oggi: non scaduto)
    assert res["created"] == 3 and res["closed"] == 2  # creati nel periodo: AA-01, AA-05, DOC-01; chiusi: AA-04, AA-06
    assert res["board"] == {"IN_ATTESA": 1, "APPROVATA_DEROGA": 1, "RESPINTA": 0}  # il progetto «X» è fuori perimetro


# ── Cruscotto completo ─────────────────────────────────────────────────────


def test_dashboard_struttura_e_coerenza():
    ps = two_projects()
    out = kpi.compute_dashboard(ps, as_of=D(2026, 3, 10), date_from=D(2026, 1, 1))
    cards = out["cards"]
    assert pct(cards["iaa_banca"]["value"]) == Decimal("90.00") and cards["projects"] == {"total": 2, "without_sessions": 0}
    assert cards["iaa_banca"]["projects_with_iaa"] == 2 and cards["iaa_banca"]["pooled"] is not None
    assert [r["code"] for r in out["ranking"]] == ["P2", "P1"]  # dal peggiore: P2 80% < P1 100%
    assert out["heatmap"]["projects"] == ["P1", "P2"] and len(out["heatmap"]["controls"]) == 15
    assert out["trend"][-1]["date"] == D(2026, 3, 10) and out["from"] == D(2026, 1, 1)
    assert {g["name"] for g in out["by_office"]} == {"Ufficio 1", "Ufficio 2"}
    empty = kpi.compute_dashboard([], as_of=AS_OF, date_from=D(2026, 1, 1))
    assert empty["cards"]["iaa_banca"]["value"] is None and empty["cards"]["coverage"]["pct"] is None
    assert empty["ranking"] == [] and empty["critical_controls"] == [] and empty["aging"]["mean_days"] is None


def test_from_non_cambia_gli_indicatori_di_stato():
    ps = two_projects()
    a = kpi.compute_dashboard(ps, as_of=D(2026, 3, 10), date_from=D(2026, 1, 1))
    b = kpi.compute_dashboard(ps, as_of=D(2026, 3, 10), date_from=D(2026, 3, 1))
    for key in ("iaa_banca", "blocking", "at_risk", "coverage", "projects"):
        assert a["cards"][key] == b["cards"][key]
    assert len(b["trend"]) < len(a["trend"])  # `from` agisce solo su trend/effort/flussi
