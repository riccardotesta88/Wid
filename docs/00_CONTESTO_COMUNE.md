# CONTESTO PROGETTO wid — incollare all'inizio di ogni prompt

**Prodotto:** wid, un radar sociale di prossimità (GPS + BLE). Il nome si scrive sempre minuscolo. Lingua dell'app: italiano. Stato di riferimento normativo: Italia/UE.

## Struttura del repository

```
backend/        Django 5.2 (core/ settings, urls, celery, mqtt; apps/ users, radar, chat, merchant, wallet, notifications)
consumer_app/   Flutter — app consumer (Riverpod, go_router, flutter_blue_plus, sqflite_sqlcipher, mqtt_client)
merchant_app/   Flutter — app merchant nativa (scanner QR, offerte lampo, wallet)
docs/           contesto, prompt per le IA, ADR, design tokens, GAP_REPORT_V16.md
```

Riferimenti: [albero completo del monorepo](01_ALBERO_MONOREPO.md) ·
[indice ADR](adr/README.md) · [OpenAPI 3.1 di /api/v1](openapi/v1.yaml) ·
[generatore Dart dei design tokens](../tools/design_tokens/generate_tokens.dart).

## Stack

- **Mobile:** Flutter/Dart, Riverpod 2.x, go_router, SQLCipher, mqtt_client, FCM/APNs, geolocator, lucide_flutter.
- **Backend:** Python 3.12, Django 5.x + DRF, PostgreSQL + PostGIS (psycopg3), Redis, Celery 5 + Beat, Eclipse Mosquitto, Stripe Connect Express. Tutte le API hanno il prefisso `/api/v1/`.
- **Autenticazione:** l'identità passa da OTP telefono / Apple / Google. JWT (SimpleJWT) serve solo come token di sessione.
- **Cloud:** AWS UE + GCP Firebase. Tutti i dati restano in UE.

## Costanti bloccate (non modificarle senza una ADR)

**Prossimità e posizione**
- BLE: raggio 30 m. Wake-up GPS: circa 100 m.
- Gli UUID ruotano ogni 15 minuti (TTL su Redis), con sincronizzazione NTP.
- Il GPS vive solo su Redis con TTL di 10 minuti e non viene mai salvato su PostgreSQL.

**Affinità e sblocco**
- Affinità = Jaccard puro, soglia 0,60. I pesi per categoria servono SOLO a ordinare i tag mostrati nell'interfaccia.
- Filtro sull'intento ESCLUSIVO (dating, friends o networking). I blocchi si verificano PRIMA di ogni rilevamento.
- Score = min_BLE×1 + msg×2 + audio×3. Un messaggio vale se ha almeno 10 caratteri, un audio se dura almeno 3 secondi.
- Layer foto: L1 ≥ 0, L2 ≥ 20, L3 ≥ 60, L4 ≥ 60 + consenso reciproco.
- Sfocatura: sigma = max(0, 24×(1−(score−20)/40)), animazione di 800 ms.

**Chat e sessioni**
- Messaggi di testo fino a 160 caratteri, audio fino a 20 secondi.
- La sessione scade 24 ore dopo l'ultimo evento (rolling), con riapertura possibile entro 48 ore.
- L'archivio locale è cifrato e dura 7 giorni. Il wipe totale avviene con un Kill-Signal MQTT.

**Limiti e reputazione**
- Rate limit: 10 tap al minuto, 3 tap sullo stesso tag ogni 24 ore.
- Reputazione: si parte da 100. Sotto 80 il radar scende a 15 m, sotto 50 l'account è sospeso, sotto 20 va in revisione manuale.

**Merchant**
- Commissioni standard: Bronze 18%, Silver 15%, Gold 12%. Sul post-match: −3 punti.
- Ogni utente può usare 1 coupon per merchant ogni 7 giorni. Il QR post-match ha un TTL di 48 ore.

## Vincoli

- GDPR: nessun dato personale nei log. I segreti si leggono solo da variabili d'ambiente.
- I test sono obbligatori. Type hints in Python, null safety in Dart.
- Il codice si scrive in inglese, i commenti e i testi dell'interfaccia in italiano.

## Output richiesto

- File completi, ciascuno con il suo percorso.
- Test.
- Istruzioni di esecuzione.
- Elenco delle assunzioni fatte.

Se un requisito è ambiguo, FERMATI e fai domande invece di inventare.
