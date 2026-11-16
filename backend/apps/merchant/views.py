"""
wid — Merchant Views: profilo/tier, lead aggregati, offerte lampo, coupon e validazione QR.
"""
import logging
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib.gis.geos import Point
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.radar import registry
from core.events import log_flash_offer_event
from core.mqtt_client import send_flash_offer

from . import services
from .models import Coupon, FlashOffer, MerchantProfile

logger = logging.getLogger("apps")


class IsMerchant(permissions.BasePermission):
    message = "Funzione riservata ai merchant."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_merchant)


def _merchant_or_404(user):
    try:
        return user.merchant_profile, None
    except MerchantProfile.DoesNotExist:
        return None, Response({"error": "Profilo merchant non trovato."}, status=404)


def _profile_payload(mp: MerchantProfile) -> dict:
    cfg = mp.tier_config
    return {
        "id": str(mp.id),
        "business_name": mp.business_name,
        "category": mp.category,
        "description": mp.description,
        "address": mp.address,
        "tier": mp.tier,
        "commission_rate": str(mp.commission_rate("standard")),
        "post_match_commission_rate": str(mp.commission_rate("post_match")),
        "geofence_radius_meters": mp.geofence_radius_meters,
        "flash_offers_per_day": cfg["flash_per_day"],
        "post_match_opt_in": mp.post_match_opt_in,
        "onboarding_status": mp.onboarding_status,
        "is_visible_on_radar": mp.is_visible_on_radar,
        "location": {
            "latitude": mp.location.y if mp.location else None,
            "longitude": mp.location.x if mp.location else None,
        },
    }


class MerchantProfileView(APIView):
    """GET/PUT /api/v1/merchant/profile/ (il tier si cambia solo da admin/abbonamento)"""

    permission_classes = [IsMerchant]

    def get(self, request):
        mp, err = _merchant_or_404(request.user)
        return err or Response(_profile_payload(mp))

    def put(self, request):
        mp, _ = _merchant_or_404(request.user)
        mp = mp or MerchantProfile(user=request.user)
        for field in ["business_name", "category", "description", "address", "phone", "post_match_opt_in"]:
            if field in request.data:
                setattr(mp, field, request.data[field])
        lat, lng = request.data.get("latitude"), request.data.get("longitude")
        if lat is not None and lng is not None:
            mp.location = Point(float(lng), float(lat), srid=4326)
        mp.save()
        return Response(_profile_payload(mp))


class NearbyLeadsView(APIView):
    """
    GET /api/v1/merchant/leads/
    Conteggio aggregato e anonimo degli utenti con radar acceso nel geofence.
    Le posizioni sono lette solo dalla cache volatile (TTL 10 min).
    """

    permission_classes = [IsMerchant]

    def get(self, request):
        mp, err = _merchant_or_404(request.user)
        if err:
            return err
        if not mp.location:
            return Response({"error": "Posizione merchant non configurata."}, status=400)
        from apps.users.models import Profile

        by_macro: dict[str, int] = {}
        total = 0
        for profile in Profile.objects.exclude(radar_mode="off").prefetch_related("tags__category__macro")[:2000]:
            if not services.in_geofence(mp, registry.get_position(profile.user_id)):
                continue
            total += 1
            for macro in {t.category.macro.slug for t in profile.tags.all()}:
                by_macro[macro] = by_macro.get(macro, 0) + 1
        # k-anonimato minimo: sotto 5 persone non si mostrano dettagli
        if total < 5:
            by_macro = {}
        return Response({
            "total_leads_nearby": total,
            "radius_meters": mp.geofence_radius_meters,
            "leads_by_interest": by_macro,
            "merchant_visible": mp.is_visible_on_radar,
        })


