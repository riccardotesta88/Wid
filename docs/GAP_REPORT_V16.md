# wid — Allineamento del codice al Piano V16

**Data:** 16/11/2026 · **Riferimento:** wid — Piano di Sviluppo V16 · **Perimetro:** Mese 0 + backend core

---

## 1. Stato in sintesi

| Area | Stato |
|---|---|
| Rebranding AntiTinder → wid (backend, testi app, label Android/iOS, topic MQTT) | ✅ Fatto |
| Sicurezza impostazioni, OTP, log, webhook | ✅ Fatto |
| Dipendenze: Django 5.0 (fuori supporto) → 5.2 LTS, DRF 3.16, Pillow 11 | ✅ Fatto |
| Backend core allineato alla V16 + migrazioni iniziali + 53 test (tutti verdi) | ✅ Fatto |
| Tema V15 su entrambe le app Flutter | ✅ Fatto (non compilato qui) |
| Scanner QR merchant con QR firmato ed esiti verde/arancio/rosso | ✅ Fatto (non compilato qui) |
| App Flutter adeguate alle nuove API | ⏳ Da fare: M09, M11, M13 (sezione 3) |
| Push GPS Passiva iOS, E2EE chat, Stripe Connect, post-match, badge | ⏳ Da fare: sezione 4 |

**Test eseguiti:** `pytest` su PostgreSQL 16 + PostGIS 3.4 → **53 passed**. `manage.py check` → nessun problema, anche con DEBUG=False.

**Non verificato in questa sessione:**
- **Flutter:** l'SDK non era disponibile. Lancia `flutter analyze` e `flutter run` su entrambe le app; il progetto usa Flutter 3.44.1.
- **Docker:** non ho eseguito lo stack con Docker Compose.

---

## 2. Cosa è cambiato nel backend

### 2.1 Sicurezza (urgente)

**Fuori dal repository**
- `upload-keystore.jks` e `key.properties` erano presenti nello zip ricevuto. Non sono tracciati da git e non sono inclusi nello zip consegnato.
- Se lo zip originale è stato condiviso con altri, valuta di generare un nuovo keystore. L'app non è ancora pubblicata, quindi il costo è basso.

