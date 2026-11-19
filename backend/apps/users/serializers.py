"""
wid — Users Serializers
"""
from django.conf import settings
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Profile, Report, SocialAccount, Tag, TagMacro, User
from .services import get_or_create_user, normalize_phone, social_login, verify_otp


class TagSerializer(serializers.ModelSerializer):
    macro = serializers.CharField(source="category.macro.slug", read_only=True)
    macro_name = serializers.CharField(source="category.macro.name", read_only=True)
    color_hex = serializers.CharField(source="category.macro.color_hex", read_only=True)
    category = serializers.CharField(source="category.slug", read_only=True)

    class Meta:
        model = Tag
        fields = ["id", "slug", "name", "emoji", "category", "macro", "macro_name", "color_hex"]


class TagMacroSerializer(serializers.ModelSerializer):
    class Meta:
        model = TagMacro
        fields = ["slug", "name", "color_hex", "icon_name"]


class ProfileSerializer(serializers.ModelSerializer):
    tags = TagSerializer(many=True, read_only=True)
    tag_ids = serializers.ListField(child=serializers.UUIDField(), write_only=True, required=False)
    age = serializers.ReadOnlyField()
    radar_active = serializers.ReadOnlyField()
    is_complete = serializers.ReadOnlyField()
    age_confirmed = serializers.BooleanField(write_only=True, required=False)
    dating_prefs_consent = serializers.BooleanField(write_only=True, required=False)
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = Profile
        fields = [
            "id", "nickname", "bio", "birth_date", "age", "age_confirmed",
            "photo_url", "tags", "tag_ids",
            "intent_mode", "radar_mode", "radar_active",
            "gender", "seeking", "dating_prefs_consent", "dating_prefs_consent_at",
            "reputation_score", "ban_status", "badge_founder", "is_complete",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "radar_mode", "dating_prefs_consent_at", "reputation_score",
            "ban_status", "badge_founder", "created_at", "updated_at",
        ]

    def get_photo_url(self, obj):
        """La propria foto è sempre visibile a sé stessi; agli altri decide il layer (chat)."""
        request = self.context.get("request")
        if obj.photo and request and request.user == obj.user:
            return request.build_absolute_uri(obj.photo.url)
        return None

    def validate_tag_ids(self, value):
        from apps.radar.models import MatchingConfig

        cfg = MatchingConfig.current()
        unique = list(dict.fromkeys(value))
        if not cfg.tags_min_per_user <= len(unique) <= cfg.tags_max_per_user:
            raise serializers.ValidationError(
                f"Seleziona da {cfg.tags_min_per_user} a {cfg.tags_max_per_user} tag."
            )
        if Tag.objects.filter(id__in=unique, is_active=True).count() != len(unique):
            raise serializers.ValidationError("Uno o più tag non sono validi.")
        return unique

    def validate(self, attrs):
        birth_date = attrs.get("birth_date", getattr(self.instance, "birth_date", None))
        if attrs.get("age_confirmed"):
            if not birth_date:
                raise serializers.ValidationError({"birth_date": "Data di nascita obbligatoria."})
            probe = Profile(birth_date=birth_date)
            if (probe.age or 0) < settings.MIN_AGE_YEARS:
                raise serializers.ValidationError({"birth_date": "wid è riservata ai maggiorenni."})
        return attrs

    def update(self, instance, validated_data):
        tag_ids = validated_data.pop("tag_ids", None)
        age_confirmed = validated_data.pop("age_confirmed", None)
        consent = validated_data.pop("dating_prefs_consent", None)

        if age_confirmed:
            instance.age_verified_at = timezone.now()
        if "birth_date" in validated_data and not age_confirmed:
            instance.age_verified_at = None  # data cambiata: serve nuova dichiarazione

        if consent is True:
            instance.dating_prefs_consent_at = timezone.now()
        elif consent is False:
            # Revoca consenso art. 9: cancellazione immediata dei dati collegati
            instance.dating_prefs_consent_at = None
            instance.gender = ""
            instance.seeking = ""
            validated_data.pop("gender", None)
            validated_data.pop("seeking", None)
        if instance.dating_prefs_consent_at is None and consent is not True:
            validated_data.pop("gender", None)
            validated_data.pop("seeking", None)

        instance = super().update(instance, validated_data)
        if tag_ids is not None:
            instance.tags.set(tag_ids)
        return instance


class UserSerializer(serializers.ModelSerializer):
    profile = ProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = ["id", "phone_number", "auth_provider", "is_merchant", "date_joined", "profile"]
        read_only_fields = fields


# ─────────────────────────────────────────────────────────────────────────────
# OTP
# ─────────────────────────────────────────────────────────────────────────────
class OTPRequestSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=20)

    def validate_phone_number(self, value):
        phone = normalize_phone(value)
        if len(phone.lstrip("+")) < 8:
            raise serializers.ValidationError("Numero non valido.")
        return phone


class OTPVerifySerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=20)
    otp_code = serializers.RegexField(r"^\d{6}$")

    def validate(self, data):
        phone = normalize_phone(data["phone_number"])
        if not verify_otp(phone, data["otp_code"]):
            raise serializers.ValidationError("Codice OTP non valido o scaduto.")
        user, created = get_or_create_user(phone)
        if not user.is_active:
            raise serializers.ValidationError("Account disattivato.")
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


class SocialLoginSerializer(serializers.Serializer):
    """POST /api/v1/users/auth/social/ — Google/Apple/Facebook (ADR-0011)."""

    provider = serializers.ChoiceField(choices=SocialAccount.PROVIDERS)
    token = serializers.CharField()

    def validate(self, data):
        try:
            user, created = social_login(data["provider"], data["token"])
        except ValueError as e:
            raise serializers.ValidationError(str(e)) from e
        if not user.is_active:
            raise serializers.ValidationError("Account disattivato.")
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


class ReportSerializer(serializers.Serializer):
    user_id = serializers.UUIDField()
    category = serializers.ChoiceField(choices=Report.CATEGORIES)
    context = serializers.ChoiceField(choices=Report.CONTEXTS)


class BlockSerializer(serializers.Serializer):
    user_id = serializers.UUIDField()
