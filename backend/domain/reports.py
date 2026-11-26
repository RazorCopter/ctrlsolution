"""Snapshot dei report e artefatti PDF (M4 B1): creazione, verifica di integrità, registrazione dei file.

Flusso: `assembla payload (domain.report_payload) -> JSON canonico -> SHA-256 -> ReportSnapshot (immutabile)`.
Il rendering (B2) legge **solo** lo snapshot; ogni rendering produce un nuovo `ReportFile` (mai sovrascritto).
Il dominio non conosce HTTP: solleva `RuleViolation` di `core`.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import re
import time
from typing import Any

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from core.exceptions import DomainError, RuleViolation
from core.models import AdminAuditEvent
from domain import kpi
from domain.report_payload import (
    GENERATOR_VERSION,
    SCHEMA_VERSION,
    build_portfolio_payload,
    build_project_payload,
)
from projects.models import Project
from reports import render as renderer
from reports.canonical import canonical_dumps, payload_sha256
from reports.models import ReportFile, ReportSnapshot

DEFAULT_PERIOD_DAYS = 365  # stesso default del cruscotto (preset 365)

# M5 B3: logging applicativo (performance/diagnostica), distinto dall'audit utente
# (`AdminAuditEvent`, chi ha fatto cosa). Finisce su stdout in JSON strutturato come il resto
# dell'app (`config.settings.base.LOGGING`): nessuno stack di osservabilità aggiuntivo.
logger = logging.getLogger("reports.render")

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


class ReportIntegrityError(DomainError):
    """Snapshot o PDF non superano il controllo di integrità: nulla viene consegnato né renderizzato."""

    status_code = 409
    error_code = "report-integrita"
    default_detail = "Il report non supera il controllo di integrità."


class ReportFileMissing(ReportIntegrityError):
    error_code = "report-file-mancante"
    default_detail = "Il file PDF non è più disponibile sul server: usa «Renderizza di nuovo»."


class ReportFileTampered(ReportIntegrityError):
    error_code = "report-file-alterato"
    default_detail = "Il file PDF non coincide con quello generato (impronta SHA-256 diversa): download bloccato."


class ReportNotReady(DomainError):
    status_code = 409
    error_code = "report-non-pronto"
    default_detail = "Nessun PDF disponibile per questo report: usa «Riprova rendering»."


def _drop_stored(report_file: ReportFile) -> None:
    """Rimuove dallo storage un file scritto ma non registrato (nessun orfano)."""
    name = report_file.file.name if report_file.file else ""
    if name:
        report_file.file.storage.delete(name)


def store_report_file(
    snapshot: ReportSnapshot,
    data: bytes,
    *,
    pages: int | None = None,
    renderer: str,
    renderer_version: str,
    user: Any = None,
) -> ReportFile:
    """Registra un PDF READY. Non sovrascrive mai: ogni rendering crea una nuova riga e un nuovo file.

    Il file scritto viene riletto e confrontato con l'hash prima di registrare la riga; se qualcosa fallisce
    il file parziale viene eliminato.
    """
    digest = hashlib.sha256(data).hexdigest()
    report_file = ReportFile(
        snapshot=snapshot, status=ReportFile.Status.READY, sha256=digest, bytes=len(data),
        pages=pages, renderer=renderer, renderer_version=renderer_version,
        created_by_username=getattr(user, "username", "") or "",
    )  # fmt: skip
    report_file.file.save(f"{snapshot.pk}_{report_file.pk}.pdf", ContentFile(data), save=False)
    try:
        with report_file.file.open("rb") as handle:
            stored = handle.read()
        if hashlib.sha256(stored).hexdigest() != digest or len(stored) != len(data):
            raise ReportFileTampered("Il PDF scritto non coincide con quello generato.")
        report_file.save()
    except Exception:
        _drop_stored(report_file)
        raise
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
        {
            "error": report_file.error, "renderer": renderer, "renderer_version": renderer_version,
            "report_file": str(report_file.pk), "kind": snapshot.kind, "project": snapshot.project_code,
            "payload_sha256": snapshot.payload_sha256,
        },
        actor=user,
    )  # fmt: skip
    return report_file


def read_verified(report_file: ReportFile) -> bytes:
    """Legge il PDF e ne verifica esistenza, dimensione e SHA-256: solo così lo si può consegnare."""
    if report_file.status != ReportFile.Status.READY or not report_file.file:
        raise ReportNotReady()
    try:
        with report_file.file.open("rb") as handle:
            data = handle.read()
    except (FileNotFoundError, OSError) as exc:
        raise ReportFileMissing() from exc
    if hashlib.sha256(data).hexdigest() != report_file.sha256 or len(data) != report_file.bytes:
        raise ReportFileTampered()
    return data


def verify_report_file(report_file: ReportFile) -> bool:
    """Un PDF READY è integro se il file su disco ha lo stesso SHA-256 e la stessa dimensione registrati."""
    try:
        read_verified(report_file)
    except DomainError:
        return False
    return True


_PATH = re.compile(r"([A-Za-z]:[\\/][^\s'\"]+|/[\w.\-]+(?:/[\w.\-]+)+)")


def safe_error(exc: BaseException) -> str:
    """Messaggio d'errore conservabile e mostrabile: tipo + messaggio senza percorsi del filesystem."""
    text = f"{type(exc).__name__}: {exc}".replace("\n", " ")
    return _PATH.sub("<percorso>", text)[:300]


