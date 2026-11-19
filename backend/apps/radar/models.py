"""
wid — Radar App Models

RadarSession: rilevamento tra due utenti compatibili (stesso intento, Jaccard ≥ 60%,
nessun blocco). Gli UUID rotanti NON sono più su PostgreSQL: vedi apps.radar.registry.
"""
import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone


class RadarSession(models.Model):
    STATUS_CHOICES = [
        ("shown", "Tag mostrati"),        # bolle visibili a entrambi
        ("tapped", "Tap effettuato"),     # uno dei due ha toccato un tag
        ("matched", "Match"),             # anche l'altro ha toccato → chat
        ("expired", "Scaduta"),           # timeout 60 s, nessun feedback di rifiuto
    ]
    DETECTION_MODES = [("active", "Attiva"), ("passive", "Passiva")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_a = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="radar_sessions_as_a")
    user_b = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="radar_sessions_as_b")

    intent = models.CharField(max_length=12)
    detection_mode = models.CharField(max_length=8, choices=DETECTION_MODES, default="active")
    affinity_score = models.FloatField(default=0.0)       # Jaccard puro
    shared_tag_ids = models.JSONField(default=list)

    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="shown")
    tapped_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    tapped_tag_id = models.UUIDField(null=True, blank=True)
    tapped_at = models.DateTimeField(null=True, blank=True)
    estimated_distance_meters = models.FloatField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "radar_sessions"
        indexes = [
            models.Index(fields=["user_a", "status"]),
            models.Index(fields=["user_b", "status"]),
            models.Index(fields=["expires_at"]),
        ]

    def __str__(self):
        return f"RadarSession({self.id}, {self.status})"

    def is_expired(self) -> bool:
        return timezone.now() > self.expires_at

    def other(self, user):
        return self.user_b if user.pk == self.user_a_id else self.user_a

    def involves(self, user) -> bool:
        return user.pk in (self.user_a_id, self.user_b_id)


class MatchingConfig(models.Model):
    """
    Parametri configurabili dell'algoritmo di matching e sblocco (ADR-0010).
    Riga singola (pk=1): i default coincidono con le costanti V16 in settings.py.
    Ogni modifica passa dal back-office (superadmin) ed è tracciata in AdminAuditLog.
    """

    affinity_threshold = models.DecimalField(max_digits=3, decimal_places=2, default=Decimal("0.60"))
    tags_min_per_user = models.PositiveSmallIntegerField(default=3)
    tags_max_per_user = models.PositiveSmallIntegerField(default=8)
    score_weight_ble_minute = models.PositiveSmallIntegerField(default=1)
    score_weight_text = models.PositiveSmallIntegerField(default=2)
    score_weight_audio = models.PositiveSmallIntegerField(default=3)
    layer1_threshold = models.PositiveSmallIntegerField(default=0)
    layer2_threshold = models.PositiveSmallIntegerField(default=20)
    layer3_threshold = models.PositiveSmallIntegerField(default=60)
    layer4_threshold = models.PositiveSmallIntegerField(default=60)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        db_table = "matching_config"

    CACHE_KEY = "matching_config:current"

    @classmethod
    def current(cls) -> "MatchingConfig":
        from django.core.cache import cache

        obj = cache.get(cls.CACHE_KEY)
        if obj is None:
            obj, _ = cls.objects.get_or_create(pk=1)
            cache.set(cls.CACHE_KEY, obj, 300)
        return obj

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        from django.core.cache import cache

        cache.set(self.CACHE_KEY, self, 300)

    def layer_thresholds(self) -> dict:
        return {1: self.layer1_threshold, 2: self.layer2_threshold, 3: self.layer3_threshold, 4: self.layer4_threshold}
