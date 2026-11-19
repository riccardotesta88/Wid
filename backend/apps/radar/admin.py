from django.contrib import admin

from .models import MatchingConfig, RadarSession


@admin.register(RadarSession)
class RadarSessionAdmin(admin.ModelAdmin):
    list_display = ["id", "intent", "detection_mode", "affinity_score", "status", "created_at"]
    list_filter = ["status", "intent", "detection_mode"]
    readonly_fields = ["affinity_score", "shared_tag_ids", "tapped_by", "tapped_tag_id"]


@admin.register(MatchingConfig)
class MatchingConfigAdmin(admin.ModelAdmin):
    """Gestione primaria dal back-office (apps.backoffice); qui sola visibilità superuser."""
    list_display = ["affinity_threshold", "tags_min_per_user", "tags_max_per_user", "updated_at", "updated_by"]
    readonly_fields = ["updated_at"]

    def has_add_permission(self, request):
        return not MatchingConfig.objects.exists()
