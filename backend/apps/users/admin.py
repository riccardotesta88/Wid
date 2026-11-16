from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, Profile, Tag, OTPVerification


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ["phone_number", "is_merchant", "is_active", "date_joined"]
    list_filter = ["is_merchant", "is_active", "is_staff"]
    search_fields = ["phone_number"]
    ordering = ["-date_joined"]
    fieldsets = (
        (None, {"fields": ("phone_number", "password")}),
        ("Permessi", {"fields": ("is_active", "is_staff", "is_superuser", "is_merchant")}),
        ("Date", {"fields": ("date_joined", "last_login")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",),
                "fields": ("phone_number", "password1", "password2")}),
    )


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "display_name", "radar_active", "photo_blur_level", "wipe_count"]
    list_filter = ["radar_active", "gender"]
    search_fields = ["display_name", "user__phone_number"]
    filter_horizontal = ["tags"]
    readonly_fields = ["current_rotating_uuid", "uuid_expires_at", "wipe_count"]


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ["name", "display_name", "category", "emoji", "is_active"]
    list_filter = ["category", "is_active"]
    search_fields = ["name", "display_name"]


@admin.register(OTPVerification)
class OTPAdmin(admin.ModelAdmin):
    list_display = ["phone_number", "is_used", "created_at", "expires_at"]
    list_filter = ["is_used"]
    readonly_fields = ["otp_code", "created_at"]
