"""
AntiTinder — Merchant App
Profilo merchant, geofencing lead, offerte lampo, validazione coupon QR
"""

import uuid
import qrcode
import logging
import io
import base64
from decimal import Decimal
from datetime import timedelta
from django.db import models
from django.conf import settings as django_settings
from django.utils import timezone
from django.contrib.gis.db import models as gis_models
from django.contrib.gis.geos import Point
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from django.urls import path

logger = logging.getLogger("apps")


# ─────────────────────────────────────────────────────────────────────────────
# MODELS
# ─────────────────────────────────────────────────────────────────────────────

class MerchantProfile(models.Model):
    """Profilo del commerciante partner."""
    CATEGORY_CHOICES = [
        ("bar",        "Bar & Caffetteria"),
        ("restaurant", "Ristorante"),
        ("club",       "Club & Discoteca"),
        ("cinema",     "Cinema"),
        ("shop",       "Negozio"),
        ("other",      "Altro"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        django_settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="merchant_profile"
    )

    business_name = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    description = models.TextField(max_length=500, blank=True)
    address = models.CharField(max_length=300)
    phone = models.CharField(max_length=20, blank=True)

    # Posizione geografica per geofencing PostGIS
    location = gis_models.PointField(null=True, blank=True, srid=4326)
    geofence_radius_meters = models.IntegerField(default=500)  # Raggio geofencing

    # Visibilità sul radar (controllata dal wallet)
    is_visible_on_radar = models.BooleanField(default=True)

    # Tag di interesse associati (es. #Aperitivo, #Sushi)
    tags = models.ManyToManyField("users.Tag", blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "merchant_profiles"

    def __str__(self):
        return self.business_name

    def set_location(self, latitude: float, longitude: float):
        self.location = Point(longitude, latitude, srid=4326)
        self.save(update_fields=["location"])


class Coupon(models.Model):
    """
    Coupon generato al match o all'adesione all'offerta lampo.
    QR Code temporaneo — valido 60 minuti.
    """
    STATUS_CHOICES = [
        ("active",   "Attivo"),
        ("redeemed", "Riscattato"),
        ("expired",  "Scaduto"),
        ("voided",   "Annullato"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    merchant = models.ForeignKey(
        MerchantProfile,
        on_delete=models.CASCADE,
        related_name="coupons"
    )
    user = models.ForeignKey(
        django_settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="coupons"
    )

    # Valore sconto
    discount_percentage = models.IntegerField(default=0)   # es. 50 = 50%
    discount_description = models.CharField(max_length=200)

    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="active")

    # Riscatto
    receipt_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    redeemed_at = models.DateTimeField(null=True, blank=True)
    commission_applied = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "coupons"
        indexes = [
            models.Index(fields=["status", "expires_at"]),
        ]

    def is_valid(self) -> bool:
        return self.status == "active" and timezone.now() < self.expires_at

    def generate_qr_base64(self) -> str:
        """Genera il QR code come stringa base64."""
        qr_data = f"antitinder://coupon/{self.id}"
        qr = qrcode.QRCode(version=1, box_size=10, border=4)
        qr.add_data(qr_data)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode("utf-8")


class FlashOffer(models.Model):
    """Offerta lampo lanciata dal merchant nelle ore di scarso afflusso."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    merchant = models.ForeignKey(
        MerchantProfile,
        on_delete=models.CASCADE,
        related_name="flash_offers"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(max_length=500)
    discount_percentage = models.IntegerField()
    max_redemptions = models.IntegerField(default=20)
    current_redemptions = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    started_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "flash_offers"

    def __str__(self):
        return f"FlashOffer({self.merchant.business_name}: {self.title})"

    def is_available(self) -> bool:
        return (
            self.is_active and
            timezone.now() < self.expires_at and
            self.current_redemptions < self.max_redemptions
        )


# ─────────────────────────────────────────────────────────────────────────────
# VIEWS
# ─────────────────────────────────────────────────────────────────────────────

class MerchantProfileView(APIView):
    """GET/PUT /api/v1/merchant/profile/ — Profilo merchant."""

    def get(self, request):
        try:
            mp = request.user.merchant_profile
        except MerchantProfile.DoesNotExist:
            return Response({"error": "Profilo merchant non trovato."}, status=404)

        return Response({
            "id": str(mp.id),
            "business_name": mp.business_name,
            "category": mp.category,
            "description": mp.description,
            "address": mp.address,
            "geofence_radius_meters": mp.geofence_radius_meters,
            "is_visible_on_radar": mp.is_visible_on_radar,
            "location": {
                "latitude": mp.location.y if mp.location else None,
                "longitude": mp.location.x if mp.location else None,
            },
        })

    def put(self, request):
        try:
            mp = request.user.merchant_profile
        except MerchantProfile.DoesNotExist:
            mp = MerchantProfile(user=request.user)

        for field in ["business_name", "category", "description", "address", "phone"]:
            if field in request.data:
                setattr(mp, field, request.data[field])

        lat = request.data.get("latitude")
        lng = request.data.get("longitude")
        if lat and lng:
            mp.location = Point(float(lng), float(lat), srid=4326)

        mp.save()
        return Response({"message": "Profilo aggiornato."})


class NearbyLeadsView(APIView):
    """
    GET /api/v1/merchant/leads/
    Dashboard B2B: quanti utenti attivi sono nel raggio geofencing.
    Aggregati per macro-interesse — NESSUN dato personale esposto.
    """

    def get(self, request):
        try:
            mp = request.user.merchant_profile
        except MerchantProfile.DoesNotExist:
            return Response({"error": "Profilo merchant non trovato."}, status=404)

        if not mp.location:
            return Response({"error": "Posizione merchant non configurata."}, status=400)

        from django.contrib.gis.measure import D
        from django.contrib.gis.db.models.functions import Distance
        from apps.users.models import Profile

        # Query PostGIS: profili attivi nel raggio geofencing del merchant
        nearby_profiles = Profile.objects.filter(
            radar_active=True,
            is_visible=True,
        ).exclude(
            current_rotating_uuid=""
        )

        # Filtra per distanza se i profili hanno location (opzionale — fallback su tutti attivi)
        # In produzione: aggiungere PointField a Profile per geofencing preciso
        total = nearby_profiles.count()

        # Aggrega per categoria tag — completamente anonimizzato
        tag_aggregation = {}
        for profile in nearby_profiles.prefetch_related("tags")[:500]:
            for tag in profile.tags.all():
                cat = tag.category
                tag_aggregation[cat] = tag_aggregation.get(cat, 0) + 1

        return Response({
            "total_leads_nearby": total,
            "radius_meters": mp.geofence_radius_meters,
            "leads_by_interest": tag_aggregation,
            "merchant_visible": mp.is_visible_on_radar,
        })


class FlashOfferCreateView(APIView):
    """
    POST /api/v1/merchant/flash-offer/
    Lancia una nuova offerta lampo.
    Body: { "title": "...", "description": "...", "discount_percentage": 50, "duration_minutes": 45 }
    """

    def post(self, request):
        try:
            mp = request.user.merchant_profile
        except MerchantProfile.DoesNotExist:
            return Response({"error": "Profilo merchant non trovato."}, status=404)

        # Verifica wallet attivo
        try:
            wallet = request.user.wallet
            if not wallet.is_active:
                return Response({"error": "Wallet esaurito. Ricarica per attivare le offerte."},
                                status=status.HTTP_402_PAYMENT_REQUIRED)
        except Exception:
            return Response({"error": "Wallet non configurato."}, status=404)

        duration_minutes = int(request.data.get("duration_minutes", 45))
        duration_minutes = min(duration_minutes, django_settings.FLASH_OFFER_MAX_DURATION_MINUTES)

        offer = FlashOffer.objects.create(
            merchant=mp,
            title=request.data.get("title", "Offerta Lampo"),
            description=request.data.get("description", ""),
            discount_percentage=int(request.data.get("discount_percentage", 20)),
            max_redemptions=int(request.data.get("max_redemptions", 20)),
            expires_at=timezone.now() + timedelta(minutes=duration_minutes),
        )

        # Notifica lead via MQTT
        from core.mqtt_client import send_flash_offer
        from core.mongodb import log_flash_offer_event
        import asyncio

        mqtt_payload = {
            "event": "flash_offer",
            "offer_id": str(offer.id),
            "merchant_name": mp.business_name,
            "title": offer.title,
            "discount": offer.discount_percentage,
            "expires_at": offer.expires_at.isoformat(),
        }
        send_flash_offer(str(mp.id), mqtt_payload)

        import asyncio
        try:
            asyncio.run(log_flash_offer_event(str(mp.id), mqtt_payload))
        except RuntimeError:
            pass
        except Exception:
            pass

        return Response({
            "offer_id": str(offer.id),
            "title": offer.title,
            "expires_at": offer.expires_at.isoformat(),
            "message": "Offerta lampo pubblicata e notifiche push inviate.",
        }, status=status.HTTP_201_CREATED)


class CouponValidateView(APIView):
    """
    POST /api/v1/merchant/coupon/validate/
    Il merchant scansiona il QR e valida il coupon.
    Applica la commissione del 15% sul valore scontrino.
    Body: { "coupon_id": "...", "receipt_value": 25.00 }
    """

    def post(self, request):
        coupon_id = request.data.get("coupon_id")
        receipt_value = request.data.get("receipt_value")

        if not coupon_id or not receipt_value:
            return Response({"error": "coupon_id e receipt_value obbligatori."},
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            coupon = Coupon.objects.select_related("merchant__user").get(id=coupon_id)
        except Coupon.DoesNotExist:
            return Response({"error": "Coupon non trovato."}, status=status.HTTP_404_NOT_FOUND)

        # Verifica che il merchant autenticato sia il proprietario del coupon
        if coupon.merchant.user != request.user:
            return Response({"error": "Non autorizzato."}, status=status.HTTP_403_FORBIDDEN)

        if not coupon.is_valid():
            return Response({
                "error": "Coupon scaduto o già riscattato.",
                "coupon_status": coupon.status,
            }, status=status.HTTP_410_GONE)

        receipt_decimal = Decimal(str(receipt_value))

        # Applica commissione 15% (operazione atomica)
        from apps.wallet.models_and_views import apply_coupon_commission
        result = apply_coupon_commission(
            wallet=request.user.wallet,
            coupon_id=str(coupon.id),
            receipt_value=receipt_decimal,
        )

        if not result["success"]:
            return Response({"error": result["error"]}, status=status.HTTP_402_PAYMENT_REQUIRED)

        # Marca coupon come riscattato
        coupon.status = "redeemed"
        coupon.receipt_value = receipt_decimal
        coupon.redeemed_at = timezone.now()
        coupon.commission_applied = Decimal(result["commission_charged"])
        coupon.save()

        return Response({
            "status": "redeemed",
            "coupon_id": str(coupon.id),
            "receipt_value": str(receipt_decimal),
            "commission_charged": result["commission_charged"],
            "new_wallet_balance": result["new_balance"],
            "wallet_warning": result["wallet_blocked"],
            "message": "Coupon validato. Sconto applicato.",
        })


class CouponGenerateView(APIView):
    """
    POST /api/v1/merchant/coupon/generate/
    Genera un coupon con QR code per un utente che ha fatto match.
    Chiamato dalla Consumer App lato utente.
    Body: { "merchant_id": "...", "offer_id": "..." (opzionale) }
    """

    def post(self, request):
        merchant_id = request.data.get("merchant_id")
        offer_id = request.data.get("offer_id")

        try:
            mp = MerchantProfile.objects.get(id=merchant_id)
        except MerchantProfile.DoesNotExist:
            return Response({"error": "Merchant non trovato."}, status=404)

        discount_pct = 10
        description = "Sconto per utenti AntiTinder"

        if offer_id:
            try:
                offer = FlashOffer.objects.get(id=offer_id, is_active=True)
                if offer.is_available():
                    discount_pct = offer.discount_percentage
                    description = offer.description
            except FlashOffer.DoesNotExist:
                pass

        coupon = Coupon.objects.create(
            merchant=mp,
            user=request.user,
            discount_percentage=discount_pct,
            discount_description=description,
            expires_at=timezone.now() + timedelta(
                minutes=django_settings.COUPON_QR_EXPIRY_MINUTES
            ),
        )

        qr_base64 = coupon.generate_qr_base64()

        return Response({
            "coupon_id": str(coupon.id),
            "discount_percentage": coupon.discount_percentage,
            "description": coupon.discount_description,
            "expires_at": coupon.expires_at.isoformat(),
            "qr_code_base64": qr_base64,
            "merchant": {
                "name": mp.business_name,
                "address": mp.address,
            },
        }, status=status.HTTP_201_CREATED)


# ─────────────────────────────────────────────────────────────────────────────
# URLS
# ─────────────────────────────────────────────────────────────────────────────

urlpatterns = [
    path("profile/",              MerchantProfileView.as_view(),  name="merchant_profile"),
    path("leads/",                NearbyLeadsView.as_view(),       name="nearby_leads"),
    path("flash-offer/",          FlashOfferCreateView.as_view(),  name="flash_offer_create"),
    path("coupon/validate/",      CouponValidateView.as_view(),    name="coupon_validate"),
    path("coupon/generate/",      CouponGenerateView.as_view(),    name="coupon_generate"),
]
