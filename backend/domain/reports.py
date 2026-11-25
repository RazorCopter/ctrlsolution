"""Snapshot dei report e artefatti PDF (M4 B1): creazione, verifica di integrità, registrazione dei file.

Flusso: `assembla payload (domain.report_payload) -> JSON canonico -> SHA-256 -> ReportSnapshot (immutabile)`.
Il rendering (B2) legge **solo** lo snapshot; ogni rendering produce un nuovo `ReportFile` (mai sovrascritto).
Il dominio non conosce HTTP: solleva `RuleViolation` di `core`.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from typing import Any

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from core.exceptions import RuleViolation
from core.models import AdminAuditEvent
from domain import kpi
from domain.report_payload import (
    GENERATOR_VERSION,
    SCHEMA_VERSION,
    build_portfolio_payload,
    build_project_payload,
)
from projects.models import Project
from reports.canonical import canonical_dumps, payload_sha256
from reports.models import ReportFile, ReportSnapshot

DEFAULT_PERIOD_DAYS = 365  # stesso default del cruscotto (preset 365)

def _validate_period(as_of: dt.date, date_from: dt.date, now: dt.datetime) -> None:
    if as_of > timezone.localdate(now):
        raise RuleViolation("R1", "La data di riferimento non può essere futura: le sessioni future non contano (R1).", field="as_of")
    if date_from > as_of:
        raise RuleViolation("KPI", "La data iniziale non può seguire la data di riferimento.", field="from")


def _author(user: Any) -> dict[str, Any]:
    if user is None or not getattr(user, "pk", None):
        return {"generated_by_user_id": None, "generated_by_username": "", "generated_by_name": ""}
    return {
        "generated_by_user_id": user.pk,
        "generated_by_username": user.username,
        "generated_by_name": user.get_full_name() or user.username,
    }


def _persist(
    kind: str, payload: dict[str, Any], *, project: Project | None, as_of: dt.date, date_from: dt.date, now: dt.datetime, user: Any
) -> ReportSnapshot:
    meta = payload["meta"]
    canonical = canonical_dumps(payload)

    stored = json.loads(canonical)  # ciò che si salva è esattamente ciò che si è hashato
    snapshot = ReportSnapshot(
        kind=kind, project=project, project_code=project.code if project else "", as_of=as_of, date_from=date_from,
        filters=meta["filters"], options=meta["options"], generated_at=now, **_author(user),
        schema_version=SCHEMA_VERSION, generator_version=GENERATOR_VERSION, catalog_versions=meta["catalog_versions"],
        kpi_params=meta["kpi_params"], payload=stored, payload_sha256=payload_sha256(stored),
    )  # fmt: skip
    snapshot.save()
    AdminAuditEvent.record(
        "report.generated", "ReportSnapshot", snapshot.pk, str(snapshot),
        {
            "kind": kind, "project": snapshot.project_code, "as_of": as_of.isoformat(), "from": date_from.isoformat(),
            "payload_sha256": snapshot.payload_sha256, "options": snapshot.options, "historical": meta["historical"],
        },
        actor=user,
    )  # fmt: skip
    return snapshot


@transaction.atomic
def create_portfolio_snapshot(
    *,
    as_of: dt.date | None = None,
    date_from: dt.date | None = None,
    preset: str = "custom",
    filters: kpi.Filters | None = None,
    params: kpi.KpiParams | None = None,
    include_project_appendix: bool = True,
    user: Any = None,
    now: dt.datetime | None = None,
) -> ReportSnapshot:
    """Congela il report di portafoglio: cruscotto M3 + sezioni di dettaglio (+ Appendice A se richiesta)."""
    now = now or timezone.now()
    as_of = as_of or timezone.localdate(now)
    date_from = date_from or as_of - dt.timedelta(days=DEFAULT_PERIOD_DAYS)
    _validate_period(as_of, date_from, now)
    payload = build_portfolio_payload(
        as_of=as_of, date_from=date_from, preset=preset, filters=filters or kpi.Filters(),
        params=params or kpi.KpiParams.from_settings(), include_project_appendix=bool(include_project_appendix),
        generated_at=now, generated_by=user,
    )  # fmt: skip
    return _persist(ReportSnapshot.Kind.PORTFOLIO, payload, project=None, as_of=as_of, date_from=date_from, now=now, user=user)


@transaction.atomic
def create_project_snapshot(
    project: Project,
    *,
    as_of: dt.date | None = None,
    date_from: dt.date | None = None,
    params: kpi.KpiParams | None = None,
    user: Any = None,
    now: dt.datetime | None = None,
) -> ReportSnapshot:
    """Congela la scheda di un progetto (qualunque stato) con matrice sessioni, punti aperti, debiti, Board."""
    now = now or timezone.now()
    as_of = as_of or timezone.localdate(now)
    date_from = date_from or as_of - dt.timedelta(days=DEFAULT_PERIOD_DAYS)
    _validate_period(as_of, date_from, now)
    payload = build_project_payload(
        project, as_of=as_of, date_from=date_from, params=params or kpi.KpiParams.from_settings(),
        generated_at=now, generated_by=user,
    )  # fmt: skip
    return _persist(ReportSnapshot.Kind.PROJECT, payload, project=project, as_of=as_of, date_from=date_from, now=now, user=user)


def snapshot_integrity(snapshot: ReportSnapshot) -> dict[str, Any]:
    """Rilegge lo snapshot dal database e ne ricalcola l'hash: `intact` è falso se il payload è stato alterato."""
    fresh = ReportSnapshot.objects.get(pk=snapshot.pk)
    computed = fresh.computed_sha256()
    return {"intact": computed == fresh.payload_sha256, "stored": fresh.payload_sha256, "computed": computed}


