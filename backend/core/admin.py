from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from core.models import AdminAuditEvent, KpiSettings, RoleCapabilityOverride


@admin.register(KpiSettings)
class KpiSettingsAdmin(SimpleHistoryAdmin):
    list_display = ("__str__", "weight_blocking", "weight_non_blocking", "readiness_days", "coverage_days")

    def has_add_permission(self, request) -> bool:
        return not KpiSettings.objects.exists()

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


@admin.register(AdminAuditEvent)
class AdminAuditEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor_username", "action", "target_type", "target_label")
    list_filter = ("action", "target_type")
    readonly_fields = [f.name for f in AdminAuditEvent._meta.fields]

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


admin.site.register(RoleCapabilityOverride)
