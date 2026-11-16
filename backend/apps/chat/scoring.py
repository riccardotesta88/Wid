"""
wid — Score di connessione e sblocco progressivo (funzioni pure, Piano V16 §4.4).

  score = min_BLE × 1 + messaggi_testo_validi × 2 + audio_validi × 3
  Layer: L1 ≥ 0 · L2 ≥ 20 · L3 ≥ 60 · L4 ≥ 60 + consenso reciproco
  sigma blur = max(0, 24 × (1 − (score − 20) / 40))   (animazione client 800 ms)
"""
from django.conf import settings


def connection_score(proximity_minutes: float, text_messages: int, audio_messages: int) -> float:
    return round(
        proximity_minutes * settings.SCORE_WEIGHT_BLE_MINUTE
        + text_messages * settings.SCORE_WEIGHT_TEXT
        + audio_messages * settings.SCORE_WEIGHT_AUDIO,
        2,
    )


def unlock_layer(score: float, mutual_layer4_consent: bool = False) -> int:
    t = settings.UNLOCK_LAYER_THRESHOLDS
    if score >= t[4] and mutual_layer4_consent:
        return 4
    if score >= t[3]:
        return 3
    if score >= t[2]:
        return 2
    return 1


def blur_sigma(score: float) -> float:
    """Sigma gaussiana per la foto: 24 fino a score 20, poi lineare fino a 0 a score 60."""
    if score <= 20:
        return 24.0
    return round(max(0.0, 24 * (1 - (score - 20) / 40)), 2)


def is_valid_text(text: str) -> bool:
    return settings.CHAT_TEXT_MIN_VALID_CHARS <= len(text.strip()) <= settings.CHAT_TEXT_MAX_CHARS


def is_valid_audio(seconds: float) -> bool:
    return settings.CHAT_AUDIO_MIN_VALID_SECONDS <= seconds <= settings.CHAT_AUDIO_MAX_SECONDS
