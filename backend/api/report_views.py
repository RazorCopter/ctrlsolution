"""API M4 B3: generazione, elenco, dettaglio, download sicuro e nuovo rendering dei report PDF.

Pipeline: richiesta -> `ReportSnapshot` (immutabile) -> `reports.render.render(snapshot)` -> `ReportFile` -> download.
I filtri e il periodo di un report di portafoglio sono interpretati dalle stesse funzioni del cruscotto
(`kpi_views.parse_query / resolve_period / build_filters`): lo snapshot coincide con cio' che l'utente vede.
Il nuovo rendering riparte dallo snapshot esistente e non ricalcola nulla.
Capability unica: `reports.generate` (tutti i ruoli ammessi da M4); nessun vincolo di appartenenza al progetto.
"""

from __future__ import annotations

import datetime as dt
import re
import unicodedata
from typing import Any

import django_filters
from django.db.models import OuterRef, Prefetch, Subquery, Value
from django.db.models.fields.json import KT
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from api.kpi_views import build_filters, parse_query, resolve_period
from api.pagination import StandardCursorPagination
from core.exceptions import DomainError
from core.models import AdminAuditEvent
from core.permissions import CanGenerateReports
from domain import reports as report_domain
from projects.models import Project
from reports.models import ReportFile, ReportSnapshot

KIND_IN = {"portfolio": ReportSnapshot.Kind.PORTFOLIO, "project": ReportSnapshot.Kind.PROJECT}
KIND_OUT = {v: k for k, v in KIND_IN.items()}
DASHBOARD_KEYS = ("as_of", "preset", "from", "office", "architect", "status", "scope", "priority")
STATUSES = [ReportFile.Status.READY, ReportFile.Status.FAILED, "NONE"]


# ── Richiesta ──────────────────────────────────────────────────────────────


class ReportRequestSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=list(KIND_IN))
    project_id = serializers.UUIDField(required=False)
    include_project_appendix = serializers.BooleanField(required=False, default=True)


def dashboard_params(data: Any) -> dict[str, str]:
    """Il corpo JSON usa gli stessi nomi dei parametri del cruscotto (liste come array o stringhe CSV)."""
    params: dict[str, str] = {}
    for key in DASHBOARD_KEYS:
        value = data.get(key) if hasattr(data, "get") else None
        if key == "from" and value in (None, ""):
            value = data.get("date_from")
        if value in (None, "", []):
            continue
        params[key] = ",".join(str(v) for v in value) if isinstance(value, list | tuple) else str(value)
    return params


# ── Presentazione ──────────────────────────────────────────────────────────


def _file(f: ReportFile) -> dict[str, Any]:
    return {
        "id": str(f.pk), "status": f.status, "pages": f.pages, "bytes": f.bytes, "sha256": f.sha256 or None,
        "renderer": f.renderer, "renderer_version": f.renderer_version, "error": f.error or None,
        "created_at": f.created_at, "created_by": f.created_by_username or None,
    }  # fmt: skip


def report_title(s: ReportSnapshot, project_name: str | None) -> str:
    day = s.as_of.strftime("%d/%m/%Y")
    if s.kind == ReportSnapshot.Kind.PROJECT:
        return f"Scheda {s.project_code}{f' {project_name}' if project_name else ''} al {day}"
    return f"Report di portafoglio al {day}"


