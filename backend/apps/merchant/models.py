"""
wid — Merchant App Models (Piano V16 §5)

Tier Bronze / Silver / Gold → commissioni, geofence e limiti offerte da settings.MERCHANT_TIERS.
Coupon: standard / flash / post_match · offerta % / € fisso / omaggio · QR firmato.
"""
import uuid
from decimal import Decimal

from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.contrib.gis.geos import Point
from django.db import models
from django.utils import timezone


class MerchantProfile(models.Model):
    CATEGORY_CHOICES = [
        ("bar", "Bar & aperitivo"),
        ("restaurant", "Ristorante"),
        ("club", "Club & discoteca"),
        ("cinema", "Cinema & cultura"),
        ("wine_bar", "Enoteca / wine bar"),
        ("food_stand", "Stand gastronomico (sagra)"),
        ("other", "Altro"),
    ]
    TIERS = [("bronze", "Bronze"), ("silver", "Silver"), ("gold", "Gold")]
    ONBOARDING = [("pending", "In attesa"), ("active", "Attivo"), ("suspended", "Sospeso")]
    STRIPE_STATUS = [("none", "Non collegato"), ("pending", "In verifica"), ("active", "Attivo"), ("restricted", "Limitato")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="merchant_profile")
    business_name = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    description = models.TextField(max_length=500, blank=True)
    address = models.CharField(max_length=300)
    phone = models.CharField(max_length=20, blank=True)
    location = gis_models.PointField(null=True, blank=True, srid=4326)

    tier = models.CharField(max_length=6, choices=TIERS, default="bronze")
    onboarding_status = models.CharField(max_length=10, choices=ONBOARDING, default="pending")
    post_match_opt_in = models.BooleanField(default=False)  # V16: opt-in, mai obbligatorio
    has_ibeacon = models.BooleanField(default=False)        # post-MVP
    stripe_connect_account_id = models.CharField(max_length=60, blank=True)
    stripe_connect_status = models.CharField(max_length=10, choices=STRIPE_STATUS, default="none")
    # Commissione 0% durante le sagre/beta (V16 §13): data di fine promozione
    zero_commission_until = models.DateTimeField(null=True, blank=True)

    tags = models.ManyToManyField("users.Tag", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "merchants"

    def __str__(self):
        return self.business_name

    @property
    def tier_config(self) -> dict:
        return settings.MERCHANT_TIERS[self.tier]

    @property
    def geofence_radius_meters(self) -> int:
        return self.tier_config["geofence_m"]

    def commission_rate(self, coupon_category: str = "standard") -> Decimal:
        if self.zero_commission_until and timezone.now() < self.zero_commission_until:
            return Decimal("0")
        key = "post_match_commission" if coupon_category == "post_match" else "commission"
        return Decimal(self.tier_config[key])

    @property
    def is_visible_on_radar(self) -> bool:
        wallet = getattr(self.user, "wallet", None)
        return self.onboarding_status == "active" and wallet is not None and wallet.is_active

    def set_location(self, latitude: float, longitude: float):
        self.location = Point(longitude, latitude, srid=4326)
        self.save(update_fields=["location"])


OFFER_TYPES = [("percentage", "Percentuale"), ("fixed", "Importo fisso"), ("gift", "Omaggio")]


class FlashOffer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    merchant = models.ForeignKey(MerchantProfile, on_delete=models.CASCADE, related_name="flash_offers")
    title = models.CharField(max_length=60)
    description = models.CharField(max_length=200, blank=True)
    offer_type = models.CharField(max_length=10, choices=OFFER_TYPES, default="percentage")
    offer_value = models.DecimalField(max_digits=8, decimal_places=2)          # % o €
    offer_estimated_value = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)  # omaggio
    max_redemptions = models.PositiveIntegerField(default=20)
    current_redemptions = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    started_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "flash_offers"

    def __str__(self):
        return f"FlashOffer({self.merchant.business_name}: {self.title})"

    def is_available(self) -> bool:
        return self.is_active and timezone.now() < self.expires_at and self.current_redemptions < self.max_redemptions


class Coupon(models.Model):
    STATUS_CHOICES = [("active", "Attivo"), ("redeemed", "Riscattato"), ("expired", "Scaduto"), ("voided", "Annullato")]
    CATEGORIES = [("standard", "Standard"), ("flash", "Offerta lampo"), ("post_match", "Post-match")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    merchant = models.ForeignKey(MerchantProfile, on_delete=models.CASCADE, related_name="coupons")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="coupons")
    flash_offer = models.ForeignKey(FlashOffer, null=True, blank=True, on_delete=models.SET_NULL, related_name="coupons")

    coupon_category = models.CharField(max_length=10, choices=CATEGORIES, default="standard")
    offer_type = models.CharField(max_length=10, choices=OFFER_TYPES, default="percentage")
    offer_value = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("10"))
    offer_estimated_value = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    offer_description = models.CharField(max_length=60)
    min_spend = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)

    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="active")
    transaction_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    commission_pct = models.DecimalField(max_digits=4, decimal_places=3, null=True, blank=True)
    commission_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    redeemed_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "coupons"
        indexes = [
            models.Index(fields=["status", "expires_at"]),
            models.Index(fields=["user", "merchant", "redeemed_at"]),
        ]

    def is_valid(self) -> bool:
        return self.status == "active" and timezone.now() < self.expires_at
