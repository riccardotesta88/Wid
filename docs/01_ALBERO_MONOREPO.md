# Albero del monorepo — wid

Stato dell'albero alla data del 2026-11-16 (vedi anche `docs/00_CONTESTO_COMUNE.md` per lo
stack e `docs/GAP_REPORT_V16.md` per cosa è allineato/da fare). `app/` è un modulo
Android nativo legacy (pre-Flutter, dal progetto AntiTinder → wid): non fa parte
dell'architettura target a due app Flutter e andrebbe rimosso o archiviato con una ADR
dedicata se non più necessario.

```
Wid/                                  — root del monorepo (3 moduli: backend, consumer_app, merchant_app)
│
├── backend/                          — Django 5.2 + DRF, API REST sotto /api/v1/
│   ├── core/                         — progetto Django: settings, routing, infrastruttura trasversale
│   │   ├── settings.py               — configurazione (DB, Redis, Celery, MQTT, Stripe, CORS, JWT)
│   │   ├── settings_test.py          — settings per pytest (DB di test, DEBUG gestito)
│   │   ├── urls.py                   — monta /api/v1/ con tutti gli apps.*; prefisso unico per tutte le API
│   │   ├── asgi.py / wsgi.py         — entrypoint ASGI/WSGI
│   │   ├── celery.py                 — app Celery (+ Beat per i job periodici)
│   │   ├── tasks.py                  — task Celery: bolle scadute, sessioni inattive, archivi, wallet alert...
│   │   ├── events.py                 — logging eventi non bloccante, senza dati personali (GDPR)
│   │   ├── mqtt_client.py            — publisher verso Mosquitto (radar signal, chat, flash offer)
│   │   ├── mongodb.py                — client opzionale (MONGO_ENABLED=False di default)
│   │   └── admin.py                  — Django admin (numero telefono e dating prefs esclusi dalle liste)
│   │
│   ├── apps/                         — domini applicativi, ciascuno con models/views/urls/serializers
│   │   ├── users/                    — identità OTP, profilo, albero tag, radar mode/intent, block/report, GDPR delete
│   │   ├── radar/                    — UUID rotanti, posizione GPS volatile, handshake BLE, affinità, tap→match
│   │   ├── chat/                     — ChatSession (T2 connections), scoring, eventi E2EE, wipe, EncounterHistory (T17)
│   │   ├── wallet/                   — wallet prepagato merchant, depositi Stripe, webhook idempotente
│   │   ├── merchant/                 — profilo/tier merchant, lead aggregati, offerte lampo, coupon QR firmato
│   │   └── notifications/            — device token FCM/APNs, stato/topic MQTT da sottoscrivere
│   │
│   ├── mosquitto/                    — broker MQTT: config/, log/, data/ (dev/compose)
│   ├── manage.py                     — entrypoint Django CLI
│   ├── conftest.py / pytest.ini      — configurazione test (pytest + core/settings_test.py)
│   ├── requirements.txt              — dipendenze Python (Django 5.2 LTS, DRF 3.16, Pillow 11, psycopg3, stripe...)
│   ├── Dockerfile / docker-compose.yml — stack locale: postgres (+PostGIS), redis, mosquitto, django, celery, beat
│   ├── setup_mqtt_passwd.sh          — provisioning credenziali Mosquitto per lo sviluppo
│   └── .env.example                  — variabili richieste (SECRET_KEY, POSTGRES_*, QR_HMAC_SECRET, STRIPE_*...)
│
├── consumer_app/                     — Flutter — app consumer (radar, chat, profilo)
│   ├── lib/
│   │   ├── core/
│   │   │   ├── api/                  — api_client.dart (Dio + JWT), ble_service.dart (flutter_blue_plus)
│   │   │   ├── models/               — models.dart: DTO condivisi (Profile, Tag, ChatSession, ...)
│   │   │   ├── mqtt/                 — mqtt_service.dart: client MQTT verso Mosquitto
│   │   │   ├── router/               — app_router.dart (go_router)
│   │   │   ├── storage/              — secure_storage.dart (JWT) + SQLCipher per l'archivio chat locale
│   │   │   └── theme/                — wid_theme.dart (ThemeData) + design_tokens.g.dart (generato, vedi §4)
│   │   ├── features/
│   │   │   ├── auth/screens/         — otp_request_screen.dart, otp_verify_screen.dart
│   │   │   ├── radar/screens/        — radar_screen.dart (bolle, selettore intento, stati off/passive/active)
│   │   │   ├── chat/screens/         — chat_list_screen.dart, chat_screen.dart (testo/audio, sblocco progressivo)
│   │   │   └── profile/screens/      — profile_screen.dart (tag, bio, consenso dating prefs)
│   │   └── main.dart
│   ├── android/ , ios/               — shell native (applicationId/bundle id da aggiornare, vedi GAP_REPORT_V16)
│   └── pubspec.yaml                  — riverpod, go_router, flutter_blue_plus, mqtt_client, sqflite_sqlcipher, dio...
│
├── merchant_app/                     — Flutter — app merchant nativa (scanner QR, offerte, wallet)
│   ├── lib/
│   │   ├── core/                     — stessa struttura di consumer_app/lib/core (api, mqtt, router, storage, theme)
│   │   ├── features/
│   │   │   ├── auth/screens/
│   │   │   ├── dashboard/screens/    — dashboard_screen.dart (tier, lead aggregati)
│   │   │   ├── scanner/screens/      — scanner_screen.dart (QR wid://coupon/<token>, esiti green/orange/red)
│   │   │   ├── flash_offer/screens/  — flash_offer_screen.dart
│   │   │   ├── wallet/screens/       — wallet_screen.dart (saldo, alert, ricarica)
│   │   │   └── profile/screens/      — merchant_profile_screen.dart
│   │   └── main.dart
│   ├── android/ , ios/
│   └── pubspec.yaml
│
├── app/                              — ⚠️ legacy: shell Android nativa pre-Flutter (AntiTinder). Non nel target V16.
│   └── src/{main,debug,profile}/     — manifest, kotlin/, res/
│
├── docs/                             — documentazione di progetto
│   ├── 00_CONTESTO_COMUNE.md         — contesto prodotto, stack, costanti bloccate, vincoli (da incollare nei prompt IA)
│   ├── 01_ALBERO_MONOREPO.md         — questo file
│   ├── GAP_REPORT_V16.md             — stato di allineamento codice↔piano, debiti tecnici tracciati
│   ├── design-tokens.json            — fonte unica di palette/tipografia/spacing/motion V15 (§4)
│   ├── adr/                          — Architecture Decision Records (0000 template, 0001 riepilogo, 0002+ per decisione)
│   ├── openapi/                      — specifica OpenAPI 3.1 di /api/v1 (§3)
│   └── prompts/                      — prompt di contesto per ciascuna IA del flusso multi-agente (claude/gpt/grok/gemini/ollama)
│
├── .github/ISSUE_TEMPLATE/           — template "modulo" per issue GitHub
├── build.gradle.kts / settings.gradle.kts / gradle.properties  — build Gradle condiviso (modulo app/ legacy)
└── README.md
```

## Convenzioni di layout

- **Confini di dominio = confini di app Django** (`apps/users`, `apps/radar`, `apps/chat`,
  `apps/wallet`, `apps/merchant`, `apps/notifications`): ogni app ha i propri
  `models.py`/`views.py`/`urls.py`/`serializers.py`, montata sotto un unico prefisso
  `/api/v1/<app>/` in `core/urls.py`.
- **`core/` non è un'app di dominio**: contiene solo infrastruttura trasversale
  (settings, celery, mqtt, logging eventi). Non deve accumulare logica di business.
- **Le due app Flutter condividono la stessa struttura `lib/core/` + `lib/features/`**
  ma **non condividono un package comune**: oggi `wid_theme.dart`, `api_client.dart`,
  `mqtt_service.dart` sono duplicati tra `consumer_app` e `merchant_app`. Una futura
  estrazione in un package Dart condiviso (`packages/wid_core/`) richiede una ADR propria
  (impatto su CI, pubspec, versioning) e non è nello scope di questo documento.
- **Dati volatili (GPS, UUID rotanti) non hanno una cartella/modello dedicato in
  `apps/radar/models.py`**: vivono solo in `apps/radar/registry.py` sopra Redis, per
  design (ADR-0002).
