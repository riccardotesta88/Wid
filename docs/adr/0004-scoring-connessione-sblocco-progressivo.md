# ADR-0004 — Scoring della connessione e sblocco progressivo (layer foto)

- **Data:** 2026-11-16
- **Stato:** accettata
- **Modulo:** M10/M11 (chat)
- **Autore:** founder (Piano V16 §1) / IA: Claude (formalizzazione ADR)

## Contesto

Dopo un match, la chat tra due utenti inizia "alla cieca" (foto sfocata, informazioni
minime): lo sblocco progressivo delle informazioni (bio, età, foto nitida) deve premiare
l'interazione reale (tempo passato vicini, messaggi scambiati) e non essere gratuito o
instantaneo, per ridurre comportamenti predatori e incentivare conversazioni autentiche.

## Decisione

- **Formula di score:** `score = min_BLE × 1 + messaggi_validi × 2 + audio_validi × 3`.
  - Un messaggio di testo è "valido" solo se ha **almeno 10 caratteri**.
  - Un messaggio audio è "valido" solo se dura **almeno 3 secondi** (e comunque non più di
    20, il limite superiore della chat).
- **Layer di sblocco:**
  - **L1** (score ≥ 0): nickname.
  - **L2** (score ≥ 20): + bio, + foto (sfocata secondo `blur_sigma`).
  - **L3** (score ≥ 60): + età.
  - **L4** (score ≥ 60 **e** consenso reciproco esplicito entro la finestra di 24h):
    foto nitida (sigma = 0).
- **Sfocatura:** `sigma = max(0, 24 × (1 − (score − 20) / 40))`, con animazione di
  sblocco di 800 ms (vedi design-tokens `motion.unblur`).
- Il consenso per L4 è **per-connessione**, non un flag globale di profilo: il campo
  `Profile.photo_blur_level` è stato rimosso a favore di `ChatSession.unlock_level` /
  `blur_sigma` calcolati per ogni singola sessione.

## Alternative considerate

- **Sblocco a tempo fisso** (es. foto nitida dopo 24h di chat attiva, indipendentemente
  dai contenuti) — pro: semplice; contro: non premia l'interazione reale, aggirabile
  lasciando la chat aperta senza scambiare nulla.
- **Sblocco manuale reciproco unico** (un solo "sblocca tutto" bidirezionale) — pro:
  immediato da implementare; contro: perde la gradualità (bio/età prima della foto) che
  riduce il rischio di esposizione prematura di dati sensibili.

## Conseguenze

- **Codice:** `apps/chat/scoring.py` (`connection_score`, `unlock_layer`, `blur_sigma`)
  è l'unica fonte di verità; `ChatSession.recompute()` va richiamato ad ogni evento
  (messaggio, audio, ping BLE) per mantenere lo score coerente.
- **UX:** la sfocatura server-side delle varianti foto è ancora da fare (oggi il client
  applica il blur lato app, vedi GAP_REPORT_V16 M11) — rischio che un client modificato
  bypassi la sfocatura; da marcare come debito tecnico di sicurezza prima del lancio.
- **Privacy:** l'età (L3) e la foto nitida (L4) non sono mai esposte senza che l'score
  lo permetta, riducendo l'esposizione di dati personali a connessioni superficiali.
