"""
AntiTinder — Users App Models
Utente custom, Profilo, Tag di interesse
Privacy-first: nessuna foto esposta, sblocco progressivo
"""

import uuid
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.utils import timezone


class UserManager(BaseUserManager):
    def create_user(self, phone_number, password=None, **extra_fields):
        if not phone_number:
            raise ValueError("Il numero di telefono è obbligatorio")
        user = self.model(phone_number=phone_number, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone_number, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(phone_number, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """
    Utente principale — identificato da numero di telefono (OTP).
    Nessuna email obbligatoria per massimizzare la privacy.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone_number = models.CharField(max_length=20, unique=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_merchant = models.BooleanField(default=False)  # Flag per merchant account
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()
    USERNAME_FIELD = "phone_number"
    REQUIRED_FIELDS = []

    class Meta:
        db_table = "users"
        verbose_name = "Utente"
        verbose_name_plural = "Utenti"

    def __str__(self):
        return str(self.phone_number)


class Tag(models.Model):
    """
    Tag di interesse — nucleo del sistema di affinità.
    Categorizzati per macro-area (Sport, Musica, Food, ecc.)
    """
    CATEGORY_CHOICES = [
        ("sport", "Sport & Outdoor"),
        ("music", "Musica & Concerti"),
        ("food", "Food & Drink"),
        ("art", "Arte & Cultura"),
        ("tech", "Tecnologia"),
        ("travel", "Viaggi"),
        ("cinema", "Cinema & Serie"),
        ("social", "Socialità"),
        ("other", "Altro"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=50, unique=True)          # es. "Musica_Live"
    display_name = models.CharField(max_length=100)              # es. "#Musica Live"
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    emoji = models.CharField(max_length=10, blank=True)          # es. "🎸"
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tags"
        ordering = ["category", "name"]

    def __str__(self):
        return f"#{self.name}"


class Profile(models.Model):
    """
    Profilo utente — informazioni visibili progressivamente.
    La foto rimane sfocata finché non si accumula sufficiente interazione reale.
    """
    GENDER_CHOICES = [
        ("M", "Uomo"),
        ("F", "Donna"),
        ("NB", "Non Binario"),
        ("NS", "Preferisco non dirlo"),
    ]

    SEEKING_CHOICES = [
        ("M", "Uomini"),
        ("F", "Donne"),
        ("A", "Tutti"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")

    # Dati di base (visibili solo dopo sblocco)
    display_name = models.CharField(max_length=50)
    bio = models.TextField(max_length=300, blank=True)
    birth_date = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=2, choices=GENDER_CHOICES, blank=True)
    seeking = models.CharField(max_length=1, choices=SEEKING_CHOICES, default="A")

    # Foto profilo — cifrata e mai esposta direttamente
    photo = models.ImageField(upload_to="profiles/", null=True, blank=True)
    photo_blur_level = models.IntegerField(default=100)   # 0-100, 100 = completamente sfocata

    # Tag interessi (molti-a-molti)
    tags = models.ManyToManyField(Tag, blank=True, related_name="profiles")

    # Impostazioni radar
    radar_active = models.BooleanField(default=False)
    radar_range_meters = models.IntegerField(default=30)          # 10-50 metri

    # UUID rotante attuale (aggiornato ogni 15 min da Celery)
    current_rotating_uuid = models.CharField(max_length=36, blank=True)
    uuid_expires_at = models.DateTimeField(null=True, blank=True)

    # Privacy
    is_visible = models.BooleanField(default=True)        # Visibile su radar
    wipe_count = models.IntegerField(default=0)           # Numero di wipe eseguiti

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "profiles"

    def __str__(self):
        return f"Profile({self.display_name})"

    @property
    def age(self):
        if self.birth_date:
            today = timezone.now().date()
            return (today - self.birth_date).days // 365
        return None

    def get_tag_vector(self) -> list:
        """Restituisce il vettore di tag per il calcolo dell'affinità."""
        return list(self.tags.values_list("id", flat=True))


class OTPVerification(models.Model):
    """
    Verifica OTP via SMS per l'autenticazione senza password.
    I codici scadono in 5 minuti.
    """
    phone_number = models.CharField(max_length=20)
    otp_code = models.CharField(max_length=6)
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "otp_verifications"
        indexes = [
            models.Index(fields=["phone_number", "is_used"]),
        ]

    def is_valid(self) -> bool:
        return not self.is_used and timezone.now() < self.expires_at
