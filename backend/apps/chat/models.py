"""
wid — Chat App Models

ChatSession (T2 "connections"): metadati della connessione dopo il match.
I contenuti dei messaggi NON sono mai salvati sul server (transito MQTT).
EncounterHistory (T17): storico incontri, creato quando entrambi hanno scritto.
"""
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from .scoring import blur_sigma, connection_score, unlock_layer


class ChatSession(models.Model):
    STATUS_CHOICES = [
        ("active", "Attiva"),
        ("archived", "Archiviata (7 gg, solo sui device)"),
        ("closed", "Chiusa"),
        ("wiped", "Wipe totale"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    radar_session = models.OneToOneField(
        "radar.RadarSession", on_delete=models.SET_NULL, related_name="chat_session", null=True, blank=True
    )
    user_a = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_sessions_as_a")
    user_b = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_sessions_as_b")
    intent_match = models.CharField(max_length=12, blank=True)
    detection_mode = models.CharField(max_length=8, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="active")

    # ── Score di connessione (condiviso) ──────────────────────────────────
    proximity_minutes = models.FloatField(default=0.0)
    text_messages_count = models.PositiveIntegerField(default=0)    # solo messaggi validi (≥10 car)
    audio_messages_count = models.PositiveIntegerField(default=0)   # solo audio validi (≥3 s)
    connection_score = models.FloatField(default=0.0)
    unlock_level = models.PositiveSmallIntegerField(default=1)      # 1–4

    # Chi ha scritto almeno un messaggio (per storico e card offerta post-match)
    a_has_written = models.BooleanField(default=False)
    b_has_written = models.BooleanField(default=False)

    # Layer 4: consenso esplicito bidirezionale entro 24h
    layer4_consent_a_at = models.DateTimeField(null=True, blank=True)
    layer4_consent_b_at = models.DateTimeField(null=True, blank=True)

    # ── Tempi ─────────────────────────────────────────────────────────────
    session_started_at = models.DateTimeField(auto_now_add=True)
    last_interaction_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()                 # rolling: ultimo evento + 24h
    reopen_window_until = models.DateTimeField(null=True, blank=True)  # +48h
    archive_expires_at = models.DateTimeField(null=True, blank=True)   # +7 gg

    wipe_initiator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    wiped_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "connections"
        indexes = [
            models.Index(fields=["user_a", "status"]),
            models.Index(fields=["user_b", "status"]),
            models.Index(fields=["status", "expires_at"]),
        ]

    def __str__(self):
        return f"ChatSession({self.id}, {self.status})"

    # ── Helper ────────────────────────────────────────────────────────────
    def involves(self, user) -> bool:
        return user.pk in (self.user_a_id, self.user_b_id)

    def is_a(self, user) -> bool:
        return user.pk == self.user_a_id

    def other(self, user):
        return self.user_b if self.is_a(user) else self.user_a

    @property
    def both_have_written(self) -> bool:
        return self.a_has_written and self.b_has_written

    @property
    def mutual_layer4_consent(self) -> bool:
        if not (self.layer4_consent_a_at and self.layer4_consent_b_at):
            return False
        window = timedelta(hours=settings.LAYER4_CONSENT_WINDOW_HOURS)
        return abs(self.layer4_consent_a_at - self.layer4_consent_b_at) <= window

    @property
    def blur_sigma(self) -> float:
        return 0.0 if self.unlock_level == 4 else blur_sigma(self.connection_score)

    def touch(self) -> None:
        """Ogni evento (messaggio, audio, ping BLE) estende la sessione di 24h."""
        now = timezone.now()
        self.last_interaction_at = now
        self.expires_at = now + timedelta(hours=settings.SESSION_ROLLING_TIMEOUT_HOURS)

    def recompute(self) -> None:
        from apps.radar.models import MatchingConfig

        cfg = MatchingConfig.current()
        self.connection_score = connection_score(
            self.proximity_minutes, self.text_messages_count, self.audio_messages_count,
            weights=(cfg.score_weight_ble_minute, cfg.score_weight_text, cfg.score_weight_audio),
        )
        self.unlock_level = unlock_layer(self.connection_score, self.mutual_layer4_consent, thresholds=cfg.layer_thresholds())


class EncounterHistory(models.Model):
    """Storico incontri (T17): una riga per utente. Nessun pulsante 'ricontatta'."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="encounters")
    connection = models.ForeignKey(ChatSession, on_delete=models.SET_NULL, null=True, related_name="encounters")
    other_user_nickname = models.CharField(max_length=30)   # snapshot al momento del match
    matched_at = models.DateTimeField()
    location_area = models.CharField(max_length=120, blank=True)  # quartiere (Nominatim, M07)
    shared_tag_ids = models.JSONField(default=list)
    unlock_level_reached = models.PositiveSmallIntegerField(default=1)
    has_post_match_coupon = models.BooleanField(default=False)
    visible_until = models.DateTimeField(null=True, blank=True)  # chiusura + 90 gg
    is_visible = models.BooleanField(default=True)

    class Meta:
        db_table = "encounter_history"
        ordering = ["-matched_at"]
        constraints = [models.UniqueConstraint(fields=["user", "connection"], name="unique_encounter_per_user")]
