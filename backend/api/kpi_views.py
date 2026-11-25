"""API M3: cruscotto KPI e parametri KPI (Discovery §5.4/§5.5-A, `docs/M3_KPI.md`).

`GET /kpi/dashboard` serializza `domain.kpi.compute_dashboard` (nessuna formula qui): gli indici
sono già percentuali con due decimali, le date ISO, gli id stringhe. I filtri restringono il
calcolo (A9); `to` = `as_of` per tutto, `from` solo per trend, effort e flussi (A8).
"""

from __future__ import annotations

import datetime as dt
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.models import ControlDefinition
from core.exceptions import PreconditionRequired, RuleViolation, StaleResource
from core.models import AdminAuditEvent, KpiSettings
from core.permissions import CanManagePrivileges, CanReadPortfolio
from domain import kpi
from projects.models import Project

PRESETS = {"30": 30, "90": 90, "365": 365}
DEFAULT_PRESET = "365"


def _round(value: Decimal | None, places: int) -> str | None:
    if value is None:
        return None
    return str(Decimal(value).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def _pct(ratio: Decimal | None) -> str | None:
    value = kpi.pct(ratio)
    return None if value is None else str(value)


# ── Filtri ─────────────────────────────────────────────────────────────────


class DashboardQuery(serializers.Serializer):
    as_of = serializers.DateField(required=False)
    preset = serializers.ChoiceField(choices=[*PRESETS, "ytd", "custom"], required=False)
    date_from = serializers.DateField(required=False)
    office = serializers.ListField(child=serializers.UUIDField(), required=False)
    architect = serializers.ListField(child=serializers.IntegerField(), required=False)
    status = serializers.ListField(child=serializers.ChoiceField(choices=Project.Status.choices), required=False)
    scope = serializers.ListField(child=serializers.ChoiceField(choices=ControlDefinition.Scope.choices), required=False)
    priority = serializers.ListField(
        child=serializers.ChoiceField(choices=ControlDefinition.Priority.choices), required=False
    )


def parse_query(params) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for key in ("as_of", "preset"):
        if params.get(key):
            data[key] = params[key]
    if params.get("from"):
        data["date_from"] = params["from"]
    for key in ("office", "architect", "status", "scope", "priority"):
        raw = params.get(key)
        if raw:
            data[key] = [item for item in raw.split(",") if item]
    serializer = DashboardQuery(data=data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def resolve_period(q: dict[str, Any]) -> tuple[dt.date, dt.date, str]:
    today = timezone.localdate()
    as_of = q.get("as_of", today)
    if as_of > today:
        raise RuleViolation("R1", "La data di riferimento non può essere futura: le sessioni future non contano (R1).", field="as_of")
    preset = q.get("preset") or ("custom" if "date_from" in q else DEFAULT_PRESET)
    if preset == "custom":
        if "date_from" not in q:
            raise RuleViolation("KPI", "Per il periodo personalizzato indica la data iniziale.", field="from")
        start = q["date_from"]
    elif preset == "ytd":
        start = dt.date(as_of.year, 1, 1)
    else:
        start = as_of - dt.timedelta(days=PRESETS[preset])
    if start > as_of:
        raise RuleViolation("KPI", "La data iniziale non può seguire la data di riferimento.", field="from")
    return as_of, start, preset


def build_filters(q: dict[str, Any]) -> kpi.Filters:
    return kpi.Filters(
        statuses=frozenset(q["status"]) if q.get("status") else kpi.DEFAULT_STATUSES,
        offices=frozenset(q.get("office", ())),
        architects=frozenset(q.get("architect", ())),
        scopes=frozenset(q.get("scope", ())),
        priorities=frozenset(q.get("priority", ())),
    )


# ── Presentazione ──────────────────────────────────────────────────────────


def present(out: dict[str, Any]) -> dict[str, Any]:
    """Converte i rapporti 0..1 in percentuali e gli id in stringhe; nessun calcolo di KPI."""
    cards = out["cards"]
    cov = cards["coverage"]
    return {
        "as_of": out["as_of"],
        "from": out["from"],
        "cards": {
            "iaa_banca": {
                "value": _pct(cards["iaa_banca"]["value"]),
                "pooled": _pct(cards["iaa_banca"]["pooled"]),
                "delta_pp": _round(cards["iaa_banca"]["delta_pp"], 2),
                "projects_with_iaa": cards["iaa_banca"]["projects_with_iaa"],
            },
            "iaa_weighted_banca": _pct(cards["iaa_weighted_banca"]),
            "completeness_banca": _pct(cards["completeness_banca"]),
            "projects": cards["projects"],
            "blocking": cards["blocking"],
            "at_risk": cards["at_risk"],
            "debts": cards["debts"],
            "coverage": {**cov, "pct": _round(cov["pct"], 1)},
        },
        "trend": [
            {
                "date": p["date"],
                "projects": p["projects"],
                "iaa": _pct(p["iaa"]),
                "scopes": {s: _pct(v) for s, v in p["scopes"].items()},
            }
            for p in out["trend"]
        ],
        "by_office": [{**g, "id": str(g["id"]), "iaa": _pct(g["iaa"])} for g in out["by_office"]],
        "by_architect": [{**g, "id": str(g["id"]), "iaa": _pct(g["iaa"])} for g in out["by_architect"]],
        "by_scope": {s: _pct(v) for s, v in out["by_scope"].items()},
        "ranking": [
            {
                **r,
                "id": str(r["id"]),
                "iaa": _pct(r["iaa"]),
                "iaa_weighted": _pct(r["iaa_weighted"]),
                "completeness": _pct(r["completeness"]),
            }
            for r in out["ranking"]
        ],
        "critical_controls": [{**c, "critical_pct": _round(c["critical_pct"], 2)} for c in out["critical_controls"]],
        "blocking_detail": [{**b, "project_id": str(b["project_id"])} for b in out["blocking_detail"]],
        "heatmap": {
            **out["heatmap"],
            "sessions": {code: str(sid) for code, sid in out["heatmap"]["sessions"].items()},
            "project_ids": {code: str(pid) for code, pid in out["heatmap"]["project_ids"].items()},
        },
        "aging": {
            **out["aging"],
            "mean_days": _round(out["aging"]["mean_days"], 1),
            "median_days": _round(out["aging"]["median_days"], 1),
        },
        "effort": [{**e, "id": None if e["id"] is None else str(e["id"])} for e in out["effort"]],
        "debts_board": out["debts_board"],
    }


def settings_payload(s: KpiSettings) -> dict[str, Any]:
    return {
        "weight_blocking": s.weight_blocking,
        "weight_non_blocking": s.weight_non_blocking,
        "readiness_days": s.readiness_days,
        "coverage_days": s.coverage_days,
        "version": s.version,
        "updated_at": s.updated_at,
        "updated_by": (s.updated_by.get_full_name() or s.updated_by.username) if s.updated_by else None,
    }


class DashboardView(APIView):
    """KPI del cruscotto a una data di riferimento, con filtri globali e drill-down."""

    permission_classes = [CanReadPortfolio]
    pagination_class = None

    def get(self, request) -> Response:
        q = parse_query(request.query_params)
        as_of, start, preset = resolve_period(q)
        filters = build_filters(q)
        params = kpi.KpiParams.from_settings()
        portfolio = kpi.load_portfolio()
        out = kpi.compute_dashboard(
            portfolio, as_of=as_of, date_from=start, filters=filters, params=params, board=kpi.load_board()
        )
        body = present(out)
        body["applied"] = {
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
        options = kpi.filter_options(portfolio, as_of)
        body["options"] = {
            "offices": [{**o, "id": str(o["id"])} for o in options["offices"]],
            "architects": options["architects"],
            "statuses": [{"id": v, "name": label} for v, label in Project.Status.choices],
            "scopes": [{"id": v, "name": label} for v, label in ControlDefinition.Scope.choices],
            "priorities": [{"id": v, "name": label} for v, label in ControlDefinition.Priority.choices],
        }
        return Response(body)


class SettingsWriteSerializer(serializers.Serializer):
    weight_blocking = serializers.IntegerField(min_value=1, max_value=10, required=False)
    weight_non_blocking = serializers.IntegerField(min_value=1, max_value=10, required=False)
    readiness_days = serializers.IntegerField(min_value=1, max_value=365, required=False)
    coverage_days = serializers.IntegerField(min_value=1, max_value=365, required=False)
    expected_version = serializers.IntegerField(required=False)


class SettingsView(APIView):
    """Parametri KPI: lettura per tutti, modifica solo Admin (`privileges.manage`), con lock e audit.

    Un cambio ricalcola retroattivamente i KPI (nessuno snapshot fino a M4).
    """

    def get_permissions(self):
        return [CanManagePrivileges() if self.request.method == "PATCH" else CanReadPortfolio()]

    def get(self, request) -> Response:
        return Response(settings_payload(KpiSettings.get_solo()))

    def patch(self, request) -> Response:
        payload = SettingsWriteSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        data = dict(payload.validated_data)
        expected = data.pop("expected_version", None)
        if expected is None:
            raise PreconditionRequired()
        current = KpiSettings.get_solo()
        if expected != current.version:
            raise StaleResource()
        before = {k: getattr(current, k) for k in data}
        for name, value in data.items():
            setattr(current, name, value)
        changed = {k: (before[k], v) for k, v in data.items() if before[k] != v}
        if changed:
            current.save()
            AdminAuditEvent.record(
                "kpi.settings_changed", "KpiSettings", current.pk, "Parametri KPI",
                {"changes": {k: {"from": a, "to": b} for k, (a, b) in changed.items()}},
            )  # fmt: skip
        return Response(settings_payload(current))
