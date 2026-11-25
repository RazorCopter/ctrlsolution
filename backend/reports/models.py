"""Snapshot immutabili dei report e artefatti PDF (M4).

`ReportSnapshot` congela tutto ciò che serve a (ri)generare un report: payload JSON già pronto per il
rendering, filtri, parametri KPI, versioni del catalogo e dello schema. È **immutabile** a tre livelli:

1. applicativo — `save()` su una riga esistente, `delete()` e `QuerySet.update/delete/bulk_update` sollevano
   `ImmutableRecordError`;
2. database — trigger PostgreSQL `BEFORE UPDATE OR DELETE` (migrazione `0002`), che blocca anche l'SQL grezzo;
3. integrità — `payload_sha256` (SHA-256 del JSON canonico, `reports.canonical`) verificabile in ogni momento.

`ReportFile` è un artefatto PDF: una volta scritto (READY o FAILED) non si modifica né si sovrascrive; un nuovo
rendering crea una nuova riga. Non ci sono FK verso gli utenti: nome e id dell'autore sono copiati, così la
cancellazione di un utente non muta mai righe immutabili.
"""

from __future__ import annotations

import uuid
from typing import Any

from django.db import models

from projects.models import Project
from reports.canonical import payload_sha256


class ImmutableRecordError(RuntimeError):
    """Tentativo di modificare o cancellare un record immutabile."""


class ImmutableQuerySet(models.QuerySet):
    def update(self, **kwargs: Any) -> int:
        raise ImmutableRecordError("Record immutabili: update non consentito.")

    def bulk_update(self, objs: Any, fields: Any, batch_size: int | None = None) -> int:
        raise ImmutableRecordError("Record immutabili: bulk_update non consentito.")

    def delete(self) -> tuple[int, dict[str, int]]:
        raise ImmutableRecordError("Record immutabili: delete non consentito.")


class ImmutableModel(models.Model):
    """Base append-only: si può solo inserire."""

    objects = ImmutableQuerySet.as_manager()

    class Meta:
        abstract = True

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise ImmutableRecordError(f"{type(self).__name__} è immutabile: modifica non consentita.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise ImmutableRecordError(f"{type(self).__name__} è immutabile: cancellazione non consentita.")


class ReportSnapshot(ImmutableModel):
    class Kind(models.TextChoices):
        PORTFOLIO = "PORTFOLIO", "Portafoglio"
        PROJECT = "PROJECT", "Scheda progetto"

    id = models.UUIDField(primary_key=True, editable=False, default=uuid.uuid4)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    project = models.ForeignKey(
        Project, null=True, blank=True, on_delete=models.PROTECT, related_name="report_snapshots"
    )
    project_code = models.CharField(max_length=20, blank=True)
    as_of = models.DateField()
    date_from = models.DateField()
    filters = models.JSONField(default=dict, blank=True, help_text="Filtri e parametri applicati (blocco `applied`).")
    options = models.JSONField(default=dict, blank=True, help_text="Opzioni di generazione, es. include_project_appendix.")
    generated_at = models.DateTimeField(db_index=True)
    generated_by_user_id = models.PositiveIntegerField(null=True, blank=True)
    generated_by_username = models.CharField(max_length=150, blank=True)
    generated_by_name = models.CharField(max_length=200, blank=True)
    schema_version = models.CharField(max_length=10)
    generator_version = models.CharField(max_length=40)
    catalog_versions = models.JSONField(default=list, blank=True)
    kpi_params = models.JSONField(default=dict, blank=True)
    payload = models.JSONField()
    payload_sha256 = models.CharField(max_length=64)

    class Meta:
        ordering = ("-generated_at", "-id")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(kind="PORTFOLIO", project__isnull=True)
                | models.Q(kind="PROJECT", project__isnull=False),
                name="reports_snapshot_project_matches_kind",
            ),
            models.CheckConstraint(
                condition=models.Q(payload_sha256__regex=r"^[0-9a-f]{64}$"), name="reports_snapshot_sha256_format"
            ),
        ]
        indexes = [models.Index(fields=["kind", "-generated_at"], name="reports_snap_kind_gen_idx")]

    def __str__(self) -> str:
        label = self.project_code or "portafoglio"
        return f"Report {label} al {self.as_of} ({str(self.id)[:8]})"

    def save(self, *args: Any, **kwargs: Any) -> None:
        if self._state.adding and self.computed_sha256() != self.payload_sha256:
            raise ImmutableRecordError("payload_sha256 non coincide con il payload: snapshot rifiutato.")
        super().save(*args, **kwargs)

    def computed_sha256(self) -> str:
        """SHA-256 ricalcolato dal payload letto dal database."""
        return payload_sha256(self.payload)

    def is_intact(self) -> bool:
        return self.computed_sha256() == self.payload_sha256


class ReportFile(ImmutableModel):
    class Status(models.TextChoices):
        READY = "READY", "Pronto"
        FAILED = "FAILED", "Errore"

    id = models.UUIDField(primary_key=True, editable=False, default=uuid.uuid4)
    snapshot = models.ForeignKey(ReportSnapshot, on_delete=models.PROTECT, related_name="files")
    status = models.CharField(max_length=6, choices=Status.choices)
    file = models.FileField(upload_to="reports/%Y/%m/", blank=True)
    sha256 = models.CharField(max_length=64, blank=True)
    bytes = models.PositiveBigIntegerField(null=True, blank=True)
    pages = models.PositiveIntegerField(null=True, blank=True)
    renderer = models.CharField(max_length=40, blank=True)
    renderer_version = models.CharField(max_length=40, blank=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    created_by_username = models.CharField(max_length=150, blank=True)

    class Meta:
        ordering = ("-created_at", "-id")
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(status="READY") | (~models.Q(file="") & ~models.Q(sha256="")),
                name="reports_file_ready_has_artifact",
            ),
            models.CheckConstraint(
                condition=~models.Q(status="FAILED") | ~models.Q(error=""), name="reports_file_failed_has_error"
            ),
        ]

    def __str__(self) -> str:
        return f"PDF {self.status} di {self.snapshot_id}"
