from django.contrib import admin

from .models import MerchantStaff


@admin.register(MerchantStaff)
class MerchantStaffAdmin(admin.ModelAdmin):
    list_display = ["merchant", "role", "created_at"]
    list_filter = ["role"]
