"""
wid — Users App Models (allineati al Piano V16)

- User: identità via OTP telefono (Apple/Google in M05).
- Albero tag a 3 livelli: TagMacro > TagCategory > Tag.
- Profile: nickname, intento, modalità radar, reputazione, preferenze dating opzionali.
- Block / Report / ReputationEvent: sistema "Minority Report".

Dati GPS e UUID rotanti NON sono qui: vivono solo su Redis (apps.radar.registry).
"""
import uuid
from datetime import date

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    def create_user(self, phone_number=None, password=None, **extra_fields):
        if not phone_number and extra_fields.get("auth_provider", "phone") == "phone":
            raise ValueError("Il numero di telefono è obbligatorio")
        user = self.model(phone_number=phone_number, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()  # utenti app: solo OTP, nessuna password
        user.save(using=self._db)
        return user

    def create_superuser(self, phone_number, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(phone_number, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """Utente identificato da numero di telefono (OTP). Nessuna email obbligatoria."""

    AUTH_PROVIDERS = [
        ("phone", "Telefono + OTP"), ("apple", "Apple"), ("google", "Google"), ("facebook", "Facebook"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # TODO(M04): cifratura a riposo del numero (campo cifrato + hash per lookup)
    # Opzionale (ADR-0011): un account creato via social login non ha un numero.
    phone_number = models.CharField(max_length=20, unique=True, null=True, blank=True)
    auth_provider = models.CharField(max_length=10, choices=AUTH_PROVIDERS, default="phone")
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_merchant = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "phone_number"
    REQUIRED_FIELDS = []

    class Meta:
        db_table = "users"
        verbose_name = "Utente"
        verbose_name_plural = "Utenti"

    def __str__(self):
        return f"User({str(self.id)[:8]})"  # mai il numero nei log/admin list


class SocialAccount(models.Model):
    """Collega un account Google/Apple/Facebook a uno User wid (ADR-0011)."""

    PROVIDERS = [("google", "Google"), ("apple", "Apple"), ("facebook", "Facebook")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="social_accounts")
    provider = models.CharField(max_length=10, choices=PROVIDERS)
    provider_uid = models.CharField(max_length=255)
    email = models.EmailField(blank=True)  # solo per identificare l'account, mai esposta
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "social_accounts"
        unique_together = [("provider", "provider_uid")]
        verbose_name = "Account social"
        verbose_name_plural = "Account social"

    def __str__(self):
        return f"{self.provider}:{str(self.user_id)[:8]}"


# ─────────────────────────────────────────────────────────────────────────────
# TAG — albero a 3 livelli (T11)
# ─────────────────────────────────────────────────────────────────────────────
class TagMacro(models.Model):
    """Macro-categoria (8 al lancio). Colore = colore bolla radar."""

    id = models.SmallAutoField(primary_key=True)
    slug = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=60)
    color_hex = models.CharField(max_length=7)
    icon_name = models.CharField(max_length=40, blank=True)
    # Peso usato SOLO per ordinare i tag condivisi nella UI (V16 ibrido)
    ui_weight = models.DecimalField(max_digits=3, decimal_places=2, default=1)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "tag_macros"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class TagCategory(models.Model):
    id = models.SmallAutoField(primary_key=True)
    macro = models.ForeignKey(TagMacro, on_delete=models.PROTECT, related_name="categories")
    slug = models.SlugField(max_length=60, unique=True)
    name = models.CharField(max_length=80)

    class Meta:
        db_table = "tag_categories"
        ordering = ["macro__sort_order", "name"]
        verbose_name_plural = "Tag categories"

    def __str__(self):
        return f"{self.macro.name} › {self.name}"


class Tag(models.Model):
    """Tag specifico. Lista chiusa nell'MVP (60–80 tag, italiano)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    category = models.ForeignKey(TagCategory, on_delete=models.PROTECT, related_name="tags")
    slug = models.SlugField(max_length=60, unique=True)
    name = models.CharField(max_length=60)
    emoji = models.CharField(max_length=10, blank=True)
    city_specific = models.CharField(max_length=60, blank=True)  # "Interessi locali"
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tags"
        ordering = ["category__macro__sort_order", "name"]

    def __str__(self):
        return f"#{self.name}"

    @property
    def macro(self) -> TagMacro:
        return self.category.macro


# ─────────────────────────────────────────────────────────────────────────────
# PROFILO (T1)
# ─────────────────────────────────────────────────────────────────────────────
class Profile(models.Model):
    INTENT_CHOICES = [("dating", "🔥 Dating"), ("friends", "🤝 Amici"), ("networking", "💼 Networking")]
    RADAR_MODES = [("off", "Spento"), ("passive", "Passiva"), ("active", "Attiva")]
    BAN_STATUS = [
        ("none", "Nessuno"),
        ("monitored", "Monitorato"),
        ("suspended", "Sospeso"),
        ("review", "Revisione manuale"),
        ("banned", "Bannato"),
    ]
    # Preferenze dating — FACOLTATIVE, usate solo con intento "dating" e consenso art. 9.2.a GDPR
    GENDER_CHOICES = [("M", "Uomo"), ("F", "Donna"), ("NB", "Non binario"), ("NS", "Preferisco non dirlo")]
    SEEKING_CHOICES = [("M", "Uomini"), ("F", "Donne"), ("A", "Tutti")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")

    nickname = models.CharField(max_length=30)
    bio = models.CharField(max_length=160, blank=True)
    birth_date = models.DateField(null=True, blank=True)
    age_verified_at = models.DateTimeField(null=True, blank=True)  # dichiarazione 18+

    # Foto: visibile agli altri solo secondo il layer della singola connessione
    # TODO(M04): cifratura a riposo / storage privato con URL firmati
    photo = models.ImageField(upload_to="profiles/", null=True, blank=True)

    tags = models.ManyToManyField(Tag, blank=True, related_name="profiles")

    intent_mode = models.CharField(max_length=12, choices=INTENT_CHOICES, default="dating")
    radar_mode = models.CharField(max_length=8, choices=RADAR_MODES, default="off")

    gender = models.CharField(max_length=2, choices=GENDER_CHOICES, blank=True)
    seeking = models.CharField(max_length=1, choices=SEEKING_CHOICES, blank=True)
    dating_prefs_consent_at = models.DateTimeField(null=True, blank=True)

    reputation_score = models.SmallIntegerField(default=100)
    ban_status = models.CharField(max_length=10, choices=BAN_STATUS, default="none")
    badge_founder = models.BooleanField(default=False)

    wipe_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "profiles"
        indexes = [models.Index(fields=["radar_mode", "intent_mode"])]

    def __str__(self):
        return f"Profile({self.nickname})"

    # ── Età ────────────────────────────────────────────────────────────────
    @property
    def age(self) -> int | None:
        if not self.birth_date:
            return None
        today = date.today()
        years = today.year - self.birth_date.year
        if (today.month, today.day) < (self.birth_date.month, self.birth_date.day):
            years -= 1
        return years

    @property
    def is_adult_verified(self) -> bool:
        return bool(self.age_verified_at) and (self.age or 0) >= settings.MIN_AGE_YEARS

    # ── Radar ──────────────────────────────────────────────────────────────
    @property
    def radar_active(self) -> bool:
        return self.radar_mode != "off"

    @property
    def can_use_radar(self) -> bool:
        """Radar consentito: maggiorenne verificato, tag sufficienti, non sospeso."""
        return (
            self.user.is_active
            and self.is_adult_verified
            and self.ban_status in ("none", "monitored")
        )

    @property
    def radar_range_meters(self) -> int:
        if self.ban_status == "monitored":
            return settings.BLE_RADAR_RANGE_MONITORED_METERS
        return settings.BLE_RADAR_RANGE_METERS

    @property
    def dating_prefs_active(self) -> bool:
        """Genere/'cerco' si usano solo con intento dating e consenso esplicito."""
        return self.intent_mode == "dating" and self.dating_prefs_consent_at is not None

    @property
    def is_complete(self) -> bool:
        return bool(self.bio and self.photo)

    def get_tag_vector(self) -> list:
        return list(self.tags.values_list("id", flat=True))


# ─────────────────────────────────────────────────────────────────────────────
# OTP
# ─────────────────────────────────────────────────────────────────────────────
class OTPVerification(models.Model):
    """Codice OTP salvato SOLO come hash. Scade in 5 minuti, max 5 tentativi."""

    phone_number = models.CharField(max_length=20)
    code_hash = models.CharField(max_length=64)
    attempts = models.PositiveSmallIntegerField(default=0)
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "otp_verifications"
        indexes = [models.Index(fields=["phone_number", "is_used"])]

    def is_valid(self) -> bool:
        return (
            not self.is_used
            and timezone.now() < self.expires_at
            and self.attempts < settings.OTP_MAX_ATTEMPTS
        )


# ─────────────────────────────────────────────────────────────────────────────
# SICUREZZA COMMUNITY — Minority Report (T4, T5, T6)
# ─────────────────────────────────────────────────────────────────────────────
class Block(models.Model):
    """Blocco silenzioso, permanente, bidirezionale. Verificato PRIMA di ogni rilevamento."""

    blocker = models.ForeignKey(User, on_delete=models.CASCADE, related_name="blocks_made")
    blocked = models.ForeignKey(User, on_delete=models.CASCADE, related_name="blocks_received")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "blocks"
        constraints = [
            models.UniqueConstraint(fields=["blocker", "blocked"], name="unique_block"),
            models.CheckConstraint(condition=~models.Q(blocker=models.F("blocked")), name="no_self_block"),
        ]

    @staticmethod
    def exists_between(user_a_id, user_b_id) -> bool:
        return Block.objects.filter(
            models.Q(blocker_id=user_a_id, blocked_id=user_b_id)
            | models.Q(blocker_id=user_b_id, blocked_id=user_a_id)
        ).exists()


class Report(models.Model):
    CATEGORIES = [
        ("harassment", "Molestie"),
        ("fake", "Profilo falso"),
        ("inappropriate", "Contenuti inappropriati"),
        ("minor", "Possibile minorenne"),
        ("spam", "Spam / commerciale"),
        ("other", "Altro"),
    ]
    CONTEXTS = [("radar", "Radar"), ("chat", "Chat"), ("profile", "Profilo")]
    STATUSES = [("open", "Aperta"), ("reviewed", "Esaminata"), ("dismissed", "Archiviata")]

    reporter = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reports_made")
    reported = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reports_received")
    category = models.CharField(max_length=15, choices=CATEGORIES)
    context = models.CharField(max_length=10, choices=CONTEXTS)
    status = models.CharField(max_length=10, choices=STATUSES, default="open")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "reports"
        indexes = [models.Index(fields=["reported", "created_at"])]


class ReputationEvent(models.Model):
    EVENT_TYPES = [
        ("report", "Segnalazione"),
        ("block", "Blocco"),
        ("rate_limit", "Rate limit"),
        ("clean_week", "Settimana pulita"),
        ("achievement", "Achievement"),
        ("manual", "Intervento manuale"),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reputation_events")
    event_type = models.CharField(max_length=12, choices=EVENT_TYPES)
    delta = models.SmallIntegerField()
    new_score = models.SmallIntegerField()
    triggered_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "user_reputation"
        ordering = ["-created_at"]