# ── Artefatti PDF ──────────────────────────────────────────────────────────


def store_report_file(
    snapshot: ReportSnapshot,
    data: bytes,
    *,
    pages: int | None = None,
    renderer: str,
    renderer_version: str,
    user: Any = None,
) -> ReportFile:
    """Registra un PDF READY. Non sovrascrive mai: ogni rendering crea una nuova riga e un nuovo file."""
    report_file = ReportFile(
        snapshot=snapshot, status=ReportFile.Status.READY, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
        pages=pages, renderer=renderer, renderer_version=renderer_version,
        created_by_username=getattr(user, "username", "") or "",
    )  # fmt: skip
    report_file.file.save(f"{snapshot.pk}_{report_file.pk}.pdf", ContentFile(data), save=False)
    report_file.save()
    return report_file


def store_report_failure(
    snapshot: ReportSnapshot, error: str, *, renderer: str, renderer_version: str, user: Any = None
) -> ReportFile:
    """Registra un rendering fallito (lo snapshot resta valido) con audit `report.failed`."""
    report_file = ReportFile.objects.create(
        snapshot=snapshot, status=ReportFile.Status.FAILED, error=error.strip()[:2000] or "errore sconosciuto",
        renderer=renderer, renderer_version=renderer_version, created_by_username=getattr(user, "username", "") or "",
    )  # fmt: skip
    AdminAuditEvent.record(
        "report.failed", "ReportSnapshot", snapshot.pk, str(snapshot),
        {"error": report_file.error, "renderer": renderer, "renderer_version": renderer_version}, actor=user,
    )  # fmt: skip
    return report_file


def verify_report_file(report_file: ReportFile) -> bool:
    """Un PDF READY è integro se il file su disco ha lo stesso SHA-256 e la stessa dimensione registrati."""
    if report_file.status != ReportFile.Status.READY or not report_file.file:
        return False
    with report_file.file.open("rb") as handle:
        data = handle.read()
    return hashlib.sha256(data).hexdigest() == report_file.sha256 and len(data) == report_file.bytes

