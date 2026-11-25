"""API M2b: import Excel da interfaccia — anteprima, applicazione con hash di conferma, rollback (IL-008).

Flusso (Discovery §5.7): `preview` carica il file e simula l'import (nessuna scrittura), restituendo
report e anomalie più un **hash di conferma** (SHA-256 di file + data di riferimento + esito
della simulazione). `apply` rifà la simulazione e applica solo se l'hash coincide: se nel frattempo
il file o i dati sono cambiati l'anteprima non è più valida. `rollback` annulla l'ultimo batch.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path
from typing import Any

from django.conf import settings
from django.utils import timezone
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from core.exceptions import RuleViolation
from core.permissions import CanRunImports
from importers.controlli_apply import ImportFutureAsOf, rollback_batch, rollback_blockers, run_import
from imports.models import ImportBatch

ALLOWED_EXTENSIONS = tuple(settings.ALLOWED_UPLOAD_EXTENSIONS)


class ImportBatchSerializer(serializers.ModelSerializer):
    can_rollback = serializers.SerializerMethodField()
    rollback_blockers = serializers.SerializerMethodField()
    rolled_back_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ImportBatch
        fields = (
            "id", "source_filename", "content_hash", "status", "as_of", "applied_at", "report",
            "error", "created_at", "can_rollback", "rollback_blockers", "rolled_back_at",
            "rolled_back_by_name", "rolled_back_reason",
        )  # fmt: skip
        read_only_fields = fields

    def get_rollback_blockers(self, obj) -> list[str]:
        return rollback_blockers(obj) if obj.status == ImportBatch.Status.APPLIED else []

    def get_can_rollback(self, obj) -> bool:
        return obj.status == ImportBatch.Status.APPLIED and not rollback_blockers(obj)

    def get_rolled_back_by_name(self, obj) -> str | None:
        user = obj.rolled_back_by
        return (user.get_full_name() or user.username) if user else None


class UploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    as_of = serializers.DateField(required=False)


class ApplySerializer(serializers.Serializer):
    file_hash = serializers.RegexField(r"^[0-9a-f]{64}$")
    as_of = serializers.DateField(required=False)
    confirm_hash = serializers.RegexField(r"^[0-9a-f]{64}$")


class RollbackSerializer(serializers.Serializer):
    reason = serializers.CharField(allow_blank=True, required=False)


def _store_dir() -> Path:
    path = Path(settings.MEDIA_ROOT) / "imports"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _stored_file(file_hash: str) -> Path:
    return _store_dir() / f"{file_hash}.xlsx"


def _confirm_hash(file_hash: str, as_of: dt.date, report: dict[str, Any]) -> str:
    """Hash di conferma: file + data di riferimento + esito della simulazione."""
    outcome = json.dumps(
        {"sheets": report["sheets"], "counters": report["counters"]}, sort_keys=True, default=str
    )
    return hashlib.sha256(f"{file_hash}|{as_of.isoformat()}|{outcome}".encode()).hexdigest()


def _simulate(path: Path, as_of: dt.date, user: Any):
    try:
        return run_import(path, as_of=as_of, dry_run=True, user=user)
    except ImportFutureAsOf as exc:
        raise RuleViolation("R1", str(exc), field="as_of") from exc
    except Exception as exc:  # file non leggibile come Excel dei controlli
        raise RuleViolation("IMP", f"File non importabile: {exc}", field="file") from exc


def _summary(result, file_hash: str, as_of: dt.date) -> dict[str, Any]:
    report = result.report
    return {
        "file_hash": file_hash,
        "as_of": as_of,
        "confirm_hash": _confirm_hash(file_hash, as_of, report),
        "report": report,
        "anomalies": [
            {
                "rule": a.rule, "severity": a.severity, "sheet": a.sheet, "cell": a.cell,
                "message": a.message, "proposed_fix": a.proposed_fix,
            }
            for a in result.anomalies
        ],
    }  # fmt: skip


class ImportBatchViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [CanRunImports]
    queryset = ImportBatch.objects.select_related("rolled_back_by")
    serializer_class = ImportBatchSerializer

    @action(detail=False, methods=["post"], url_path="preview", parser_classes=[MultiPartParser, FormParser])
    def preview(self, request) -> Response:
        """Carica il file e simula l'import: nessuna scrittura sul DB."""
        payload = UploadSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        upload = payload.validated_data["file"]
        if not upload.name.lower().endswith(ALLOWED_EXTENSIONS):
            raise RuleViolation("IMP", "Sono ammessi solo file Excel (.xlsx).", field="file")
        if upload.size > settings.MAX_UPLOAD_BYTES:
            raise RuleViolation("IMP", "File troppo grande.", field="file")
        data = upload.read()
        file_hash = hashlib.sha256(data).hexdigest()
        path = _stored_file(file_hash)
        path.write_bytes(data)
        path.with_suffix(".json").write_text(json.dumps({"name": Path(upload.name).name}), encoding="utf-8")
        as_of = payload.validated_data.get("as_of") or timezone.localdate()
        result = _simulate(path, as_of, request.user)
        return Response(_summary(result, file_hash, as_of))

    @action(detail=False, methods=["post"], url_path="apply", parser_classes=[JSONParser])
    def apply(self, request) -> Response:
        """Applica l'import solo se l'hash di conferma corrisponde a una nuova simulazione."""
        payload = ApplySerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        data = payload.validated_data
        path = _stored_file(data["file_hash"])
        if not path.is_file():
            raise RuleViolation("IMP", "File non trovato: ripeti l'anteprima.", field="file_hash")
        as_of = data.get("as_of") or timezone.localdate()
        fresh = _simulate(path, as_of, request.user)
        if _confirm_hash(data["file_hash"], as_of, fresh.report) != data["confirm_hash"]:
            raise RuleViolation(
                "IMP", "L'anteprima non è più valida (file, data o dati cambiati): rigenerala.", field="confirm_hash"
            )
        sidecar = path.with_suffix(".json")
        name = json.loads(sidecar.read_text(encoding="utf-8")).get("name") if sidecar.is_file() else None
        result = run_import(path, as_of=as_of, dry_run=False, user=request.user, source_name=name)
        path.unlink(missing_ok=True)
        sidecar.unlink(missing_ok=True)
        return Response(ImportBatchSerializer(result.batch).data, status=201)

    @action(detail=True, methods=["post"], url_path="rollback", parser_classes=[JSONParser])
    def rollback(self, request, pk=None) -> Response:
        batch = self.get_object()
        payload = RollbackSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        batch = rollback_batch(batch, user=request.user, reason=payload.validated_data.get("reason", ""))
        return Response(ImportBatchSerializer(batch).data)