class FlashOfferCreateView(APIView):
    """
    POST /api/v1/merchant/flash-offer/
    Body: {"title", "description", "offer_type": "percentage|fixed|gift", "offer_value",
           "offer_estimated_value" (omaggio), "duration_minutes", "max_redemptions"}
    """

    permission_classes = [IsMerchant]

    def post(self, request):
        mp, err = _merchant_or_404(request.user)
        if err:
            return err
        if not mp.is_visible_on_radar:
            return Response({"error": "Wallet esaurito o locale non attivo."}, status=status.HTTP_402_PAYMENT_REQUIRED)
        limit = mp.tier_config["flash_per_day"]
        if limit is not None and services.flash_offers_today(mp) >= limit:
            return Response({"error": f"Limite di {limit} offerte lampo al giorno per il tier {mp.tier}."}, status=429)

        offer_type = request.data.get("offer_type", "percentage")
        try:
            offer_value = Decimal(str(request.data.get("offer_value", request.data.get("discount_percentage", 20))))
            estimated = request.data.get("offer_estimated_value")
            estimated = Decimal(str(estimated)) if estimated not in (None, "") else None
        except InvalidOperation:
            return Response({"error": "Valori offerta non validi."}, status=400)
        if offer_type not in ("percentage", "fixed", "gift"):
            return Response({"error": "offer_type non valido."}, status=400)
        if offer_type == "percentage" and not 0 < offer_value <= 100:
            return Response({"error": "Percentuale tra 1 e 100."}, status=400)
        if offer_type == "gift" and not estimated:
            return Response({"error": "Per l'omaggio indica il valore stimato."}, status=400)

        duration = min(int(request.data.get("duration_minutes", 45)), settings.FLASH_OFFER_MAX_DURATION_MINUTES)
        offer = FlashOffer.objects.create(
            merchant=mp,
            title=str(request.data.get("title", "Offerta lampo"))[:60],
            description=str(request.data.get("description", ""))[:200],
            offer_type=offer_type,
            offer_value=offer_value,
            offer_estimated_value=estimated,
            max_redemptions=int(request.data.get("max_redemptions", 20)),
            expires_at=timezone.now() + timedelta(minutes=duration),
        )
        payload = {
            "event": "flash_offer",
            "offer_id": str(offer.id),
            "merchant_name": mp.business_name,
            "title": offer.title,
            "offer_type": offer.offer_type,
            "offer_value": str(offer.offer_value),
            "expires_at": offer.expires_at.isoformat(),
        }
        # TODO(M07): push 1 per offerta/utente/locale/giorno — geofence → tag CPC → visit history
        send_flash_offer(str(mp.id), payload)
        log_flash_offer_event(str(mp.id), {"offer_type": offer.offer_type})
        return Response({"offer_id": str(offer.id), "title": offer.title, "expires_at": offer.expires_at.isoformat()},
                        status=status.HTTP_201_CREATED)


class CouponGenerateView(APIView):
    """
    POST /api/v1/merchant/coupon/generate/  (app consumer)
    Body: {"merchant_id": "...", "offer_id": "..." (opz.)}
    QR generato solo su richiesta, solo nel geofence, max 1 coupon riscattato ogni 7 gg per locale.
    """

    def post(self, request):
        mp = MerchantProfile.objects.filter(id=request.data.get("merchant_id")).select_related("user").first()
        if not mp or not mp.is_visible_on_radar:
            return Response({"error": "Locale non disponibile."}, status=404)
        if not services.in_geofence(mp, registry.get_position(request.user.id)):
            return Response({"error": "Avvicinati al locale e tieni il radar acceso."}, status=status.HTTP_409_CONFLICT)
        if services.recently_redeemed(request.user, mp):
            return Response({"error": "Hai già usato un'offerta di questo locale negli ultimi 7 giorni."}, status=409)

        category, offer_type, value, estimated, desc, flash = "standard", "percentage", Decimal("10"), None, "Offerta wid", None
        offer_id = request.data.get("offer_id")
        if offer_id:
            flash = FlashOffer.objects.filter(id=offer_id, merchant=mp).first()
            if not flash or not flash.is_available():
                return Response({"error": "Offerta non più disponibile."}, status=410)
            category, offer_type, value, estimated = "flash", flash.offer_type, flash.offer_value, flash.offer_estimated_value
            desc = flash.title

        coupon = Coupon.objects.create(
            merchant=mp, user=request.user, flash_offer=flash, coupon_category=category,
            offer_type=offer_type, offer_value=value, offer_estimated_value=estimated, offer_description=desc[:60],
            expires_at=timezone.now() + timedelta(minutes=settings.COUPON_QR_EXPIRY_MINUTES),
        )
        qr_payload = services.make_qr_payload(coupon)
        return Response({
            "coupon_id": str(coupon.id),
            "offer_type": coupon.offer_type,
            "offer_value": str(coupon.offer_value),
            "description": coupon.offer_description,
            "expires_at": coupon.expires_at.isoformat(),
            "qr_payload": qr_payload,
            "qr_code_base64": services.qr_png_base64(qr_payload),
            "merchant": {"name": mp.business_name, "address": mp.address},
        }, status=status.HTTP_201_CREATED)


class CouponValidateView(APIView):
    """
    POST /api/v1/merchant/coupon/validate/
    Body: {"qr_payload": "wid://coupon/<token firmato>", "receipt_value": 25.00}
    Risposta: result = green (valido) / orange (già usato 7 gg) / red (non valido).
    """

    permission_classes = [IsMerchant]

    def post(self, request):
        qr_payload = request.data.get("qr_payload")
        coupon_id = services.parse_qr_payload(qr_payload) if qr_payload else None
        if not coupon_id:
            return Response({"result": "red", "reason": "QR non riconosciuto."}, status=400)
        try:
            receipt = Decimal(str(request.data.get("receipt_value")))
            if receipt <= 0:
                raise InvalidOperation
        except (InvalidOperation, TypeError):
            return Response({"result": "red", "reason": "Importo scontrino non valido."}, status=400)

        outcome = services.validate_and_redeem(request.user, coupon_id, receipt)
        code = {"green": 200, "orange": 409, "red": 422}[outcome["result"]]
        return Response(dict(outcome), status=code)
