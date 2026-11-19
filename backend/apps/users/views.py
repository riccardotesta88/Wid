"""
wid — Users Views: OTP, profilo, tag, modalità radar, intento, blocchi, segnalazioni, GDPR.
"""
import logging

from django.conf import settings
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import Profile, Tag, TagMacro, User
from .serializers import (
    BlockSerializer,
    OTPRequestSerializer,
    OTPVerifySerializer,
    ProfileSerializer,
    ReportSerializer,
    SocialLoginSerializer,
    TagMacroSerializer,
    TagSerializer,
    UserSerializer,
)
from .services import block_user, delete_account, issue_otp, report_user, send_otp_sms

logger = logging.getLogger("apps")


# ─────────────────────────────────────────────────────────────────────────────
# OTP
# ─────────────────────────────────────────────────────────────────────────────
class OTPRequestView(APIView):
    """POST /api/v1/users/auth/otp/request/"""

    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp_request"

    def post(self, request):
        serializer = OTPRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone = serializer.validated_data["phone_number"]
        send_otp_sms(phone, issue_otp(phone))
        # Risposta identica in ogni caso: nessuna enumerazione dei numeri registrati
        return Response({"message": f"Se il numero è valido riceverai un codice valido {settings.OTP_TTL_MINUTES} minuti."})


class OTPVerifyView(APIView):
    """POST /api/v1/users/auth/otp/verify/ — restituisce i JWT di sessione."""

    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp_verify"

    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.get_tokens())


class SocialLoginView(APIView):
    """POST /api/v1/users/auth/social/ — Google/Apple/Facebook (ADR-0011)."""

    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "social_login"

    def post(self, request):
        serializer = SocialLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.get_tokens())


# ─────────────────────────────────────────────────────────────────────────────
# PROFILO
# ─────────────────────────────────────────────────────────────────────────────
class MeView(APIView):
    """GET/PUT /api/v1/users/me/"""

    def get(self, request):
        return Response(UserSerializer(request.user, context={"request": request}).data)

    def put(self, request):
        profile = request.user.profile
        serializer = ProfileSerializer(profile, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    patch = put


class ProfilePhotoView(APIView):
    """POST /api/v1/users/me/photo/"""

    MAX_BYTES = 5 * 1024 * 1024

    def post(self, request):
        photo = request.FILES.get("photo")
        if not photo:
            return Response({"error": "Nessuna foto fornita."}, status=status.HTTP_400_BAD_REQUEST)
        if photo.size > self.MAX_BYTES or not (photo.content_type or "").startswith("image/"):
            return Response({"error": "Immagine non valida (max 5 MB)."}, status=status.HTTP_400_BAD_REQUEST)
        profile = request.user.profile
        if profile.photo:
            profile.photo.delete(save=False)
        profile.photo = photo
        profile.save(update_fields=["photo", "updated_at"])
        return Response({"message": "Foto caricata. Gli altri la vedranno solo con lo sblocco progressivo."})


class TagListView(generics.ListAPIView):
    """GET /api/v1/users/tags/?macro=musica"""

    serializer_class = TagSerializer
    pagination_class = None

    def get_queryset(self):
        qs = Tag.objects.filter(is_active=True).select_related("category__macro")
        macro = self.request.query_params.get("macro")
        if macro:
            qs = qs.filter(category__macro__slug=macro)
        return qs


class TagMacroListView(generics.ListAPIView):
    """GET /api/v1/users/tags/macros/"""

    serializer_class = TagMacroSerializer
    pagination_class = None
    queryset = TagMacro.objects.all()


def _apply_radar_mode(request, mode: str) -> Response:
    if mode not in dict(Profile.RADAR_MODES):
        return Response({"error": "mode deve essere off, passive o active."}, status=400)
    profile = request.user.profile
    if mode != "off":
        if not profile.can_use_radar:
            return Response(
                {"error": "Radar non disponibile: conferma la maggiore età o verifica lo stato dell'account."},
                status=status.HTTP_403_FORBIDDEN,
            )
        from apps.radar.models import MatchingConfig

        tags_min = MatchingConfig.current().tags_min_per_user
        if profile.tags.count() < tags_min:
            return Response(
                {"error": f"Seleziona almeno {tags_min} tag per attivare il radar."},
                status=status.HTTP_400_BAD_REQUEST,
            )
    profile.radar_mode = mode
    profile.save(update_fields=["radar_mode", "updated_at"])
    if mode == "off":
        from apps.radar.registry import forget_user

        forget_user(request.user.id)  # revoca consenso GPS: stop immediato
    return Response({"radar_mode": mode, "radar_active": profile.radar_active})


class RadarModeView(APIView):
    """
    POST /api/v1/users/radar/mode/   Body: {"mode": "off" | "passive" | "active"}
    L'app passa ad "active" solo in foreground e torna "passive" in background.
    """

    def post(self, request):
        return _apply_radar_mode(request, request.data.get("mode"))


class RadarToggleView(APIView):
    """POST /api/v1/users/radar/toggle/ — compatibilità app esistente (off ↔ passive)."""

    def post(self, request):
        return _apply_radar_mode(request, "off" if request.user.profile.radar_active else "passive")


class IntentView(APIView):
    """POST /api/v1/users/intent/  Body: {"intent": "dating" | "friends" | "networking"}"""

    def post(self, request):
        intent = request.data.get("intent")
        if intent not in dict(Profile.INTENT_CHOICES):
            return Response({"error": "intent non valido."}, status=400)
        profile = request.user.profile
        profile.intent_mode = intent
        profile.save(update_fields=["intent_mode", "updated_at"])
        return Response({"intent_mode": intent})


# ─────────────────────────────────────────────────────────────────────────────
# BLOCCHI / SEGNALAZIONI
# ─────────────────────────────────────────────────────────────────────────────
class BlockView(APIView):
    """POST /api/v1/users/block/  Body: {"user_id": "..."} — silenzioso e permanente."""

    def post(self, request):
        s = BlockSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        target = get_object_or_404(User, id=s.validated_data["user_id"])
        try:
            block_user(request.user, target)
        except ValueError as exc:
            return Response({"error": str(exc)}, status=400)
        return Response({"status": "blocked"})


class ReportView(APIView):
    """POST /api/v1/users/report/  Body: {"user_id", "category", "context"}"""

    def post(self, request):
        s = ReportSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        target = get_object_or_404(User, id=s.validated_data["user_id"])
        try:
            report_user(request.user, target, s.validated_data["category"], s.validated_data["context"])
        except ValueError as exc:
            return Response({"error": str(exc)}, status=400)
        return Response({"status": "reported"}, status=status.HTTP_201_CREATED)


# ─────────────────────────────────────────────────────────────────────────────
# GDPR
# ─────────────────────────────────────────────────────────────────────────────
class DeleteAccountView(APIView):
    """DELETE /api/v1/users/me/delete/ — cancellazione definitiva (art. 17 GDPR)."""

    def delete(self, request):
        delete_account(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)
