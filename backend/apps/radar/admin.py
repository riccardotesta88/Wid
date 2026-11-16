from django.contrib import admin
from .models import RadarSession, RotatingUUID


@admin.register(RadarSession)
class RadarSessionAdmin(admin.ModelAdmin):
    list_display = ["user_a", "user_b", "affinity_score", "status", "created_at"]
    list_filter = ["status"]
    readonly_fields = ["uuid_a", "uuid_b", "affinity_score", "shared_tag_ids"]
    search_fields = ["user_a__phone_number", "user_b__phone_number"]


@admin.register(RotatingUUID)
class RotatingUUIDAdmin(admin.ModelAdmin):
    list_display = ["user", "rotating_uuid", "is_active", "expires_at"]
    list_filter = ["is_active"]
    readonly_fields = ["rotating_uuid"]
