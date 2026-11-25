"""API di dominio: anagrafiche, catalogo (sola lettura), import. Progetti e sessioni: `project_views`."""

from __future__ import annotations

from django.utils import timezone
from rest_framework import mixins, serializers, viewsets

from api.concurrency import OptimisticLockMixin
from catalog.models import CatalogVersion, ControlDefinition
from core import capabilities
from core.models import AdminAuditEvent
from core.permissions import CanRunImports, ReadOrHasCapability
from imports.models import ImportAnomaly, ImportBatch
from registry.models import ChangeOffice, Person, Supplier

# ── Anagrafiche ────────────────────────────────────────────────────────────


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = ("id", "name", "active", "version")
        read_only_fields = ("id", "version")


class ChangeOfficeSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source="supplier.name", read_only=True, default=None)

    class Meta:
        model = ChangeOffice
        fields = (
            "id", "name", "kind", "supplier", "supplier_name", "aliases", "active",
            "legacy_label", "version",
        )  # fmt: skip
        read_only_fields = ("id", "version", "legacy_label")


class PersonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Person
        fields = ("id", "full_name", "email", "user", "kind", "active", "version")
        read_only_fields = ("id", "version")


class RegistryViewSet(OptimisticLockMixin, viewsets.ModelViewSet):
    """Lettura con `portfolio.read`, scrittura con `registry.manage`."""

    permission_classes = [ReadOrHasCapability]
    write_capability = capabilities.MANAGE_REGISTRY
    search_fields = ("name",)

    def perform_destroy(self, instance) -> None:
        # Le anagrafiche si disattivano, non si eliminano: sono referenziate da progetti e sessioni.
        instance.active = False
        instance.save()

    def perform_create(self, serializer) -> None:
        instance = serializer.save()
        AdminAuditEvent.record("registry.created", type(instance).__name__, instance.pk, str(instance))


class SupplierViewSet(RegistryViewSet):
    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    filterset_fields = ("active",)
    pagination_class = None


class ChangeOfficeViewSet(RegistryViewSet):
    queryset = ChangeOffice.objects.select_related("supplier")
    serializer_class = ChangeOfficeSerializer
    filterset_fields = ("kind", "active", "supplier")
    pagination_class = None


class PersonViewSet(RegistryViewSet):
    queryset = Person.objects.all()
    serializer_class = PersonSerializer
    filterset_fields = ("kind", "active")
    search_fields = ("full_name",)
    pagination_class = None


# ── Catalogo (sola lettura in M1) ──────────────────────────────────────────


class ControlDefinitionSerializer(serializers.ModelSerializer):
    code = serializers.CharField(source="key.code")

    class Meta:
        model = ControlDefinition
        fields = (
            "id", "code", "title", "full_text", "scope", "priority", "procedure_ref",
            "evidence_required", "guidance", "sort_order",
        )  # fmt: skip


class CatalogVersionSerializer(serializers.ModelSerializer):
    definitions = ControlDefinitionSerializer(many=True, read_only=True)

    class Meta:
        model = CatalogVersion
        fields = ("id", "code", "status", "published_at", "changelog", "definitions")


class CatalogVersionViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [ReadOrHasCapability]
    queryset = CatalogVersion.objects.prefetch_related("definitions__key")
    serializer_class = CatalogVersionSerializer
    pagination_class = None
    filterset_fields = ("status",)


# ── Import ─────────────────────────────────────────────────────────────────


class ImportBatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImportBatch
        fields = (
            "id", "source_filename", "content_hash", "status", "as_of", "applied_at", "report",
            "error", "created_at",
        )  # fmt: skip


class ImportAnomalySerializer(serializers.ModelSerializer):
    class Meta:
        model = ImportAnomaly
        fields = (
            "id", "batch", "sheet", "cell", "rule", "severity", "message", "proposed_fix",
            "decision", "decision_note", "decided_at", "version",
        )  # fmt: skip
        read_only_fields = (
            "id", "batch", "sheet", "cell", "rule", "severity", "message", "proposed_fix",
            "decided_at", "version",
        )  # fmt: skip


class ImportBatchViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [CanRunImports]
    queryset = ImportBatch.objects.all()
    serializer_class = ImportBatchSerializer


class ImportAnomalyViewSet(
    OptimisticLockMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Elenco delle anomalie; l'unica scrittura consentita è la decisione (PATCH)."""

    permission_classes = [CanRunImports]
    queryset = ImportAnomaly.objects.all()
    serializer_class = ImportAnomalySerializer
    http_method_names = ["get", "patch", "head", "options"]
    filterset_fields = ("batch", "rule", "severity", "decision", "sheet")
    search_fields = ("message", "sheet")

    def perform_update(self, serializer) -> None:
        instance = serializer.save(decided_by=self.request.user, decided_at=timezone.now())
        AdminAuditEvent.record(
            "import.anomaly_decision",
            "ImportAnomaly",
            instance.pk,
            f"{instance.rule} {instance.sheet}",
            {"decision": instance.decision},
        )
