"""Payload sintetici (senza database) con la stessa forma degli snapshot M4 B1, per testare il renderer.

Servono per i casi limite: molti progetti, molti controlli, testi lunghi, stati vuoti, report storici.
I valori sono verosimili ma arbitrari: i test li confrontano con il testo estratto dal PDF.
"""

from __future__ import annotations

import copy
import datetime as dt
from typing import Any

SCOPES = ["ADERENZA", "DOCUMENTALE", "PRESIDIO", "RESILIENZA"]
OUTCOMES = ["CONFORME", "NON_CONFORME", "DA_REVISIONARE", "NON_APPLICABILE"]
LONG = (
    "Verifica approfondita della documentazione architetturale con riferimenti incrociati ai pattern, alle linee guida "
    "e agli ADR approvati, comprensiva di note operative molto lunghe che devono andare a capo senza essere troncate "
    "in nessuna cella della tabella e restare interamente leggibili: " + " ".join(f"parola{i}" for i in range(60)) + " FINE-TESTO-LUNGO"
)


def day(n: int) -> str:
    return (dt.date(2026, 1, 5) + dt.timedelta(days=9 * n)).isoformat()


def control_codes(n: int) -> list[str]:
    base = ["AA-01", "AA-02", "AA-03", "DOC-01", "DOC-02", "PRE-01", "PRE-02", "RES-01"]
    return (base + [f"XX-{i:02d}" for i in range(1, max(n - len(base), 0) + 1)])[:n]


def meta(kind: str, *, historical: bool, appendix: bool = True) -> dict[str, Any]:
    return {
        "kind": kind, "schema_version": "1", "generator_version": "reports-1.0", "canonical_version": 1,
        "as_of": "2026-11-25", "date_from": "2026-01-01", "preset": "custom", "generated_at": "2026-11-26T09:30:00+00:00",
        "generated_by": {"id": 1, "username": "demo.lead", "name": "Lea Lead"},
        "filters": {"statuses": ["ATTIVO", "IN_CHIUSURA", "SOSPESO"], "offices": [], "architects": [], "scopes": [], "priorities": [],
                    "preset": "custom", "weight_blocking": 2, "weight_non_blocking": 1, "readiness_days": 30, "coverage_days": 45},
        "options": {"include_project_appendix": appendix} if kind == "PORTFOLIO" else {},
        "kpi_params": {"weight_blocking": 2, "weight_non_blocking": 1, "readiness_days": 30, "coverage_days": 45},
        "catalog_versions": [{"code": "2026.1", "status": "PUBLISHED", "published_at": "2026-01-02T00:00:00+00:00"}],
        "historical": historical, "state_at_generation": ["next_verification", "board"] if historical else [],
    }


