from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Block, OTPVerification, Profile, Report, ReputationEvent, Tag, TagCategory, TagMacro, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ["id", "auth_provider", "is_merchant", "is_active", "date_joined"]
    list_filter = ["is_merchant", "is_active", "is_staff", "auth_provider"]
    search_fields = ["phone_number"]
    ordering = ["-date_joined"]
    fieldsets = (
        (None, {"fields": ("phone_number", "password", "auth_provider")}),
        ("Permessi", {"fields": ("is_active", "is_staff", "is_superuser", "is_merchant")}),
        ("Date", {"fields": ("date_joined", "last_login")}),
    )
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("phone_number", "password1", "password2")}),)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    # gender/seeking esclusi dalle liste: dati particolari (art. 9 GDPR)
    list_display = ["nickname", "intent_mode", "radar_mode", "reputation_score", "ban_status", "badge_founder"]
    list_filter = ["intent_mode", "radar_mode", "ban_status", "badge_founder"]
    search_fields = ["nickname"]
    filter_horizontal = ["tags"]
    readonly_fields = ["wipe_count", "age_verified_at", "dating_prefs_consent_at", "reputation_score"]
    exclude = ["gender", "seeking"]


@admin.register(TagMacro)
class TagMacroAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "color_hex", "ui_weight", "sort_order"]


@admin.register(TagCategory)
class TagCategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "macro", "slug"]
    list_filter = ["macro"]


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "category", "city_specific", "is_active"]
    list_filter = ["category__macro", "is_active"]
    search_fields = ["name", "slug"]


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ["id", "category", "context", "status", "created_at"]
    list_filter = ["status", "category", "context"]


@admin.register(ReputationEvent)
class ReputationEventAdmin(admin.ModelAdmin):
    list_display = ["user", "event_type", "delta", "new_score", "created_at"]
    list_filter = ["event_type"]


admin.site.register(Block)


@admin.register(OTPVerification)
class OTPAdmin(admin.ModelAdmin):
    list_display = ["id", "is_used", "attempts", "created_at", "expires_at"]
    list_filter = ["is_used"]
    exclude = ["code_hash", "phone_number"]
