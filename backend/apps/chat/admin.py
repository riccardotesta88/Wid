from django.contrib import admin
from .models import ChatSession


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ["user_a", "user_b", "status", "blur_level_a", "blur_level_b", "created_at"]
    list_filter = ["status"]
    readonly_fields = ["chars_sent_a", "chars_sent_b",
                       "ble_copresence_minutes_a", "ble_copresence_minutes_b",
                       "wipe_initiator", "wiped_at"]
