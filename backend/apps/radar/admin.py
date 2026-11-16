from django.contrib import admin

from .models import RadarSession


@admin.register(RadarSession)
class RadarSessionAdmin(admin.ModelAdmin):
    list_display = ["id", "intent", "detection_mode", "affinity_score", "status", "created_at"]
    list_filter = ["status", "intent", "detection_mode"]
    readonly_fields = ["affinity_score", "shared_tag_ids", "tapped_by", "tapped_tag_id"]