**Impostazioni**
- `SECRET_KEY` è obbligatoria con DEBUG=False (prima c'era un default noto).
- `ALLOWED_HOSTS` non è più `*`.

**OTP**
- Generato con CSPRNG (`secrets`), salvato solo come hash HMAC.
- Massimo 5 tentativi, rate limit per IP, risposta che non rivela se il numero è registrato.
- Il codice compare nel log solo con DEBUG=True e senza il numero completo.

**Login**
- Rimosso l'endpoint di login con password (`/auth/token/`): l'identità passa solo da OTP.
- Gli utenti app hanno la password inutilizzabile.

**Pagamenti**
- Webhook Stripe idempotente: lo stesso PaymentIntent non accredita due volte (vincolo unique).
- Validazione dei coupon atomica: lock su coupon e wallet, nessun doppio addebito con scansioni concorrenti.

**Log e GDPR**
- Mosquitto e il client MQTT non registrano più i payload.
- Admin: numero di telefono e preferenze dating esclusi dalle liste.

### 2.2 Bug corretti

**Logica**
- **Auto-match con un doppio tap:** lo stesso utente che toccava due volte apriva la chat da solo. Ora serve il tap dell'altro.
- **Reputazione:** una sospensione per segnalazioni veniva annullata dal blocco successivo. Ora sospensioni e revisioni si tolgono solo manualmente.

**Configurazione**
- **docker-compose:** Django riceveva `DATABASE_URL`, che i settings ignorano, e si collegava a localhost. Ora usa le variabili `POSTGRES_*`.
- **Celery:** i task in `core/tasks.py` non venivano registrati perché `core` non è una app installata. Ora sono registrati e ci sono i servizi worker e beat.

**Codice morto**
- Rimossi `serializers.py` inutilizzati (radar, chat, merchant, wallet) che importavano modelli non più esistenti.

### 2.3 Modelli e regole V16

**Utenti** (`apps/users`)
- Albero dei tag a 3 livelli: TagMacro → TagCategory → Tag.
  - Le 8 macro V15 sono caricate via migrazione, con colori e pesi.
  - `manage.py load_tags_draft` carica 45 tag di BOZZA solo per sviluppo: la lista definitiva la decide il founder.
- Profilo:
  - nickname; bio di 160 caratteri; da 3 a 8 tag;
  - intento dating/friends/networking; modalità radar off/passive/active;
  - reputazione e ban_status; badge Fondatore.
- Età: dichiarazione 18+ (`age_confirmed`) con verifica della data di nascita. Senza dichiarazione il radar non si accende.
- **Genere e "cerco"** (decisione del 16/11):
  - facoltativi, si salvano solo con consenso esplicito (`dating_prefs_consent`, art. 9.2.a GDPR);
  - la revoca li cancella subito;
  - il filtro si applica solo se entrambi gli utenti hanno dato il consenso;
  - da inserire nella DPIA.
- Minority Report:
  - Block, Report, ReputationEvent con delta e soglie V16;
  - 3 segnalazioni indipendenti in 24 ore portano alla sospensione automatica;
  - la segnalazione implica anche il blocco; il blocco chiude in silenzio le connessioni attive;
  - con reputazione sotto 80 il raggio radar scende a 15 m.

**Radar** (`apps/radar`)
- UUID rotanti e posizioni GPS **solo su Redis** (cache Django), con TTL di 15 e 10 minuti. Il modello `RotatingUUID` su PostgreSQL è stato eliminato.
- Spegnere il radar o cancellare l'account cancella subito UUID e posizione.
- Pipeline di rilevamento: blocchi → stato dell'altro → stesso intento → preferenze dating → raggio per reputazione → Jaccard puro ≥ 0,60.
- Affinità **ibrida**: i pesi delle macro ordinano solo la nuvola dei tag.
- Tap:
  - la bolla scade dopo 60 secondi senza feedback di rifiuto;
  - massimo 3 tap sullo stesso tag in 24 ore (oltre: −3 di reputazione) e 10 tap al minuto.
- Nuovo endpoint `POST /radar/position/` per il wake-up GPS della modalità Passiva (job M07 da fare).

**Chat** (`apps/chat`)
- `ChatSession` corrisponde alla tabella T2 `connections`.
- Score = min_BLE×1 + testi validi×2 + audio validi×3. Un testo vale da 10 caratteri, un audio tra 3 e 20 secondi.
- Layer: L1 ≥ 0, L2 ≥ 20, L3 ≥ 60, L4 ≥ 60 + consenso reciproco entro 24 ore. Sfocatura con la formula V16.
- Cosa si vede dell'altro: L1 il nickname, L2 bio e foto (con sigma), L3 l'età.
- Testo massimo 160 caratteri.
- Nuovo endpoint `/event/` per i client E2EE: il server riceve solo lunghezza o durata, mai il contenuto.
- Sessione:
  - scadenza rolling 24 ore e riapertura possibile entro 48 ore;
  - alla chiusura, archivio di 7 giorni e poi chiusura definitiva.
- Wipe totale: Kill-Signal MQTT dopo il commit e cancellazione dello storico.
- Storico incontri (T17): creato quando entrambi hanno scritto. I metadati restano 90 giorni dopo la chiusura. Nessun pulsante "ricontatta".

**Merchant e wallet** (`apps/merchant`, `apps/wallet`)
- Tier Bronze/Silver/Gold:
  - commissioni 18/15/12% e post-match 15/12/9%;
  - geofence 50/100/200 m;
  - offerte lampo 1/5/illimitate al giorno;
  - wallet minimo €100/€100/€200.
- Coupon: categoria standard/flash/post_match; offerta %/€ fisso/omaggio. Per l'omaggio la commissione si calcola sul valore stimato.
- QR **firmato** (`wid://coupon/<token>`) e generato solo su richiesta, nel geofence, se il locale è attivo.
- Limite di 1 coupon riscattato per utente e per merchant ogni 7 giorni.
- Esiti di validazione: **green** valido, **orange** già usato negli ultimi 7 giorni, **red** non valido.
- Wallet: alert sotto €15; a €0 il locale è nascosto e i coupon sospesi.
- `zero_commission_until` per la commissione 0% durante le sagre.
- Lead del merchant: conteggio anonimo dalle posizioni Redis nel geofence. Sotto 5 persone non mostra il dettaglio per interesse.

**Infrastruttura**
- MongoDB opzionale (`MONGO_ENABLED=False`, profilo compose `mongo`), come da V16.
- Nuovo `core/events.py`: log non bloccante e senza dati personali.
- Job Celery per: bolle scadute, sessioni inattive, archivi, coupon, offerte lampo, alert wallet, bonus "settimana pulita".

---

## 3. App Flutter: adeguamenti richiesti alle nuove API

### 3.1 App consumer — API cambiate (moduli M09/M11, Claude)

| Prima | Ora | Dove |
|---|---|---|
| `profile.display_name` | `profile.nickname` | models.dart, profilo, chat |
| `profile.photo_blur_level` | rimosso: il blur è per connessione | models.dart |
| `profile.radar_active` (toggle) | `radar_mode` off/passive/active con `POST /users/radar/mode/`; il toggle resta compatibile | radar_screen |
| — | `intent_mode` con `POST /users/intent/` (selettore 🔥/🤝/💼) | radar_screen (nuovo) |
| — | `age_confirmed`, `birth_date` obbligatori per il radar | onboarding (nuovo) |
| — | `dating_prefs_consent` prima di genere/"cerco" | profilo |
| `tag.category` (9 valori) | `tag.macro` (8 slug V15), `color_hex`, `macro_name` | selezione tag, bolle |
| chat: `blur_level`, `chars_sent`, `ble_copresence_minutes` | `connection_score`, `unlock_level`, `blur_sigma`, `proximity_minutes` | chat_screen |
| `other_user.display_name`, `photo_available` | `other_user.nickname`, `bio` (L2), `age` (L3), `photo_url` (L2) | chat_screen |
| messaggio max 1000 caratteri | max 160 caratteri | chat_screen |
| — | `POST .../event/` (audio), `.../layer4-consent/`, `.../close/`, `GET /chat/encounters/` | chat, storico (nuovo) |
| `handshake` invia `my_uuid` | non serve più (ignorato) | api_client |
| coupon: `discount_percentage` | `offer_type`, `offer_value`, `qr_payload` | coupon |
| — | `POST /radar/position/` (solo con radar acceso) | radar/GPS |

**Problemi trovati nell'app consumer:**
- **Chat:** passa dal server in chiaro. Va passata a E2EE con `/event/` (modulo M10).
- **MQTT:** utente e password sono scritti nel codice di `mqtt_service.dart`. Vanno sostituiti con token temporanei emessi dal backend (M10).
- **Android:** cartella duplicata (`android/app/build.gradle` e `build.gradle.kts`, con applicationId diversi). Va tenuto solo il `.kts`.
- **Identificativi app:** sono ancora `com.antitinder.*`. Vanno cambiati prima della prima pubblicazione: proposta `app.wid.consumer` / `app.wid.merchant`, da confermare.
- **Font:** Nunito e Nunito Sans vanno aggiunti agli asset (licenza OFL).

### 3.2 App merchant (M13, ChatGPT)
- ✅ Scanner: QR `wid://coupon/<token>`, invio di `qr_payload`, esiti green/orange/red, tolta la commissione fissa al 15%.
- ⏳ Profilo e dashboard: mostrare tier, `commission_rate` e `geofence_radius_meters` (oggi il default nell'app è 500 m).
- ⏳ Offerte lampo: `offer_type`/`offer_value`/`offer_estimated_value`, gestione dell'HTTP 429 per il limite giornaliero.
- ⏳ Wallet: `low_balance` e `is_active` (`is_blocked` resta per compatibilità).
- ⏳ MQTT: l'app ascolta `merchant/{id}/coupon/validated`, `wallet/low`, `flash/ack`, che il backend non pubblica.

---

## 4. Lavoro rimanente, per IA (matrice V16)

| ID | Modulo | IA | Validatore | Note |
|---|---|---|---|---|
| M03 | CI GitHub Actions, Terraform AWS UE, secret manager | Gemini | Claude | Il compose di sviluppo è sistemato; la produzione no |
| M05 | Provider SMS reale, Apple/Google Sign-In | Claude | Grok | `send_otp_sms()` è uno stub |
| M04b | Cifratura a riposo di telefono, foto, device_fingerprint; tabelle T12–T16 e T18 | Claude | Gemini | CPC, Boost, referral, achievement, post-match: esclusi dal Percorso C ma da prevedere |
| M07 | Job push silenziosa GPS (Passiva iOS), FCM, push offerte lampo con target | Gemini | Claude | Endpoint posizione già pronto |
| M09 | App consumer: onboarding 3 step, selettore intento, 3 stati radar, bolle colorate | Claude | ChatGPT | Sezione 3.1 |
| M10 | Mosquitto TLS + token temporanei + ACL, protocollo E2EE, Kill-Signal | Grok | Claude | Rimuovere il relay in chiaro `/send/` |
| M11 | Chat Flutter testo/audio, SQLCipher con chiave in RAM, storico, unblur | Claude | Grok | Blur lato server delle foto ancora da fare |
| M12b | Stripe Connect Express (account per merchant) | ChatGPT | Grok | Oggi c'è un PaymentIntent sull'account piattaforma |
| M13 | App merchant: profilo, tier, offerte, wallet | ChatGPT | Claude | Sezione 3.2 |
| M15 | Audit di sicurezza + stress test con 10.000 connessioni | Grok + Gemini | Claude | Prima del pentest |
| M16 | Informativa, consensi (GPS/BLE/push/art. 9), DPIA | ChatGPT → legale | Claude | Includere preferenze dating e geolocalizzazione |

---

## 5. Come avviare

```bash
cd backend
cp .env.example .env            # compila SECRET_KEY, POSTGRES_PASSWORD, QR_HMAC_SECRET
docker compose up -d postgres redis mosquitto
pip install -r requirements.txt
python manage.py migrate
python manage.py load_tags_draft    # solo sviluppo
pytest                              # usa core/settings_test.py
```
