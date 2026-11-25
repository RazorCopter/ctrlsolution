"""Presentazione del cruscotto KPI: da `compute_dashboard` al corpo JSON dell'API (e dei report).

Nessuna formula: converte i rapporti 0..1 in percentuali a 2 decimali (stringhe), gli id in stringhe e
descrive i filtri applicati. Vive nel dominio (e non nelle view) perché la usano sia `GET /kpi/dashboard`
sia gli snapshot dei report (M4): così `ReportSnapshot.payload["dashboard"]` coincide con l'API.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from domain import kpi


def fmt_round(value: Decimal | None, places: int) -> str | None:
    if value is None:
        return None
    return str(Decimal(value).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def fmt_pct(ratio: Decimal | None) -> str | None:
    value = kpi.pct(ratio)
    return None if value is None else str(value)


def present(out: dict[str, Any]) -> dict[str, Any]:
    """Converte i rapporti 0..1 in percentuali e gli id in stringhe; nessun calcolo di KPI."""
    cards = out["cards"]
    cov = cards["coverage"]
    return {
        "as_of": out["as_of"],
        "from": out["from"],
        "cards": {
            "iaa_banca": {
                "value": fmt_pct(cards["iaa_banca"]["value"]),
                "pooled": fmt_pct(cards["iaa_banca"]["pooled"]),
                "delta_pp": fmt_round(cards["iaa_banca"]["delta_pp"], 2),
                "projects_with_iaa": cards["iaa_banca"]["projects_with_iaa"],
            },
            "iaa_weighted_banca": fmt_pct(cards["iaa_weighted_banca"]),
            "completeness_banca": fmt_pct(cards["completeness_banca"]),
            "projects": cards["projects"],
            "blocking": cards["blocking"],
            "at_risk": cards["at_risk"],
            "debts": cards["debts"],
            "coverage": {**cov, "pct": fmt_round(cov["pct"], 1)},
        },
        "trend": [
            {
                "date": p["date"],
                "projects": p["projects"],
                "iaa": fmt_pct(p["iaa"]),
                "scopes": {s: fmt_pct(v) for s, v in p["scopes"].items()},
            }
            for p in out["trend"]
        ],
        "by_office": [{**g, "id": str(g["id"]), "iaa": fmt_pct(g["iaa"])} for g in out["by_office"]],
        "by_architect": [{**g, "id": str(g["id"]), "iaa": fmt_pct(g["iaa"])} for g in out["by_architect"]],
        "by_scope": {s: fmt_pct(v) for s, v in out["by_scope"].items()},
        "ranking": [
            {
                **r,
                "id": str(r["id"]),
                "iaa": fmt_pct(r["iaa"]),
                "iaa_weighted": fmt_pct(r["iaa_weighted"]),
                "completeness": fmt_pct(r["completeness"]),
            }
            for r in out["ranking"]
        ],
        "critical_controls": [{**c, "critical_pct": fmt_round(c["critical_pct"], 2)} for c in out["critical_controls"]],
        "blocking_detail": [{**b, "project_id": str(b["project_id"])} for b in out["blocking_detail"]],
        "heatmap": {
            **out["heatmap"],
            "sessions": {code: str(sid) for code, sid in out["heatmap"]["sessions"].items()},
            "project_ids": {code: str(pid) for code, pid in out["heatmap"]["project_ids"].items()},
        },
        "aging": {
            **out["aging"],
            "mean_days": fmt_round(out["aging"]["mean_days"], 1),
            "median_days": fmt_round(out["aging"]["median_days"], 1),
        },
        "effort": [{**e, "id": None if e["id"] is None else str(e["id"])} for e in out["effort"]],
        "debts_board": out["debts_board"],
    }


def applied_payload(preset: str, filters: kpi.Filters, params: kpi.KpiParams) -> dict[str, Any]:
    """Filtri e parametri KPI effettivamente applicati (blocco `applied` dell'API, congelato nei report)."""
    return {
        "preset": preset,
        "statuses": sorted(filters.statuses),
        "offices": sorted(str(o) for o in filters.offices),
        "architects": sorted(filters.architects),
        "scopes": sorted(filters.scopes),
        "priorities": sorted(filters.priorities),
        "weight_blocking": int(params.weight_blocking),
        "weight_non_blocking": int(params.weight_non_blocking),
        "readiness_days": params.readiness_days,
        "coverage_days": params.coverage_days,
    }