def ensure_snapshot_intact(snapshot: ReportSnapshot, *, user: Any = None) -> None:
    """Prima di renderizzare si riverifica l'hash del payload: uno snapshot alterato non produce PDF."""
    check = snapshot_integrity(snapshot)
    if not check["intact"]:
        AdminAuditEvent.record(
            "report.integrity_failed", "ReportSnapshot", snapshot.pk, str(snapshot),
            {"stored": check["stored"], "computed": check["computed"], "phase": "render"}, actor=user,
        )  # fmt: skip
        raise ReportIntegrityError("Lo snapshot non supera il controllo di integrità (SHA-256 del payload): rendering annullato.")


def render_snapshot(snapshot: ReportSnapshot, *, user: Any = None) -> ReportFile:
    """Renderizza uno snapshot ESISTENTE e registra un NUOVO `ReportFile` (READY o FAILED).

    Non ricalcola né rilegge dati applicativi: legge solo `snapshot.payload`. Un fallimento del rendering non
    tocca lo snapshot né i file precedenti.
    """
    ensure_snapshot_intact(snapshot, user=user)
    first = not ReportFile.objects.filter(snapshot=snapshot).exists()
    started = time.monotonic()
    try:
        result = renderer.render(snapshot)
        duration_ms = round((time.monotonic() - started) * 1000)
        report_file = store_report_file(
            snapshot, result.bytes, pages=result.pages, renderer=result.renderer, renderer_version=result.version, user=user
        )  # fmt: skip
        logger.info(
            "report.render.completed",
            extra={
                "snapshot_id": str(snapshot.pk), "kind": snapshot.kind, "project": snapshot.project_code,
                "pages": result.pages, "duration_ms": duration_ms,
            },
        )  # fmt: skip
    except Exception as exc:
        duration_ms = round((time.monotonic() - started) * 1000)
        logger.warning(
            "report.render.failed",
            extra={
                "snapshot_id": str(snapshot.pk), "kind": snapshot.kind, "project": snapshot.project_code,
                "duration_ms": duration_ms, "error": type(exc).__name__,
            },
        )  # fmt: skip
        return store_report_failure(
            snapshot, safe_error(exc), renderer=renderer.RENDERER, renderer_version=renderer.RENDERER_VERSION, user=user
        )  # fmt: skip
    AdminAuditEvent.record(
        "report.rendered" if first else "report.rendered_again", "ReportSnapshot", snapshot.pk, str(snapshot),
        {
            "report_file": str(report_file.pk), "kind": snapshot.kind, "project": snapshot.project_code,
            "payload_sha256": snapshot.payload_sha256, "file_sha256": report_file.sha256, "bytes": report_file.bytes,
            "pages": report_file.pages, "renderer": report_file.renderer, "renderer_version": report_file.renderer_version,
        },
        actor=user,
    )  # fmt: skip
    return report_file