def report_dict(s: ReportSnapshot, *, detail: bool = False) -> dict[str, Any]:
    files = list(s.files.all())  # prefetch ordinato dal piu' recente
    latest = files[0] if files else None
    ready = next((f for f in files if f.status == ReportFile.Status.READY), None)
    shown = ready or latest
    name = getattr(s, "frozen_project_name", None)
    body: dict[str, Any] = {
        "id": str(s.pk), "kind": KIND_OUT[s.kind], "title": report_title(s, name),
        "project": {"id": str(s.project_id), "code": s.project_code, "name": name} if s.project_id else None,
        "as_of": s.as_of, "date_from": s.date_from, "preset": (s.filters or {}).get("preset"),
        "generated_at": s.generated_at,
        "generated_by": {"id": s.generated_by_user_id, "username": s.generated_by_username, "name": s.generated_by_name},
        "historical": s.as_of < timezone.localdate(s.generated_at),
        "options": s.options, "schema_version": s.schema_version, "generator_version": s.generator_version,
        "payload_sha256": s.payload_sha256,
        "status": latest.status if latest else "NONE",
        "latest_file": _file(latest) if latest else None, "ready_file": _file(ready) if ready else None,
        "files_count": len(files), "can_download": ready is not None,
        "pages": shown.pages if shown else None, "bytes": shown.bytes if shown else None,
        "renderer": shown.renderer if shown else None, "renderer_version": shown.renderer_version if shown else None,
        "file_sha256": ready.sha256 if ready else None,
    }  # fmt: skip
    if detail:
        body["filters"] = s.filters
        body["kpi_params"] = s.kpi_params
        body["catalog_versions"] = s.catalog_versions
        body["files"] = [_file(f) for f in files]
        body["payload_intact"] = report_domain.snapshot_integrity(s)["intact"]
        body["ready_file_intact"] = report_domain.verify_report_file(ready) if ready else None
    return body


def download_filename(s: ReportSnapshot, project_name: str | None) -> str:
    """Nome file leggibile e sicuro: solo ASCII alfanumerico, mai testo grezzo dai dati."""
    day = s.as_of.isoformat()
    if s.kind == ReportSnapshot.Kind.PORTFOLIO:
        return f"Portfolio_ControlliSolution_{day}.pdf"
    slug = unicodedata.normalize("NFKD", project_name or "").encode("ascii", "ignore").decode()
    slug = re.sub(r"[^A-Za-z0-9]+", "", slug.title())[:40]
    code = re.sub(r"[^A-Za-z0-9-]+", "", s.project_code)[:20] or "Progetto"
    return f"{code}_{slug}_{day}.pdf" if slug else f"{code}_{day}.pdf"


# ── Elenco ─────────────────────────────────────────────────────────────────


class ReportFilter(django_filters.FilterSet):
    kind = django_filters.CharFilter(method="filter_kind")
    status = django_filters.ChoiceFilter(field_name="latest_status", choices=[(s, s) for s in STATUSES])
    generated_by = django_filters.NumberFilter(field_name="generated_by_user_id")
    project = django_filters.UUIDFilter(field_name="project_id")
    as_of_from = django_filters.DateFilter(field_name="as_of", lookup_expr="gte")
    as_of_to = django_filters.DateFilter(field_name="as_of", lookup_expr="lte")
    generated_from = django_filters.DateFilter(field_name="generated_at", lookup_expr="date__gte")
    generated_to = django_filters.DateFilter(field_name="generated_at", lookup_expr="date__lte")

    class Meta:
        model = ReportSnapshot
        fields: list[str] = []

    def filter_kind(self, queryset, name, value):
        kind = KIND_IN.get(str(value).lower())
        return queryset.filter(kind=kind) if kind else queryset.none()


class ReportPagination(StandardCursorPagination):
    ordering = ("-generated_at", "-id")


class ReportViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Report PDF: la risorsa e' lo snapshot; i PDF sono i suoi `ReportFile` (storico dei rendering)."""

    permission_classes = [CanGenerateReports]
    pagination_class = ReportPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = ReportFilter
    lookup_value_regex = "[0-9a-fA-F-]{36}"

    def get_queryset(self):
        latest = ReportFile.objects.filter(snapshot=OuterRef("pk")).order_by("-created_at", "-id")
        return (
            ReportSnapshot.objects.defer("payload")
            .annotate(
                latest_status=Coalesce(Subquery(latest.values("status")[:1]), Value("NONE")),
                frozen_project_name=KT("payload__project__name"),
            )
            .prefetch_related(Prefetch("files", queryset=ReportFile.objects.order_by("-created_at", "-id")))
        )

    # ── lettura ────────────────────────────────────────────────────────────

    def list(self, request, *args, **kwargs) -> Response:
        page = self.paginate_queryset(self.filter_queryset(self.get_queryset()))
        return self.get_paginated_response([report_dict(s) for s in page])

    def retrieve(self, request, *args, **kwargs) -> Response:
        snapshot = self.get_object()
        full = ReportSnapshot.objects.get(pk=snapshot.pk)  # payload completo solo per il controllo d'integrita'
        snapshot.payload = full.payload
        return Response(report_dict(snapshot, detail=True))

    def _detail(self, pk: Any) -> dict[str, Any]:
        snapshot = self.get_queryset().get(pk=pk)
        snapshot.payload = ReportSnapshot.objects.get(pk=pk).payload
        return report_dict(snapshot, detail=True)

    # ── generazione ────────────────────────────────────────────────────────

    def create(self, request, *args, **kwargs) -> Response:
        """Crea lo snapshot, renderizza in modo sincrono e registra il PDF (o l'errore, conservando lo snapshot)."""
        body = ReportRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        query = parse_query(dashboard_params(request.data))  # stessa validazione del cruscotto
        as_of, start, preset = resolve_period(query)  # as_of non futuro (R1), preset, from
        if data["kind"] == "project":
            if "project_id" not in data:
                raise serializers.ValidationError({"project_id": ["Indica il progetto della scheda."]})
            project = Project.objects.filter(pk=data["project_id"]).first()
            if project is None:
                raise serializers.ValidationError({"project_id": ["Progetto inesistente."]})
            snapshot = report_domain.create_project_snapshot(project, as_of=as_of, date_from=start, user=request.user)
        else:
            snapshot = report_domain.create_portfolio_snapshot(
                as_of=as_of, date_from=start, preset=preset, filters=build_filters(query),
                include_project_appendix=data["include_project_appendix"], user=request.user,
            )  # fmt: skip
        report_domain.render_snapshot(snapshot, user=request.user)
        return Response(self._detail(snapshot.pk), status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="render")
    def render_again(self, request, pk=None) -> Response:
        """Nuovo `ReportFile` dallo snapshot ESISTENTE (mai ricalcolato); i PDF precedenti restano."""
        snapshot = ReportSnapshot.objects.get(pk=self.get_object().pk)
        report_domain.render_snapshot(snapshot, user=request.user)
        return Response(self._detail(snapshot.pk), status=status.HTTP_201_CREATED)

    # ── download ───────────────────────────────────────────────────────────

    @action(detail=True, methods=["get"], url_path="download")
    def download(self, request, pk=None) -> HttpResponse:
        """Consegna l'ultimo PDF READY (o `?file=<id>`) solo se esiste e coincide con l'hash registrato."""
        snapshot = self.get_object()
        files = list(snapshot.files.all())
        wanted = request.query_params.get("file")
        if wanted:
            target = next((f for f in files if str(f.pk) == wanted), None)
            if target is None:
                raise DomainError("File non trovato per questo report.", code="report-file-sconosciuto")
        else:
            target = next((f for f in files if f.status == ReportFile.Status.READY), None)
        if target is None or target.status != ReportFile.Status.READY:
            raise report_domain.ReportNotReady()
        try:
            data = report_domain.read_verified(target)
        except report_domain.ReportIntegrityError as exc:
            AdminAuditEvent.record(
                "report.integrity_failed", "ReportSnapshot", snapshot.pk, str(snapshot),
                {"report_file": str(target.pk), "code": exc.error_code, "phase": "download", "file_sha256": target.sha256},
                actor=request.user,
            )  # fmt: skip
            raise
        filename = download_filename(snapshot, getattr(snapshot, "frozen_project_name", None))
        AdminAuditEvent.record(
            "report.downloaded", "ReportSnapshot", snapshot.pk, str(snapshot),
            {
                "report_file": str(target.pk), "kind": snapshot.kind, "project": snapshot.project_code,
                "as_of": snapshot.as_of.isoformat(), "file_sha256": target.sha256, "bytes": target.bytes,
                "filename": filename, "at": dt.datetime.now(dt.UTC).isoformat(),
            },
            actor=request.user,
        )  # fmt: skip
        response = HttpResponse(data, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        response["Content-Length"] = str(len(data))
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response
