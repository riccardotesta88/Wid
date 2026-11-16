"""
AntiTinder — Radar App Models
Sessioni BLE, calcolo affinità, UUID rotativi, handshake
"""

import uuid
from django.db import models
from django.conf import settings
from django.utils import timezone


class RadarSession(models.Model):
    """
    Sessione di rilevamento radar tra due utenti.
    Creata quando l'affinità supera la soglia del 60%.
    """
    STATUS_CHOICES = [
        ("detected",   "Rilevati"),         # Fase 1: handshake silenzioso
        ("shown",      "Tag mostrati"),      # Fase 2: nuvola tag visibile
        ("tapped",     "Tap effettuato"),    # Fase 3: utente A ha tappato
        ("matched",    "Match avvenuto"),    # Fase 3: utente B ha risposto
        ("expired",    "Scaduta"),           # Timeout superato
        ("rejected",   "Rifiutata"),         # Nessuna risposta al tap
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_a = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="radar_sessions_as_a"
    )
    user_b = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="radar_sessions_as_b"
    )

    # UUID rotativi scambiati al momento dell'handshake
    uuid_a = models.CharField(max_length=36)
    uuid_b = models.CharField(max_length=36)

    # Affinità calcolata (0.0 - 1.0)
    affinity_score = models.FloatField(default=0.0)

    # Tag condivisi al momento del rilevamento
    shared_tag_ids = models.JSONField(default=list)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="detected")

    # Tag su cui è stato effettuato il tap
    tapped_tag_id = models.UUIDField(null=True, blank=True)
    tapped_at = models.DateTimeField(null=True, blank=True)

    # Distanza approssimativa (in metri, stimata da RSSI)
    estimated_distance_meters = models.FloatField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField()  # Timeout handshake

    class Meta:
        db_table = "radar_sessions"
        indexes = [
            models.Index(fields=["user_a", "status"]),
            models.Index(fields=["user_b", "status"]),
            models.Index(fields=["expires_at"]),
        ]

    def __str__(self):
        return f"RadarSession({self.user_a} <-> {self.user_b}, {self.status})"

    def is_expired(self) -> bool:
        return timezone.now() > self.expires_at

    @property
    def shared_tags_count(self) -> int:
        return len(self.shared_tag_ids)


class RotatingUUID(models.Model):
    """
    UUID rotante per ogni utente — rigenerato ogni 15 minuti.
    Previene attacchi di tracking passivo.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="rotating_uuids"
    )
    rotating_uuid = models.UUIDField(default=uuid.uuid4, unique=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "rotating_uuids"
        indexes = [
            models.Index(fields=["rotating_uuid", "is_active"]),
            models.Index(fields=["user", "is_active"]),
        ]

    def __str__(self):
        return f"UUID({self.user} → {self.rotating_uuid}, active={self.is_active})"
