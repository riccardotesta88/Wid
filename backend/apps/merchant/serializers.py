"""
AntiTinder — Merchant Serializers
"""

from rest_framework import serializers
from .models import MerchantProfile, Coupon, FlashOffer
from apps.users.serializers import TagSerializer


class MerchantProfileSerializer(serializers.ModelSerializer):
    tags = TagSerializer(many=True, read_only=True)
    latitude = serializers.SerializerMethodField()
    longitude = serializers.SerializerMethodField()

    class Meta:
        model = MerchantProfile
        fields = [
            "id", "business_name", "category", "description",
            "address", "phone", "latitude", "longitude",
            "geofence_radius_meters", "is_visible_on_radar",
            "tags", "created_at",
        ]
        read_only_fields = ["id", "is_visible_on_radar", "created_at"]

    def get_latitude(self, obj):
        return obj.location.y if obj.location else None

    def get_longitude(self, obj):
        return obj.location.x if obj.location else None


class CouponSerializer(serializers.ModelSerializer):
    qr_code_base64 = serializers.SerializerMethodField()
    merchant_name = serializers.SerializerMethodField()

    class Meta:
        model = Coupon
        fields = [
            "id", "discount_percentage", "discount_description",
            "status", "expires_at", "qr_code_base64", "merchant_name",
        ]
        read_only_fields = fields

    def get_qr_code_base64(self, obj):
        return obj.generate_qr_base64() if obj.status == "active" else None

    def get_merchant_name(self, obj):
        return obj.merchant.business_name


class FlashOfferSerializer(serializers.ModelSerializer):
    merchant_name = serializers.SerializerMethodField()
    is_available = serializers.SerializerMethodField()

    class Meta:
        model = FlashOffer
        fields = [
            "id", "title", "description", "discount_percentage",
            "max_redemptions", "current_redemptions",
            "is_active", "is_available",
            "merchant_name", "started_at", "expires_at",
        ]
        read_only_fields = fields

    def get_merchant_name(self, obj):
        return obj.merchant.business_name

    def get_is_available(self, obj):
        return obj.is_available()


class FlashOfferCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(max_length=500, required=False, default="")
    discount_percentage = serializers.IntegerField(min_value=1, max_value=70)
    duration_minutes = serializers.IntegerField(min_value=15, max_value=120)
    max_redemptions = serializers.IntegerField(min_value=1, max_value=200, default=20)


class CouponValidateSerializer(serializers.Serializer):
    coupon_id = serializers.UUIDField()
    receipt_value = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0.01)


class CouponGenerateSerializer(serializers.Serializer):
    merchant_id = serializers.UUIDField()
    offer_id = serializers.UUIDField(required=False, allow_null=True)
