"""
AntiTinder — Chat App Models
Sessioni chat temporanee, sblocco progressivo foto, comando Cancella Tutto
"""

import uuid
from django.db import models
from django.conf import settings
from django.utils import timezone


class ChatSession(models.Model):
    """
    Sessione di chat temporanea tra due utenti dopo il match.
    I messaggi transitano via MQTT — nessun contenuto persistito su DB.
    Il DB tiene solo i metadati (contatori per unblur, stato sessione).
    """
    STATUS_CHOICES = [
        ("active",  "Attiva"),
        ("wiped",   "Cancellata (Wipe)"),
        ("expired", "Scaduta"),
        ("closed",  "Chiusa"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    radar_session = models.OneToOneField(
        "radar.RadarSession",
        on_delete=models.CASCADE,
        related_name="chat_session",
        null=True, blank=True,
    )
    user_a = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="chat_sessions_as_a"
    )
    user_b = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="chat_sessions_as_b"
    )

    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="active")

    # ── Contatori per Progressive Unblur ──────────────────────────────────
    # Ogni 500 caratteri e ogni 10 minuti di co-presenza BLE riducono il blur
    chars_sent_a = models.IntegerField(default=0)       # Caratteri inviati da A
    chars_sent_b = models.IntegerField(default=0)       # Caratteri inviati da B

    # Minuti di co-presenza nella stessa cella BLE
    ble_copresence_minutes_a = models.FloatField(default=0.0)
    ble_copresence_minutes_b = models.FloatField(default=0.0)

    # Livello di blur della foto (0=sbloccata, 100=max sfocatura)
    blur_level_a = models.IntegerField(default=100)     # blur foto di B per A
    blur_level_b = models.IntegerField(default=100)     # blur foto di A per B

    # Metadati
    wipe_initiator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="wipe_initiated"
    )
    wiped_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "chat_sessions"
        indexes = [
            models.Index(fields=["user_a", "status"]),
            models.Index(fields=["user_b", "status"]),
        ]

    def __str__(self):
        return f"Chat({self.user_a} <-> {self.user_b}, {self.status})"

    def get_other_user(self, user):
        return self.user_b if user == self.user_a else self.user_a

    def calculate_blur_reduction(self, user) -> int:
        """
        Calcola la riduzione del blur per un utente basandosi sui contatori.
        Ogni 500 caratteri = -5% blur
        Ogni 10 min BLE co-presenza = -10% blur
        """
        if user == self.user_a:
            chars = self.chars_sent_a
            ble_min = self.ble_copresence_minutes_a
        else:
            chars = self.chars_sent_b
            ble_min = self.ble_copresence_minutes_b

        char_steps = chars // settings.UNBLUR_CHARS_PER_STEP
        ble_steps = int(ble_min // settings.UNBLUR_TIME_STEP_MINUTES)

        reduction = (char_steps * 5) + (ble_steps * 10)
        return min(reduction, 100)

    def update_blur_levels(self):
        """Ricalcola e salva i livelli di blur per entrambi gli utenti."""
        self.blur_level_a = max(0, 100 - self.calculate_blur_reduction(self.user_a))
        self.blur_level_b = max(0, 100 - self.calculate_blur_reduction(self.user_b))
        self.save(update_fields=["blur_level_a", "blur_level_b"])
