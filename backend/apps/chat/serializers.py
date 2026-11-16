"""
AntiTinder — Chat Serializers
"""

from rest_framework import serializers
from .models import ChatSession


class ChatSessionSummarySerializer(serializers.ModelSerializer):
    """Lista sessioni attive — dati minimi, blur-aware."""
    blur_level = serializers.SerializerMethodField()
    other_display_name = serializers.SerializerMethodField()

    class Meta:
        model = ChatSession
        fields = ["id", "status", "blur_level", "other_display_name", "created_at"]

    def get_blur_level(self, obj):
        user = self.context["request"].user
        return obj.blur_level_a if user == obj.user_a else obj.blur_level_b

    def get_other_display_name(self, obj):
        user = self.context["request"].user
        blur = obj.blur_level_a if user == obj.user_a else obj.blur_level_b
        other = obj.user_b if user == obj.user_a else obj.user_a
        return other.profile.display_name if blur < 50 else "???"


class ChatSessionDetailSerializer(serializers.ModelSerializer):
    """Dettaglio sessione — info other_user progressiva in base al blur."""
    blur_level = serializers.SerializerMethodField()
    other_user = serializers.SerializerMethodField()
    chars_sent = serializers.SerializerMethodField()
    ble_copresence_minutes = serializers.SerializerMethodField()

    class Meta:
        model = ChatSession
        fields = [
            "id", "status", "blur_level",
            "other_user", "chars_sent", "ble_copresence_minutes",
            "created_at",
        ]

    def get_blur_level(self, obj):
        user = self.context["request"].user
        return obj.blur_level_a if user == obj.user_a else obj.blur_level_b

    def get_chars_sent(self, obj):
        user = self.context["request"].user
        return obj.chars_sent_a if user == obj.user_a else obj.chars_sent_b

    def get_ble_copresence_minutes(self, obj):
        user = self.context["request"].user
        return obj.ble_copresence_minutes_a if user == obj.user_a else obj.ble_copresence_minutes_b

    def get_other_user(self, obj):
        user = self.context["request"].user
        blur = obj.blur_level_a if user == obj.user_a else obj.blur_level_b
        other = obj.user_b if user == obj.user_a else obj.user_a
        profile = other.profile
        return {
            "display_name": profile.display_name if blur < 50 else "???",
            "age": profile.age if blur < 50 else None,
            "bio": profile.bio if blur == 0 else None,
            "photo_available": blur < 100,
        }


class SendMessageSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=1000, allow_blank=False)


class BLECopresenceSerializer(serializers.Serializer):
    minutes = serializers.FloatField(min_value=0.1, max_value=60.0)