def portfolio(
    *, projects: int = 12, controls: int = 15, historical: bool = False, appendix: bool = True, long_text: bool = False, empty: bool = False
) -> dict[str, Any]:
    codes = control_codes(controls)
    if empty:
        projects = 0
    names = [f"Progetto {i:02d}" + (f" {LONG}" if long_text and i == 1 else "") for i in range(1, projects + 1)]
    pcodes = [f"SOL-2026-{i:03d}" for i in range(1, projects + 1)]
    ranking, heat_cells, appendix_rows, blocking_detail = [], {}, [], []
    for i, (code, name) in enumerate(zip(pcodes, names, strict=True)):
        iaa = f"{(i * 7) % 100:.2f}"
        state = ["ROSSO", "ARANCIONE", "VERDE"][i % 3]
        ranking.append(
            {"id": f"id-{i}", "code": code, "name": name, "status": "ATTIVO", "office": f"Ufficio {i % 4}", "architect": f"Architetto {i % 5}",
             "pm": "PM", "golive": None if i % 2 else "2027-01-15", "readiness": {"state": state, "reasons": ["motivo di prova"], "golive_missing": bool(i % 2)},
             "ricicli": 1 + i % 3, "last_date": "2026-11-01", "next_date": None if i % 4 else "2026-12-20", "next_state": "MANCANTE" if i % 4 else "OK",
             "iaa": iaa, "iaa_weighted": iaa, "completeness": "80.00", "blocking_open": i % 3, "blocking_non_conformi": 0}
        )
        heat_cells[code] = {c: OUTCOMES[(i + j) % 4] for j, c in enumerate(codes)}
        for c in codes[: i % 3]:
            blocking_detail.append({"project_id": f"id-{i}", "project": code, "name": name, "code": c, "outcome": "DA_REVISIONARE"})
        appendix_rows.append(
            {"id": f"id-{i}", "code": code, "name": name, "status": "ATTIVO", "office": f"Ufficio {i % 4}", "architect": f"Architetto {i % 5}", "pm": "PM",
             "golive": None, "readiness": {"state": state, "reasons": ["motivo di prova"], "golive_missing": True}, "ricicli": 2, "last_date": "2026-11-01",
             "next_date": None, "next_state": "MANCANTE", "iaa": iaa, "iaa_weighted": iaa, "completeness": "80.00",
             "counts": {"CONFORME": 8, "NON_CONFORME": 2, "DA_REVISIONARE": 3, "NON_APPLICABILE": 2},
             "blocking": {"total": i % 3, "non_conformi": 0, "da_revisionare": i % 3},
             "open_controls": [{"code": c, "priority": "BLOCCANTE", "scope": "ADERENZA", "outcome": "DA_REVISIONARE"} for c in codes[:3]],
             "debts_open": 0, "board_pending": 0, "series": [{"date": "2026-09-01", "iaa": "50.00"}, {"date": "2026-11-01", "iaa": iaa}]}
        )
    trend = [
        {"date": d, "projects": 0 if empty else projects, "iaa": None if empty else "66.67", "scopes": dict.fromkeys(SCOPES, None if empty else "70.00")}
        for d in ("2026-09-30", "2026-10-31", "2026-11-25")
    ]
    dashboard = {
        "as_of": "2026-11-25", "from": "2026-01-01",
        "cards": {
            "iaa_banca": {"value": None if empty else "65.91", "pooled": None if empty else "56.21", "delta_pp": None if empty else "0.18", "projects_with_iaa": projects},
            "iaa_weighted_banca": None if empty else "67.35", "completeness_banca": None if empty else "74.67",
            "projects": {"total": projects, "without_sessions": 0},
            "blocking": {"total": len(blocking_detail), "non_conformi": 0, "da_revisionare": len(blocking_detail), "projects": min(projects, 8)},
            "at_risk": {"red": projects // 3, "orange": projects // 3, "green": projects - 2 * (projects // 3), "without_golive": projects // 2, "projects": projects},
            "debts": {"open": 1, "overdue": 0},
            "coverage": {"covered": projects, "pct": None if empty else "100.0", "total": projects, "without_next_verification": pcodes[:3]},
        },
        "trend": trend,
        "by_office": [{"id": f"o{k}", "name": f"Ufficio {k}", "projects": 3, "iaa": "70.00"} for k in range(0 if empty else 4)],
        "by_architect": [{"id": "a", "name": "Sentinella Architetto", "projects": 1, "iaa": "10.00"}],  # non deve comparire nel PDF (IL-043)
        "by_scope": dict.fromkeys(SCOPES, None if empty else "70.00"),
        "ranking": ranking,
        "critical_controls": [
            {"code": c, "title": f"Titolo del controllo {c}", "priority": "BLOCCANTE" if k % 2 else "NON_BLOCCANTE", "scope": SCOPES[k % 4], "applicable": 10,
             "non_conformi": 2, "da_revisionare": 3, "not_applicable": 2, "critical": 5, "critical_pct": "50.00", "projects": 12}
            for k, c in enumerate([] if empty else codes)
        ],
        "blocking_detail": blocking_detail,
        "heatmap": {"projects": pcodes, "controls": [] if empty else codes, "cells": heat_cells, "sessions": {}, "project_ids": {}, "titles": {}},
        "aging": {"episodes": 0 if empty else 3, "open": 0 if empty else 2, "closed": 0 if empty else 1, "mean_days": None if empty else "86.2", "median_days": None if empty else "68.0",
                  "open_list": [] if empty else [{"project": pcodes[0], "control": codes[0], "start": "2026-09-01", "end": None, "days": 85, "open": True}]},
        "effort": [], "debts_board": {"open": 1, "overdue": 0, "created": 1, "closed": 0, "board": {"APPROVATA_DEROGA": 0, "IN_ATTESA": 0, "RESPINTA": 0}},
    }
    return {
        "meta": meta("PORTFOLIO", historical=historical, appendix=appendix),
        "dashboard": dashboard,
        "offices": [{"id": f"o{k}", "name": f"Ufficio {k}", "projects": 3, "iaa": "70.00", "blocking": {"total": 2, "non_conformi": 0, "da_revisionare": 2}} for k in range(0 if empty else 4)],
        "debts_open": [] if empty else [{"project_id": "id-0", "project": pcodes[0], "name": names[0], "control": codes[0], "external_id": "#1", "owner": "Owner", "description": LONG if long_text else "Rientro", "due_date": None, "overdue": False}],
        "board_pending": [],
        "without_golive": [{"project_id": f"id-{i}", "project": c, "name": names[i], "status": "ATTIVO"} for i, c in enumerate(pcodes[::2])],
        "attention": [] if empty else [{"key": "blocking_open", "count": len(blocking_detail), "projects": pcodes[:5]}, {"key": "without_golive", "count": projects // 2, "projects": pcodes[::2]}],
        "team": {"note": "Carico e presidio: dati fattuali, non una valutazione delle persone.", "from": "2026-01-01", "to": "2026-11-25",
                 "members": [] if empty else [{"id": "1", "name": "Anna Alfa", "sessions": 3, "projects": 2, "owned": 2}, {"id": "2", "name": "Bruno Beta", "sessions": 1, "projects": 1, "owned": 1}]},
        "catalogue": [{"version": "2026.1", "status": "PUBLISHED", "controls": [
            {"code": c, "title": f"Titolo {c}", "full_text": LONG if long_text else f"Testo del controllo {c}", "scope": SCOPES[k % 4], "priority": "BLOCCANTE", "procedure_ref": "PIA 02.08", "evidence_required": bool(k % 2)}
            for k, c in enumerate(codes)]}],
        "projects": appendix_rows if appendix else [],
    }


def project(*, historical: bool = False, sessions: int = 3, draft: bool = True, empty: bool = False, long_text: bool = False, draft_kpi: str | None = None) -> dict[str, Any]:
    codes = control_codes(15)
    session_rows = []
    for n in range(1, (0 if empty else sessions) + 1):
        is_draft = draft and n == sessions
        session_rows.append(
            {"id": f"s{n}", "seq": n, "status": "PIANIFICATA" if is_draft else "ESEGUITA", "draft": is_draft, "date": day(n), "planned_date": "2026-12-01" if is_draft else None,
             "executed_date": None if is_draft else day(n), "architect": "Anna Alfa", "office": "Ufficio 1", "pm": "PM", "next_verification_date": None,
             "summary": LONG if long_text and n == 1 else "", "copied_from_seq": n - 1 or None, "counts": {"CONFORME": 8, "NON_CONFORME": 2, "DA_REVISIONARE": 3, "NON_APPLICABILE": 2},
             "iaa": draft_kpi if is_draft else "66.67", "iaa_weighted": None if is_draft else "70.00", "completeness": None if is_draft else "80.00",
             "blocking": None if is_draft else {"total": 2, "non_conformi": 1, "da_revisionare": 1},
             "assessments": [{"code": c, "outcome": OUTCOMES[(k + n) % 4], "changed": k % 5 == 0 and n > 1, "note": LONG if long_text and k == 1 else "", "due_date": None, "action_owner": "", "debt": None, "board": None} for k, c in enumerate(codes)]}
        )
    last = next((s for s in reversed(session_rows) if not s["draft"]), None)
    open_points = [
        {"code": a["code"], "title": f"Titolo {a['code']}", "priority": "BLOCCANTE", "scope": "ADERENZA", "outcome": a["outcome"], "note": a["note"] or "nota", "due_date": None,
         "action_owner": "", "aging_days": 40 if a["outcome"] == "NON_CONFORME" else None, "debt": None, "board": None}
        for a in (last["assessments"] if last else []) if a["outcome"] in ("NON_CONFORME", "DA_REVISIONARE")
    ]
    ranking = {} if empty else {
        "id": "id-1", "code": "SOL-2026-777", "name": "Progetto di prova", "status": "ATTIVO", "office": "Ufficio 1", "architect": "Anna Alfa", "pm": "PM", "golive": None,
        "readiness": {"state": "ARANCIONE", "reasons": ["go-live mancante"], "golive_missing": True}, "ricicli": max(sessions - (1 if draft else 0), 0), "last_date": "2026-11-01",
        "next_date": "2026-12-01", "next_state": "OK", "iaa": "66.67", "iaa_weighted": "70.00", "completeness": "80.00", "blocking_open": 2, "blocking_non_conformi": 1,
    }
    return {
        "meta": meta("PROJECT", historical=historical),
        "dashboard": {"ranking": [ranking] if ranking else []},
        "project": {"id": "id-1", "code": "SOL-2026-777", "name": "Progetto di prova", "description": LONG if long_text else "", "status": "ATTIVO", "type": "", "demand_id": "",
                    "office": "Ufficio 1", "pm": "PM", "owner": "Anna Alfa", "co_architects": [], "suppliers": ["Fornitore"], "start_date": None, "golive_planned_date": None,
                    "end_planned_date": None, "catalog_version": "2026.1", "links": []},
        "controls": [{"code": c, "title": f"Titolo {c}", "scope": "ADERENZA", "priority": "BLOCCANTE" if k % 2 else "NON_BLOCCANTE", "evidence_required": False, "applicable": k != 14, "na_reason": "Motivo N.A." if k == 14 else ""} for k, c in enumerate(codes)],
        "sessions": session_rows,
        "open_points": open_points,
        "debts_open": [] if empty else [{"project_id": "id-1", "project": "SOL-2026-777", "name": "P", "control": "AA-01", "external_id": "#9", "owner": "Owner", "description": "Debito", "due_date": "2026-01-01", "overdue": True}],
        "board": [] if empty else [{"code": "AA-02", "status": "IN_ATTESA", "decision_date": None, "reference": "", "notes": "", "requested": "2026-10-01"}],
        "aging": [] if empty else [{"project": "SOL-2026-777", "control": "AA-02", "start": "2026-09-01", "end": None, "days": 85, "open": True}],
        "evidences": [] if empty else [{"session_seq": 1, "code": "AA-02", "kind": "LINK", "title": "Verbale", "url": "https://example.org/v", "file_name": "", "uploaded_by": "Anna Alfa", "created": "2026-10-02"}],
        "closure": {"checklist": {"items": [{"key": "session", "label": "Ultima sessione eseguita: #2", "ok": True, "detail": "2026-11-01"}, {"key": "pending", "label": "Nessun controllo «Da revisionare»", "ok": False, "detail": "Da valutare: AA-01."}],
                                  "blocking": ["x"], "proposed_outcome": "CERTIFICATO", "proposed_debts": [], "warnings": ["Evidenza richiesta ma assente: PRE-01."], "can_close": False, "session": None}, "record": None},
        "sessions_after_as_of": 0,
    }


def clone(payload: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(payload)
