"""Progetti sotto controllo (Discovery §5.3)."""

from __future__ import annotations

from django.conf import settings
from django.db import models
from simple_history.models import HistoricalRecords

from catalog.models import CatalogVersion, ControlDefinition
from core.models import TrackedModel
from registry.models import ChangeOffice, Person, Supplier


class Project(TrackedModel):
    class Type(models.TextChoices):
        BUSINESS = "BUSINESS", "Business"
        ITXIT = "ITxIT", "IT x IT"

    class Status(models.TextChoices):
        BOZZA = "BOZZA", "Bozza"
        ATTIVO = "ATTIVO", "Attivo"
        SOSPESO = "SOSPESO", "Sospeso"
        IN_CHIUSURA = "IN_CHIUSURA", "In chiusura"
        CHIUSO = "CHIUSO", "Chiuso"

    code = models.CharField(max_length=20, unique=True, help_text="SOL-AAAA-NNN (Q5)")
    demand_id = models.CharField("ID demand", max_length=60, blank=True)
    name = models.CharField(max_length=250)
    description = models.TextField(blank=True)
    change_office = models.ForeignKey(
        ChangeOffice, null=True, blank=True, on_delete=models.PROTECT, related_name="projects"
    )
    pm = models.ForeignKey(
        Person, null=True, blank=True, on_delete=models.PROTECT, related_name="projects_as_pm"
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="owned_projects",
    )
    co_architects = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="co_architect_projects"
    )
    suppliers = models.ManyToManyField(Supplier, blank=True, related_name="projects")
    type = models.CharField(max_length=10, choices=Type.choices, blank=True)
    start_date = models.DateField(null=True, blank=True)
    golive_planned_date = models.DateField(null=True, blank=True)
    end_planned_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.BOZZA)
    catalog_version = models.ForeignKey(
        CatalogVersion, on_delete=models.PROTECT, related_name="projects"
    )
    legacy_sheet_name = models.CharField(max_length=80, blank=True, db_index=True)
    legacy_content_hash = models.CharField(
        max_length=64, blank=True, help_text="SHA-256 del contenuto dello sheet (idempotenza import)."
    )
    managed_in_app = models.BooleanField(
        default=False,
        help_text=(
            "IL-012: l'Excel è solo bootstrap. Dal primo salvataggio da interfaccia il progetto è "
            "gestito in app e il re-import non lo aggiorna più."
        ),
    )
    # M5 B2.2: archiviazione reversibile, riservata all'Admin applicativo (domain/project_admin.py).
    # Un progetto archiviato esce dalle viste operative e dai KPI correnti, ma i PDF già emessi
    # (ReportSnapshot) restano immutabili e intatti. Nessuna FK verso l'utente (coerente con
    # ReportSnapshot/AdminAuditEvent): si copia nome/username al momento dell'azione.
    archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    archived_reason = models.TextField(blank=True)
    archived_by_username = models.CharField(max_length=150, blank=True)
    archived_by_name = models.CharField(max_length=200, blank=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ("code",)
        constraints = [
            models.UniqueConstraint(
                fields=("legacy_sheet_name",),
                condition=~models.Q(legacy_sheet_name=""),
                name="projects_unique_legacy_sheet",
            )
        ]

    def __str__(self) -> str:
        return f"{self.code} {self.name}"


class ProjectLink(TrackedModel):
    class Kind(models.TextChoices):
        RFC = "RFC", "RFC"
        REPO = "REPO", "Repository"
        SHAREPOINT = "SHAREPOINT", "SharePoint"
        ALTRO = "ALTRO", "Altro"

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="links")
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.ALTRO)
    label = models.CharField(max_length=200)
    url = models.URLField(max_length=500)
    history = HistoricalRecords()


class ProjectControl(TrackedModel):
    """Applicabilità di un controllo al progetto (da censimento)."""

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="controls")
    definition = models.ForeignKey(
        ControlDefinition, on_delete=models.PROTECT, related_name="project_controls"
    )
    applicable = models.BooleanField(default=True)
    na_reason = models.TextField(blank=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ("project", "definition__sort_order")
        constraints = [
            models.UniqueConstraint(
                fields=("project", "definition"), name="projects_unique_control_per_project"
            ),
            models.CheckConstraint(
                condition=models.Q(applicable=True) | ~models.Q(na_reason=""),
                name="projects_na_requires_reason",  # R7
            ),
        ]

    def __str__(self) -> str:
        return f"{self.project.code} · {self.definition.key.code}"
