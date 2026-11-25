"""API M2b: editor del catalogo in bozza e pubblicazione delle versioni (Discovery R6, §5.5-F).

Il catalogo pubblicato è immutabile (R6, imposto anche dal modello): si modifica solo una
*bozza*, creata clonando una versione esistente, e la si pubblica come nuova versione. I
progetti restano sulla versione con cui sono nati.
"""

from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Count, F
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from catalog.models import CatalogVersion, ControlDefinition, ControlKey
from core import capabilities
from core.exceptions import RuleViolation
from core.models import AdminAuditEvent
from core.permissions import ReadOrHasCapability

DIFF_FIELDS = ("title", "full_text", "scope", "priority", "procedure_ref", "evidence_required", "guidance")


class DefinitionSerializer(serializers.ModelSerializer):
    code = serializers.CharField(source="key.code", read_only=True)

    class Meta:
        model = ControlDefinition
        fields = (
            "id", "code", "title", "full_text", "scope", "priority", "procedure_ref",
            "evidence_required", "guidance", "sort_order", "version",
        )  # fmt: skip
        read_only_fields = fields


class VersionSerializer(serializers.ModelSerializer):
    definitions = DefinitionSerializer(many=True, read_only=True)
    projects_count = serializers.IntegerField(read_only=True, default=0)
    published_by_name = serializers.SerializerMethodField()

    class Meta:
        model = CatalogVersion
        fields = (
            "id", "code", "status", "published_at", "published_by_name", "changelog", "projects_count",
            "definitions", "version",
        )  # fmt: skip
        read_only_fields = fields

    def get_published_by_name(self, obj) -> str | None:
        user = obj.published_by
        return (user.get_full_name() or user.username) if user else None


class VersionCreateSerializer(serializers.Serializer):
    code = serializers.RegexField(r"^\d{4}\.\d{1,2}$", help_text="AAAA.N, es. 2026.2")
    changelog = serializers.CharField(allow_blank=True, required=False)
    from_version = serializers.PrimaryKeyRelatedField(
        queryset=CatalogVersion.objects.all(), required=False, help_text="Versione da clonare."
    )


class VersionUpdateSerializer(serializers.Serializer):
    changelog = serializers.CharField(allow_blank=True)


class DefinitionWriteSerializer(serializers.Serializer):
    code = serializers.RegexField(r"^[A-Z]{2,4}-\d{2}$", required=False)
    title = serializers.CharField(max_length=200, required=False)
    full_text = serializers.CharField(required=False)
    scope = serializers.ChoiceField(choices=ControlDefinition.Scope.choices, required=False)
    priority = serializers.ChoiceField(choices=ControlDefinition.Priority.choices, required=False)
    procedure_ref = serializers.CharField(max_length=40, allow_blank=True, required=False)
    evidence_required = serializers.BooleanField(required=False)
    guidance = serializers.CharField(allow_blank=True, required=False)
    sort_order = serializers.IntegerField(min_value=0, max_value=999, required=False)
    catalog_version = serializers.PrimaryKeyRelatedField(queryset=CatalogVersion.objects.all(), required=False)


def r6(exc: DjangoValidationError) -> RuleViolation:
    return RuleViolation("R6", "; ".join(exc.messages))


def require_draft(version: CatalogVersion) -> None:
    if version.status != CatalogVersion.Status.DRAFT:
        raise RuleViolation(
            "R6",
            "Il catalogo pubblicato è immutabile: crea una nuova versione in bozza (R6).",
        )


def diff_versions(new: CatalogVersion, old: CatalogVersion | None) -> dict[str, Any]:
    """Differenze per codice di controllo (`ControlKey`) tra due versioni."""
    mine = {d.key.code: d for d in new.definitions.select_related("key")}
    theirs = {d.key.code: d for d in old.definitions.select_related("key")} if old else {}
    added = sorted(set(mine) - set(theirs))
    removed = sorted(set(theirs) - set(mine))
    changed = []
    for code in sorted(set(mine) & set(theirs)):
        fields = [f for f in DIFF_FIELDS if getattr(mine[code], f) != getattr(theirs[code], f)]
        if fields:
            changed.append(
                {
                    "code": code,
                    "fields": fields,
                    "before": {f: getattr(theirs[code], f) for f in fields},
                    "after": {f: getattr(mine[code], f) for f in fields},
                }
            )
    return {
        "against": old.code if old else None,
        "added": [{"code": c, "title": mine[c].title} for c in added],
        "removed": [{"code": c, "title": theirs[c].title} for c in removed],
        "changed": changed,
        "total": len(added) + len(removed) + len(changed),
    }


