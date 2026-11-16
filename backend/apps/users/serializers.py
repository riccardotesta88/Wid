"""
AntiTinder — Users Serializers
"""

import random
import string
from datetime import timedelta
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken
from .models import User, Profile, Tag, OTPVerification


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ["id", "name", "display_name", "category", "emoji"]


class ProfileSerializer(serializers.ModelSerializer):
    tags = TagSerializer(many=True, read_only=True)
    tag_ids = serializers.ListField(
        child=serializers.UUIDField(), write_only=True, required=False
    )
    age = serializers.ReadOnlyField()
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = Profile
        fields = [
            "id", "display_name", "bio", "birth_date", "gender", "seeking",
            "photo_url", "photo_blur_level", "tags", "tag_ids",
            "radar_active", "radar_range_meters", "is_visible",
            "created_at", "updated_at", "age",
        ]
        read_only_fields = ["id", "photo_blur_level", "created_at", "updated_at"]

    def get_photo_url(self, obj):
        """Restituisce URL foto solo se blur < 100 (qualche sblocco avvenuto)."""
        if obj.photo and obj.photo_blur_level < 100:
            request = self.context.get("request")
            if request:
                return request.build_absolute_uri(obj.photo.url)
        return None

    def update(self, instance, validated_data):
        tag_ids = validated_data.pop("tag_ids", None)
        instance = super().update(instance, validated_data)
        if tag_ids is not None:
            instance.tags.set(tag_ids)
        return instance


class UserSerializer(serializers.ModelSerializer):
    profile = ProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = ["id", "phone_number", "is_merchant", "date_joined", "profile"]
        read_only_fields = ["id", "date_joined"]


# ─────────────────────────────────────────────────────────────────────────────
# AUTENTICAZIONE OTP
# ─────────────────────────────────────────────────────────────────────────────

class OTPRequestSerializer(serializers.Serializer):
    """Step 1: richiedi OTP via SMS."""
    phone_number = serializers.CharField(max_length=20)

    def validate_phone_number(self, value):
        # Normalizzazione base (rimuove spazi)
        return value.replace(" ", "").strip()

    def create_otp(self) -> str:
        phone = self.validated_data["phone_number"]
        code = "".join(random.choices(string.digits, k=6))
        expires_at = timezone.now() + timedelta(minutes=5)

        OTPVerification.objects.create(
            phone_number=phone,
            otp_code=code,
            expires_at=expires_at,
        )
        return code


class OTPVerifySerializer(serializers.Serializer):
    """Step 2: verifica OTP e restituisce JWT tokens."""
    phone_number = serializers.CharField(max_length=20)
    otp_code = serializers.CharField(max_length=6)

    def validate(self, data):
        phone = data["phone_number"].replace(" ", "").strip()
        code = data["otp_code"]

        otp = OTPVerification.objects.filter(
            phone_number=phone,
            otp_code=code,
            is_used=False,
        ).order_by("-created_at").first()

        if not otp or not otp.is_valid():
            raise serializers.ValidationError("Codice OTP non valido o scaduto.")

        otp.is_used = True
        otp.save()

        # Crea o recupera l'utente
        user, created = User.objects.get_or_create(phone_number=phone)
        if created:
            # Crea profilo vuoto
            Profile.objects.create(user=user, display_name=f"User_{str(user.id)[:8]}")

        data["user"] = user
        data["is_new_user"] = created
        return data

    def get_tokens(self) -> dict:
        user = self.validated_data["user"]
        refresh = RefreshToken.for_user(user)
        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "is_new_user": self.validated_data["is_new_user"],
        }
