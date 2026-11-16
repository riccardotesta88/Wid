"""
AntiTinder — Users Views
Autenticazione OTP, gestione profilo, tag
"""

import logging
from rest_framework import generics, status, permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from .models import User, Profile, Tag
from .serializers import (
    OTPRequestSerializer, OTPVerifySerializer,
    UserSerializer, ProfileSerializer, TagSerializer,
)

logger = logging.getLogger("apps")


# ─────────────────────────────────────────────────────────────────────────────
# AUTENTICAZIONE OTP
# ─────────────────────────────────────────────────────────────────────────────

class OTPRequestView(APIView):
    """POST /api/v1/users/auth/otp/request/ — Invia OTP via SMS."""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = OTPRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        code = serializer.create_otp()

        # In produzione: invia via SMS (Twilio/AWS SNS)
        # Per ora: log in console (dev mode)
        logger.info(f"OTP generato per {serializer.validated_data['phone_number']}: {code}")

        return Response(
            {"message": "OTP inviato. Valido per 5 minuti."},
            status=status.HTTP_200_OK
        )


class OTPVerifyView(APIView):
    """POST /api/v1/users/auth/otp/verify/ — Verifica OTP e restituisce JWT."""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        tokens = serializer.get_tokens()
        return Response(tokens, status=status.HTTP_200_OK)


# ─────────────────────────────────────────────────────────────────────────────
# PROFILO UTENTE
# ─────────────────────────────────────────────────────────────────────────────

class MeView(APIView):
    """GET/PUT /api/v1/users/me/ — Profilo dell'utente autenticato."""

    def get(self, request):
        serializer = UserSerializer(request.user, context={"request": request})
        return Response(serializer.data)

    def put(self, request):
        profile = request.user.profile
        serializer = ProfileSerializer(
            profile, data=request.data, partial=True,
            context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ProfilePhotoView(APIView):
    """POST /api/v1/users/me/photo/ — Upload foto profilo."""

    def post(self, request):
        profile = request.user.profile
        if "photo" not in request.FILES:
            return Response(
                {"error": "Nessuna foto fornita."},
                status=status.HTTP_400_BAD_REQUEST
            )
        profile.photo = request.FILES["photo"]
        profile.photo_blur_level = 100  # Reset blur al 100%
        profile.save()
        return Response({"message": "Foto caricata. Sarà sbloccata progressivamente."})


class TagListView(generics.ListAPIView):
    """GET /api/v1/users/tags/ — Lista tutti i tag disponibili."""
    queryset = Tag.objects.filter(is_active=True)
    serializer_class = TagSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset()
        category = self.request.query_params.get("category")
        if category:
            qs = qs.filter(category=category)
        return qs


class RadarToggleView(APIView):
    """POST /api/v1/users/radar/toggle/ — Attiva/disattiva radar BLE."""

    def post(self, request):
        profile = request.user.profile
        profile.radar_active = not profile.radar_active
        profile.save()

        return Response({
            "radar_active": profile.radar_active,
            "message": "Radar attivato." if profile.radar_active else "Radar disattivato.",
        })


class DeleteAccountView(APIView):
    """DELETE /api/v1/users/me/ — Cancellazione account (GDPR wipe totale)."""

    def delete(self, request):
        user = request.user
        # Wipe completo: profilo, sessioni, wallet
        user.profile.photo.delete(save=False) if user.profile.photo else None
        user.delete()
        logger.info(f"Account eliminato per GDPR compliance")
        return Response(
            {"message": "Account e tutti i dati correlati eliminati definitivamente."},
            status=status.HTTP_204_NO_CONTENT
        )