def previous_published(version: CatalogVersion) -> CatalogVersion | None:
    base = CatalogVersion.objects.exclude(pk=version.pk).exclude(status=CatalogVersion.Status.DRAFT)
    return base.order_by(F("published_at").desc(nulls_last=True), "-code").first()


class CatalogVersionViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Lettura con `portfolio.read`; bozze, pubblicazione e ritiro con `catalog.manage`."""

    permission_classes = [ReadOrHasCapability]
    write_capability = capabilities.MANAGE_CATALOG
    serializer_class = VersionSerializer
    pagination_class = None
    filterset_fields = ("status",)

    def get_queryset(self):
        return (
            CatalogVersion.objects.annotate(projects_count=Count("projects", distinct=True))
            .select_related("published_by")
            .prefetch_related("definitions__key")
            .order_by(F("published_at").desc(nulls_first=True), "-code")
        )

    def create(self, request, *args, **kwargs) -> Response:
        payload = VersionCreateSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        data = payload.validated_data
        if CatalogVersion.objects.filter(code=data["code"]).exists():
            raise RuleViolation("R6", f"La versione {data['code']} esiste già.", field="code")
        if CatalogVersion.objects.filter(status=CatalogVersion.Status.DRAFT).exists():
            raise RuleViolation("R6", "Esiste già una bozza: pubblicala o eliminala prima di aprirne un'altra.")
        base = data.get("from_version") or CatalogVersion.objects.filter(
            status=CatalogVersion.Status.PUBLISHED
        ).order_by(F("published_at").desc(nulls_last=True), "-code").first()
        with transaction.atomic():
            draft = CatalogVersion.objects.create(code=data["code"], changelog=data.get("changelog", ""))
            if base is not None:
                for d in base.definitions.select_related("key"):
                    ControlDefinition.objects.create(
                        catalog_version=draft, key=d.key, title=d.title, full_text=d.full_text,
                        scope=d.scope, priority=d.priority, procedure_ref=d.procedure_ref,
                        evidence_required=d.evidence_required, guidance=d.guidance, sort_order=d.sort_order,
                    )  # fmt: skip
            AdminAuditEvent.record(
                "catalog.draft_created", "CatalogVersion", draft.pk, draft.code,
                {"from": base.code if base else None},
            )  # fmt: skip
        return Response(VersionSerializer(self.get_queryset().get(pk=draft.pk)).data, status=201)

    def partial_update_changelog(self, request, version: CatalogVersion) -> Response:
        payload = VersionUpdateSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        require_draft(version)
        version.changelog = payload.validated_data["changelog"]
        version.save()
        return Response(VersionSerializer(self.get_queryset().get(pk=version.pk)).data)

    @action(detail=True, methods=["patch"], url_path="changelog")
    def changelog(self, request, pk=None) -> Response:
        return self.partial_update_changelog(request, self.get_object())

    def destroy(self, request, *args, **kwargs) -> Response:
        version = self.get_object()
        require_draft(version)
        with transaction.atomic():
            version.definitions.all().delete()
            code = version.code
            version.delete()
            AdminAuditEvent.record("catalog.draft_deleted", "CatalogVersion", "", code)
        return Response(status=204)

    @action(detail=True, methods=["get"], url_path="diff")
    def diff(self, request, pk=None) -> Response:
        version = self.get_object()
        against = request.query_params.get("against")
        old = CatalogVersion.objects.filter(pk=against).first() if against else previous_published(version)
        return Response(diff_versions(version, old))

    @action(detail=True, methods=["post"], url_path="publish")
    def publish(self, request, pk=None) -> Response:
        version = self.get_object()
        require_draft(version)
        changelog = str(request.data.get("changelog", version.changelog) if isinstance(request.data, dict) else version.changelog).strip()
        if not changelog:
            raise RuleViolation("R6", "Descrivi cosa cambia in questa versione (changelog).", field="changelog")
        old = previous_published(version)
        diff = diff_versions(version, old)
        if old is not None and diff["total"] == 0:
            raise RuleViolation("R6", f"La bozza è identica alla versione {old.code}: niente da pubblicare.")
        incomplete = [d.key.code for d in version.definitions.select_related("key") if not (d.title.strip() and d.full_text.strip())]
        if incomplete:
            raise RuleViolation("R6", f"Controlli incompleti: {', '.join(incomplete)}.")
        version.changelog = changelog
        version.save()
        try:
            version.publish(request.user)
        except DjangoValidationError as exc:
            raise r6(exc) from exc
        AdminAuditEvent.record(
            "catalog.published", "CatalogVersion", version.pk, version.code,
            {"changelog": changelog, "added": len(diff["added"]), "removed": len(diff["removed"]), "changed": len(diff["changed"])},
        )  # fmt: skip
        return Response(VersionSerializer(self.get_queryset().get(pk=version.pk)).data)

    @action(detail=True, methods=["post"], url_path="retire")
    def retire(self, request, pk=None) -> Response:
        version = self.get_object()
        if version.status != CatalogVersion.Status.PUBLISHED:
            raise RuleViolation("R6", "Si ritira solo una versione pubblicata.")
        if not CatalogVersion.objects.filter(status=CatalogVersion.Status.PUBLISHED).exclude(pk=version.pk).exists():
            raise RuleViolation("R6", "Non si può ritirare l'unica versione pubblicata.")
        # il ritiro cambia solo lo stato (i progetti esistenti non sono toccati): niente da `save` su definizioni
        CatalogVersion.objects.filter(pk=version.pk).update(status=CatalogVersion.Status.RETIRED)
        AdminAuditEvent.record("catalog.retired", "CatalogVersion", version.pk, version.code)
        return Response(VersionSerializer(self.get_queryset().get(pk=version.pk)).data)


class CatalogDefinitionViewSet(
    mixins.CreateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Controlli di una bozza: aggiunta, modifica, rimozione. Su una versione pubblicata: R6."""

    permission_classes = [ReadOrHasCapability]
    write_capability = capabilities.MANAGE_CATALOG
    queryset = ControlDefinition.objects.select_related("key", "catalog_version")
    serializer_class = DefinitionSerializer

    def _apply(self, definition: ControlDefinition, data: dict[str, Any]) -> None:
        for name in (*DIFF_FIELDS, "sort_order"):
            if name in data:
                setattr(definition, name, data[name])
        try:
            definition.save()
        except DjangoValidationError as exc:
            raise r6(exc) from exc

    def create(self, request, *args, **kwargs) -> Response:
        payload = DefinitionWriteSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        data = payload.validated_data
        missing = [f for f in ("catalog_version", "code", "title", "full_text", "scope", "priority") if f not in data]
        if missing:
            raise RuleViolation("R6", f"Campi obbligatori mancanti: {', '.join(missing)}.")
        version = data["catalog_version"]
        require_draft(version)
        key, _ = ControlKey.objects.get_or_create(code=data["code"])
        if version.definitions.filter(key=key).exists():
            raise RuleViolation("R6", f"Il controllo {data['code']} esiste già in {version.code}.", field="code")
        last = version.definitions.order_by("-sort_order").values_list("sort_order", flat=True).first() or 0
        definition = ControlDefinition(catalog_version=version, key=key, sort_order=data.get("sort_order", last + 1))
        self._apply(definition, data)
        AdminAuditEvent.record("catalog.definition_added", "ControlDefinition", definition.pk, f"{version.code} {key.code}")
        return Response(DefinitionSerializer(definition).data, status=201)

    def partial_update(self, request, *args, **kwargs) -> Response:
        definition = self.get_object()
        require_draft(definition.catalog_version)
        payload = DefinitionWriteSerializer(data=request.data, partial=True)
        payload.is_valid(raise_exception=True)
        data = {k: v for k, v in payload.validated_data.items() if k not in ("code", "catalog_version")}
        self._apply(definition, data)
        AdminAuditEvent.record(
            "catalog.definition_changed", "ControlDefinition", definition.pk,
            f"{definition.catalog_version.code} {definition.key.code}", {"fields": sorted(data)},
        )  # fmt: skip
        return Response(DefinitionSerializer(definition).data)

    def destroy(self, request, *args, **kwargs) -> Response:
        definition = self.get_object()
        require_draft(definition.catalog_version)
        label = f"{definition.catalog_version.code} {definition.key.code}"
        try:
            definition.delete()
        except DjangoValidationError as exc:
            raise r6(exc) from exc
        AdminAuditEvent.record("catalog.definition_removed", "ControlDefinition", "", label)
        return Response(status=204)
