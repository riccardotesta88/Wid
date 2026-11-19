"""
wid — Back-office (ops.wid.app): staff interno, audit e richieste GDPR.

Ogni azione di moderazione/amministrazione passa da AdminAuditLog (obbligatorio,
motivazione sempre richiesta). Telefono sempre mascherato, genere/"cerco" mai
visibili, KPI solo aggregati: vedi apps.backoffice.services.
"""
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class StaffProfile(models.Model):
    """Account di staff interno (2FA TOTP obbligatoria per l'accesso al back-office)."""

    ROLE_CHOICES = [
        ("superadmin", "Superadmin"),
        ("moderator", "Moderatore"),
        ("account_manager", "Account manager"),
        ("administration", "Amministrazione"),
        ("gdpr_support", "Supporto GDPR"),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="staff_profile")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    totp_secret = models.CharField(max_length=32, blank=True)
    totp_confirmed_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "backoffice_staff_profiles"

    def __str__(self):
        return f"{self.get_role_display()} ({str(self.user_id)[:8]})"

    @property
    def totp_enabled(self) -> bool:
        return bool(self.totp_secret and self.totp_confirmed_at)


class AdminAuditLog(models.Model):
    """Traccia immutabile di ogni azione di back-office (DSA / accountability GDPR)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="admin_actions")
    action = models.CharField(max_length=60)
    target_type = models.CharField(max_length=40, blank=True)
    target_id = models.CharField(max_length=60, blank=True)
    reason = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "admin_audit_log"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["action", "created_at"]),
            models.Index(fields=["target_type", "target_id"]),
        ]

    def __str__(self):
        return f"{self.action} · {self.target_type}:{str(self.target_id)[:8]}"


def _default_gdpr_due():
    return timezone.now() + timedelta(days=30)


class GdprRequest(models.Model):
    """Richiesta art. 15/17 GDPR con scadenza a 30 giorni (evasione manuale dal back-office)."""

    TYPE_CHOICES = [("access", "Accesso ai dati"), ("erasure", "Cancellazione account")]
    STATUS_CHOICES = [
        ("pending", "In attesa"),
        ("in_progress", "In lavorazione"),
        ("done", "Evasa"),
        ("rejected", "Rifiutata"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # SET_NULL (non CASCADE): evadere una cancellazione (art. 17) elimina lo User,
    # ma la richiesta GDPR resta come prova di evasione entro i 30 giorni.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="gdpr_requests"
    )
    request_type = models.CharField(max_length=10, choices=TYPE_CHOICES, default="erasure")
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="pending")
    requested_at = models.DateTimeField(auto_now_add=True)
    due_at = models.DateTimeField(default=_default_gdpr_due)
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="gdpr_handled"
    )
    handled_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        db_table = "gdpr_requests"
        ordering = ["due_at"]

    def __str__(self):
        return f"GDPR {self.get_request_type_display()} ({self.status})"

    @property
    def is_overdue(self) -> bool:
        return self.status in ("pending", "in_progress") and timezone.now() > self.due_at
