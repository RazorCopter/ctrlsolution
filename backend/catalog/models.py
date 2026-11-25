"""Catalogo controlli versionato (Discovery §5.3, regola R6)."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from simple_history.models import HistoricalRecords

from core.models import TrackedModel


class CatalogVersion(TrackedModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Bozza"
        PUBLISHED = "PUBLISHED", "Pubblicata"
        RETIRED = "RETIRED", "Ritirata"

    code = models.CharField(max_length=20, unique=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    changelog = models.TextField(blank=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ("-code",)

    def __str__(self) -> str:
        return f"Catalogo {self.code} ({self.status})"

    @property
    def is_published(self) -> bool:
        return self.status == self.Status.PUBLISHED

    def publish(self, user: Any | None = None) -> None:
        if self.status != self.Status.DRAFT:
            raise ValidationError("Solo una bozza può essere pubblicata.")
        if not self.definitions.exists():
            raise ValidationError("Il catalogo non contiene controlli.")
        self.status = self.Status.PUBLISHED
        self.published_at = timezone.now()
        self.published_by = user if user is not None and getattr(user, "pk", None) else None
        self.save()


class ControlKey(TrackedModel):
    """Identità stabile di un controllo tra le versioni del catalogo (es. `AA-01`)."""

    code = models.CharField(max_length=10, unique=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ("code",)

    def __str__(self) -> str:
        return self.code


class ControlDefinition(TrackedModel):
    """Definizione di un controllo in una versione di catalogo.

    Immutabile una volta che la versione non è più in bozza (R6): le modifiche creano una
    nuova versione. Il campo `version` di TrackedModel resta il contatore di locking
    ottimistico; il legame con il catalogo è `catalog_version`.
    """

    class Scope(models.TextChoices):
        ADERENZA = "ADERENZA", "Aderenza architetturale"
        DOCUMENTALE = "DOCUMENTALE", "Documentale"
        PRESIDIO = "PRESIDIO", "Presidio"
        RESILIENZA = "RESILIENZA", "Resilienza"

    class Priority(models.TextChoices):
        BLOCCANTE = "BLOCCANTE", "Bloccante"
        NON_BLOCCANTE = "NON_BLOCCANTE", "Non bloccante"

    catalog_version = models.ForeignKey(
        CatalogVersion, on_delete=models.PROTECT, related_name="definitions"
    )
    key = models.ForeignKey(ControlKey, on_delete=models.PROTECT, related_name="definitions")
    title = models.CharField(max_length=200)
    full_text = models.TextField()
    scope = models.CharField(max_length=12, choices=Scope.choices)
    priority = models.CharField(max_length=14, choices=Priority.choices)
    procedure_ref = models.CharField(max_length=40, blank=True)
    evidence_required = models.BooleanField(default=False)
    guidance = models.TextField(blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    history = HistoricalRecords()

    class Meta:
        ordering = ("catalog_version__code", "sort_order", "key__code")
        constraints = [
            models.UniqueConstraint(
                fields=("catalog_version", "key"), name="catalog_unique_key_per_version"
            )
        ]

    def __str__(self) -> str:
        return f"{self.key.code} · {self.title}"

    def _ensure_mutable(self) -> None:
        status = (
            CatalogVersion.objects.filter(pk=self.catalog_version_id)
            .values_list("status", flat=True)
            .first()
        )
        if status is not None and status != CatalogVersion.Status.DRAFT:
            raise ValidationError(
                "Il catalogo pubblicato è immutabile: crea una nuova versione (regola R6)."
            )

    def save(self, *args: Any, **kwargs: Any) -> None:
        self._ensure_mutable()
        if not self._state.adding:
            previous = (
                ControlDefinition.objects.filter(pk=self.pk)
                .values_list("catalog_version_id", flat=True)
                .first()
            )
            if previous is not None and previous != self.catalog_version_id:
                raise ValidationError("Una definizione non può cambiare versione di catalogo.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        self._ensure_mutable()
        return super().delete(*args, **kwargs)
