from django.contrib import admin

from .models import ChatSession, EncounterHistory


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ["id", "status", "connection_score", "unlock_level", "last_interaction_at", "expires_at"]
    list_filter = ["status", "unlock_level", "intent_match"]
    readonly_fields = [
        "proximity_minutes", "text_messages_count", "audio_messages_count", "connection_score",
        "unlock_level", "wipe_initiator", "wiped_at",
    ]


@admin.register(EncounterHistory)
class EncounterHistoryAdmin(admin.ModelAdmin):
    list_display = ["id", "matched_at", "unlock_level_reached", "visible_until", "is_visible"]
