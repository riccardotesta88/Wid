from django.contrib import admin

from .models import AdminAuditLog, GdprRequest, StaffProfile


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "role", "is_active", "totp_confirmed_at"]
    list_filter = ["role", "is_active"]


@admin.register(AdminAuditLog)
class AdminAuditLogAdmin(admin.ModelAdmin):
    list_display = ["action", "target_type", "target_id", "actor", "created_at"]
    list_filter = ["action", "target_type"]
    readonly_fields = [f.name for f in AdminAuditLog._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(GdprRequest)
class GdprRequestAdmin(admin.ModelAdmin):
    list_display = ["user", "request_type", "status", "due_at", "handled_by"]
    list_filter = ["request_type", "status"]
