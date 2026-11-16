"""
AntiTinder — Radar Serializers
"""

from rest_framework import serializers
from .models import RadarSession, RotatingUUID
from apps.users.serializers import TagSerializer


class RotatingUUIDSerializer(serializers.ModelSerializer):
    class Meta:
        model = RotatingUUID
        fields = ["rotating_uuid", "is_active", "expires_at"]
        read_only_fields = ["rotating_uuid", "is_active", "expires_at"]


class RadarSessionSerializer(serializers.ModelSerializer):
    shared_tags = serializers.SerializerMethodField()
    affinity_percent = serializers.SerializerMethodField()

    class Meta:
        model = RadarSession
        fields = [
            "id", "affinity_score", "affinity_percent",
            "shared_tags", "status", "estimated_distance_meters",
            "tapped_tag_id", "created_at", "expires_at",
        ]
        read_only_fields = fields

    def get_shared_tags(self, obj):
        from .affinity import get_top_shared_tags
        return get_top_shared_tags(obj.shared_tag_ids)

    def get_affinity_percent(self, obj):
        return f"{obj.affinity_score * 100:.0f}%"


class HandshakeRequestSerializer(serializers.Serializer):
    my_uuid = serializers.CharField(max_length=36)
    detected_uuids = serializers.ListField(
        child=serializers.CharField(max_length=36),
        allow_empty=False,
    )
    rssi_map = serializers.DictField(
        child=serializers.IntegerField(min_value=-120, max_value=0),
        required=False,
        default=dict,
    )


class TagTapSerializer(serializers.Serializer):
    tag_id = serializers.UUIDField()
