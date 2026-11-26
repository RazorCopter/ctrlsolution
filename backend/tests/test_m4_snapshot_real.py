"""M4 · Blocco 1: riconciliazione degli snapshot con i valori di riferimento M3 sul dataset Excel reale (25/11/2026).

Il payload deve riportare esattamente i valori del motore M3 (e, per gli IAA di progetto, delle funzioni M1):
nessun ricalcolo nel report.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

import pytest

from assessments.models import BoardDecision, VerificationSession
from domain import kpi as k
from domain import reports
from projects.models import Project
from reports.models import ReportSnapshot

D = dt.date
pytestmark = [pytest.mark.django_db, pytest.mark.xlsx]


@pytest.fixture
def snap(imported, as_of):
    return reports.create_portfolio_snapshot(as_of=as_of, date_from=D(2026, 1, 1))


def code_of(sheet_part: str) -> str:
    return Project.objects.get(legacy_sheet_name__icontains=sheet_part).code


def test_cruscotto_nel_payload_coincide_con_i_valori_di_riferimento(snap, as_of):
    p = snap.payload
    cards = p["dashboard"]["cards"]
    assert (cards["iaa_banca"]["value"], cards["iaa_banca"]["pooled"], cards["iaa_weighted_banca"]) == ("65.91", "56.21", "67.35")
    assert cards["completeness_banca"] == "74.67" and cards["projects"] == {"total": 15, "without_sessions": 0}
    assert {g["name"]: g["iaa"] for g in p["dashboard"]["by_office"]} == {
        "Data & BI": "76.13", "Gestione Canali": "72.62", "Canali Diretti IT": "66.67", "Rete di Vendita IT": "53.33",
    }  # fmt: skip
    assert cards["blocking"] == {"total": 33, "non_conformi": 2, "da_revisionare": 31, "projects": 9}
    assert (cards["coverage"]["covered"], cards["coverage"]["total"], cards["coverage"]["pct"]) == (14, 15, "93.3")
    assert len(cards["coverage"]["without_next_verification"]) == 12
    assert cards["at_risk"] == {"red": 0, "orange": 15, "green": 0, "without_golive": 15, "projects": 15}
    crit = {c["code"]: c for c in p["dashboard"]["critical_controls"]}
    assert (crit["DOC-01"]["applicable"], crit["DOC-01"]["non_conformi"], crit["DOC-01"]["da_revisionare"]) == (12, 4, 7)
    assert (crit["DOC-02"]["applicable"], crit["DOC-02"]["non_conformi"], crit["DOC-02"]["da_revisionare"]) == (12, 4, 6)
    assert crit["DOC-01"]["not_applicable"] == 3
    aging = p["dashboard"]["aging"]
    assert (aging["episodes"], aging["open"], aging["closed"], aging["mean_days"], aging["median_days"]) == (14, 12, 2, "86.2", "68.0")
    assert [t["iaa"] for t in p["dashboard"]["trend"]][-1] == "65.91"
    assert sum(r["ricicli"] for r in p["dashboard"]["ranking"]) == VerificationSession.objects.filter(status="ESEGUITA").count() == 27
    assert p["meta"]["historical"] is True and p["meta"]["state_at_generation"] == ["next_verification", "board"]  # IL-038


def test_sezioni_di_dettaglio_riconciliate_con_il_dominio(snap):
    p = snap.payload
    # bloccanti per ufficio: la somma è il 33 del cruscotto, NC/DR distinti (2 + 31)
    assert sum(o["blocking"]["total"] for o in p["offices"]) == 33
    assert sum(o["blocking"]["non_conformi"] for o in p["offices"]) == 2
    assert sum(o["blocking"]["da_revisionare"] for o in p["offices"]) == 31
    assert {o["name"]: o["iaa"] for o in p["offices"]} == {g["name"]: g["iaa"] for g in p["dashboard"]["by_office"]}
    # 15/15 senza go-live (ARANCIONE, mai ROSSO): elenco completo e nessun «progetto a rischio» rosso
    assert len(p["without_golive"]) == 15
    keys = {a["key"]: a for a in p["attention"]}
    assert keys["without_golive"]["count"] == 15 and "red_projects" not in keys
    assert keys["blocking_open"]["count"] == 33 and len(keys["blocking_open"]["projects"]) == 9
    assert len(keys["without_next_verification"]["projects"]) == 12
    # debito #306234 (Profittability) e Board: stesso numero della base dati
    (debt,) = p["debts_open"]
    assert (debt["external_id"], debt["project"], debt["due_date"], debt["overdue"]) == ("#306234", code_of("Profittability"), None, False)
    assert len(p["board_pending"]) == BoardDecision.objects.filter(status="IN_ATTESA").count() == p["dashboard"]["debts_board"]["board"]["IN_ATTESA"]
    # il Team elenca gli architetti con le sessioni del periodo (solo carico, ordine alfabetico)
    members = p["team"]["members"]
    assert [m["name"] for m in members] == sorted(m["name"] for m in members)
    assert {m["name"]: m["sessions"] for m in members if m["sessions"]} == {
        "Fabio Borsotti": 14, "Salvatore Angelo Di Salvo": 6, "Nadia Barulli": 5, "Gabriele Cataldo": 1, "Gianvito Bleve": 1,
    }  # fmt: skip


def test_appendice_a_valori_per_progetto_coincidono_con_m1(snap, as_of):
    apx = {p["code"]: p for p in snap.payload["projects"]}
    assert len(apx) == 15
    for project in Project.objects.all():
        expected = k.pct(k.project_iaa(project, as_of))
        assert apx[project.code]["iaa"] == (None if expected is None else str(expected)), project.code  # funzioni M1
    assert sum(p["blocking"]["total"] for p in apx.values()) == 33
    assert sum(p["blocking"]["non_conformi"] for p in apx.values()) == 2
    assert sum(len(p["open_controls"]) for p in apx.values()) == sum(
        c["critical"] for c in snap.payload["dashboard"]["critical_controls"]
    )  # NC + DR su tutti i controlli applicabili = punti aperti
    assert all(p["readiness"]["state"] == "ARANCIONE" for p in apx.values())


def test_catalogo_nel_payload_ha_i_15_controlli(snap):
    (catalog,) = snap.payload["catalogue"]
    assert catalog["version"] == "2026.1" and len(catalog["controls"]) == 15


# ── Schede progetto di riferimento ─────────────────────────────────────────


def sheet(sheet_part: str, as_of: dt.date) -> dict:
    project = Project.objects.get(legacy_sheet_name__icontains=sheet_part)
    return reports.create_project_snapshot(project, as_of=as_of, date_from=D(2026, 1, 1)).payload


def test_scheda_profittability(imported, as_of):
    p = sheet("Profittability", as_of)
    sessions = p["sessions"]
    assert [(s["status"], s["iaa"]) for s in sessions] == [("ESEGUITA", "66.67"), ("ESEGUITA", "78.57"), ("ESEGUITA", "78.57"), ("PIANIFICATA", None)]
    (row,) = p["dashboard"]["ranking"]
    assert (row["iaa"], row["iaa_weighted"], row["blocking_open"], row["blocking_non_conformi"]) == ("78.57", "81.82", 1, 0)
    assert [sum(a["changed"] for a in s["assessments"]) for s in sessions] == [0, 4, 0, 0]  # 4 esiti cambiati, tutti in S2
    assert {e["control"]: e["days"] for e in p["aging"] if e["open"]} == {"DOC-01": 68, "DOC-02": 68}  # episodi nati da un NC in S1
    (debt,) = p["debts_open"]
    assert (debt["external_id"], debt["due_date"], debt["overdue"]) == ("#306234", None, False)
    assert [(o["code"], o["priority"], o["outcome"], o["aging_days"]) for o in p["open_points"]] == [("AA-02", "BLOCCANTE", "DA_REVISIONARE", None), ("DOC-01", "NON_BLOCCANTE", "DA_REVISIONARE", 68), ("DOC-02", "NON_BLOCCANTE", "DA_REVISIONARE", 68)]  # aging solo da NC: i DR non hanno anzianità propria
    assert len(p["sessions"][-1]["assessments"]) == 15
    assert p["sessions"][-1]["draft"] is True and p["sessions"][-1]["blocking"] is None  # R1: la bozza non produce KPI
    assert p["evidences"] == []  # il dataset reale non ha evidenze


def test_scheda_target_market_quasi_tutto_da_revisionare(imported, as_of):
    p = sheet("TARGET MARKET", as_of)
    (row,) = p["dashboard"]["ranking"]
    assert (row["iaa"], row["completeness"], row["blocking_open"]) == ("6.67", "6.67", 8)
    assert all(a["outcome"] in ("DA_REVISIONARE", "CONFORME", "NON_APPLICABILE") for a in p["sessions"][0]["assessments"])
    assert not any(o["note"] for o in p["open_points"])  # nessuna nota nel dato reale


def test_scheda_bonifici_sessioni_identiche_e_aging(imported, as_of):
    p = sheet("Bonifici", as_of)
    executed = [s for s in p["sessions"] if not s["draft"]]
    assert len(executed) == 6 and {s["iaa"] for s in executed} == {"66.67"}
    assert executed[-1]["counts"]["NON_APPLICABILE"] == 9
    assert max(e["days"] for e in p["aging"] if e["open"]) == 198


def test_scheda_segnaletico_unico_bloccante_non_conforme(imported, as_of):
    p = sheet("Segnaletico", as_of)
    executed = [s for s in p["sessions"] if not s["draft"]]
    assert [s["iaa"] for s in executed] == ["70.00", "90.00"]
    nc = [o for o in p["open_points"] if o["priority"] == "BLOCCANTE" and o["outcome"] == "NON_CONFORME"]
    assert [(o["code"], o["aging_days"]) for o in nc] == [("PRE-02", 9)]
    assert executed[-1]["counts"]["NON_APPLICABILE"] == 5


def test_snapshot_reale_immutabile_e_integro(snap):
    assert ReportSnapshot.objects.get(pk=snap.pk).is_intact()
    assert Decimal(snap.payload["dashboard"]["cards"]["iaa_banca"]["value"]) == Decimal("65.91")


def test_il_042_il_debito_importato_nasce_alla_data_di_riferimento_dell_import(imported, as_of):
    from django.utils import timezone

    from assessments.models import TechnicalDebt

    debt = TechnicalDebt.objects.get(external_id="#306234")
    assert timezone.localdate(debt.created_at) == as_of  # non l'ora dell'import: i KPI non dipendono dall'orologio
