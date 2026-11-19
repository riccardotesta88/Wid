from django.contrib import admin
from .models_and_views import DeviceToken, TelegramLink


@admin.register(DeviceToken)
class DeviceTokenAdmin(admin.ModelAdmin):
    list_display = ["user", "platform", "is_active", "updated_at"]
    list_filter = ["platform", "is_active"]


@admin.register(TelegramLink)
class TelegramLinkAdmin(admin.ModelAdmin):
    list_display = ["masked_phone", "linked_at"]
    readonly_fields = ["phone_number", "chat_id", "linked_at"]

    def masked_phone(self, obj):
        return f"***{obj.phone_number[-3:]}"
