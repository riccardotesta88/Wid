# CLAUDE.md — wid
 
Istruzioni per Claude Code su questo repository. Fonte funzionale: **wid — Piano di Sviluppo V16.1** (16/11/2026, Drive › "wid — V16 Piano Riepilogativo"). Lo stato dettagliato del codice è in `docs/GAP_REPORT_V16.md`. Il porting manuale su VPS di staging (infrastruttura, hardening, HTTPS) è documentato in `docs/ops/VPS_DEPLOY_LOG.md`.
 
## Il prodotto in breve
 
wid ("what I do?") è un radar sociale di prossimità: GPS + Bluetooth Low Energy fanno incontrare persone compatibili fisicamente vicine.
- **Prima si incontra, poi si scopre la foto:** il profilo si sblocca progressivamente, la chat è effimera.
- **Loop B2B:** dopo il match l'app propone un'offerta di un locale partner. Il merchant paga una commissione solo sul riscatto, da un wallet prepagato.
- **Lancio:** città pilota Alba, Asti e Cuneo; lancio alla Douja d'Or di Asti nel settembre 2027.
- **Percorso finanziario:** C, cioè MVP ridotto con budget di circa €81k.
**Nome:** sempre minuscolo, `wid`, in codice, testi UI, log e commenti. Mai "Wid", "WID" o "AntiTinder" (era il vecchio nome).
 
## Struttura del repository
 
```
backend/        Django 5.2 LTS + DRF — API /api/v1/
  core/         settings.py, settings_test.py, urls.py, celery.py, tasks.py, mqtt_client.py, events.py, mongodb.py
  apps/users    utenti, OTP, profilo, tag a 3 livelli, blocchi, segnalazioni, reputazione
  apps/radar    UUID rotanti e GPS (solo Redis: registry.py), affinità, handshake, tap
  apps/chat     connessioni (T2), score e layer (scoring.py), storico incontri (T17), wipe
  apps/merchant profilo/tier, coupon, offerte lampo, QR firmato (services.py)
  apps/wallet   wallet prepagato, depositi Stripe, commissioni (services.py)
  apps/notifications  device token FCM/APNs
consumer_app/   Flutter 3.44 — app consumer (Riverpod, go_router, flutter_blue_plus, sqflite_sqlcipher, dio, mqtt_client)
merchant_app/   Flutter — app merchant nativa (scanner QR, offerte, wallet)
docs/           00_CONTESTO_COMUNE.md, prompts/<ia>.md, adr/, design-tokens.json, GAP_REPORT_V16.md
```
 
Ogni app Django segue lo schema `models.py` → `services.py` (logica di dominio, transazioni) → `views.py` (solo HTTP) → `urls.py`. **La logica va nei services, non nelle view.**
 
## Comandi
 
```bash
# Backend — sviluppo
cd backend
cp .env.example .env                       # compila SECRET_KEY, POSTGRES_PASSWORD, QR_HMAC_SECRET
docker compose up -d postgres redis mosquitto   # MongoDB solo con: --profile mongo
pip install -r requirements.txt            # Python 3.12
python manage.py migrate
python manage.py load_tags_draft           # tag di BOZZA, solo sviluppo
python manage.py runserver
 
# Test (core/settings_test.py: cache in memoria, MQTT spento; serve PostgreSQL + PostGIS)
cd backend && pytest                       # 53 test, devono restare tutti verdi
python manage.py makemigrations --check --dry-run
ruff check --select E,F,B --ignore E501,F405 --exclude migrations .
 
# App Flutter
cd consumer_app && flutter pub get && flutter analyze && flutter test
cd merchant_app && flutter pub get && flutter analyze
```
 
Prima di dichiarare finito un lavoro sul backend: `pytest` verde, nessuna migrazione mancante, `python manage.py check` pulito. Sulle app: `flutter analyze` senza errori.
 
## Costanti bloccate (ADR-0001)
 
Sono definite in `backend/core/settings.py`, nel blocco "COSTANTI DI DOMINIO". **Non vanno cambiate senza una nuova ADR in `docs/adr/`.** Nel codice non si scrivono numeri magici: si usa `settings.<COSTANTE>`.
 
| Ambito | Regola |
|---|---|
| Radar | BLE 30 m (15 m con reputazione 50–79) · wake-up GPS ~100 m · UUID ruotato ogni 15 min · timeout del tap 60 s, senza feedback di rifiuto · max 3 tap sullo stesso tag in 24 h, max 10 tap al minuto |
| Dati volatili | UUID e GPS **solo su Redis** (`apps/radar/registry.py`, TTL 15 e 10 min). **Mai su PostgreSQL.** Si cancellano subito quando il radar si spegne, con il wipe e con la cancellazione dell'account |
| Affinità ⚙️ | **Ibrida:** soglia su Jaccard puro ≥ 0,60 (default). I pesi delle macro (`TagMacro.ui_weight`) servono SOLO a ordinare i tag mostrati in UI |
| Pipeline di rilevamento | blocchi → stato dell'altro → stesso intento → preferenze dating → raggio per reputazione → affinità. I blocchi vanno verificati **sempre per primi** |
| Tag ⚙️ | da 3 a 8 per utente (default) · albero a 3 livelli TagMacro › TagCategory › Tag · 8 macro V15 |
| Chat | testo max 160 caratteri (vale per lo score da 10 caratteri) · audio max 20 s (vale da 3 s) · il server non salva mai i contenuti |
| Score ⚙️ | `min_BLE×1 + testi×2 + audio×3` (pesi di default) |
| Layer ⚙️ | L1 ≥ 0 · L2 ≥ 20 · L3 ≥ 60 · L4 ≥ 60 + consenso reciproco entro 24 h (soglie di default) |
| Sfocatura | sigma = `max(0, 24×(1−(score−20)/40))` |
| Sessione | rolling 24 h dall'ultimo evento · riapertura entro 48 h · archivio 7 gg · storico 90 gg dopo la chiusura · wipe totale = Kill-Signal MQTT + cancellazione |
| Reputazione | si parte da 100 · −5 segnalazione, −2 blocco, −3 rate limit, +1 a settimana pulita · sotto 80 monitorato, sotto 50 sospeso, sotto 20 revisione · 3 segnalazioni indipendenti in 24 h → sospensione. Sospensioni e revisioni **non si tolgono mai automaticamente** |
| Merchant | Bronze 18% / Silver 15% / Gold 12%; post-match −3 punti · geofence 50/100/200 m · offerte lampo 1/5/illimitate al giorno · wallet minimo €100/€100/€200 · per l'omaggio la commissione si calcola sul valore stimato |
| Coupon | 1 riscatto per utente e per merchant ogni 7 gg · QR firmato `wid://coupon/<token>`, generato solo su richiesta e nel geofence · esiti **green** valido, **orange** già usato, **red** non valido |
| Wallet | alert sotto €15 · a €0 il locale è nascosto e i coupon sospesi · webhook Stripe idempotente |
| Età | 18+: dichiarazione (`age_confirmed`) + data di nascita. Senza, il radar non si accende |

⚙️ = **non più fisso in `settings.py`**: da ADR-0010 (16/11/2026 → 19/11/2026) questi valori sono modificabili a runtime dal back-office (`apps.radar.models.MatchingConfig`, pagina "Algoritmo matching", solo ruolo superadmin, motivazione obbligatoria e log in `AdminAuditLog`). Tutte le altre costanti in questa tabella restano bloccate come da ADR-0001.
 
## Regole non negoziabili
 
### Privacy e GDPR (Italia/UE)
- **Mai dati personali nei log:** niente numeri di telefono, payload MQTT, OTP in produzione o coordinate. Per identificare un utente bastano i primi 8 caratteri dell'UUID.
- **Genere e "cerco"** sono dati da cui si può dedurre l'orientamento sessuale (art. 9 GDPR):
  - sono facoltativi, si salvano solo con `dating_prefs_consent_at` e solo con intento Dating;
  - la revoca li cancella subito;
  - il filtro si applica solo se entrambi gli utenti hanno dato il consenso;
  - non vanno mai esposti agli altri utenti né nelle liste admin.
- **Cosa si vede dell'altro dopo il match:** L1 il nickname, L2 bio e foto, L3 l'età. Non esporre altro.
- **Statistiche per i merchant:** solo aggregate, con k-anonimato ≥ 5.
- **Cancellazione account (art. 17):** rimuove anche le chiavi Redis e la foto.
### Sicurezza
- I segreti arrivano solo dalle variabili d'ambiente. **Mai committare** `.env`, `*.jks`, `key.properties`, `local.properties`.
- L'identità passa da **OTP telefono oppure da Sign-In Google / Apple / Facebook** (ADR-0011, verifica sempre server-side del token). Non esiste login con password: gli utenti app hanno la password inutilizzabile. Un account social non richiede un numero di telefono (`phone_number` è opzionale).
- Le operazioni sul denaro vanno in `transaction.atomic` con `select_for_update` su wallet e coupon.
- La notifica MQTT dei cambi di stato parte con `transaction.on_commit`.
### Codice
- Codice e nomi in inglese; commenti, docstring e testi UI in italiano.
- Type hints in Python, null safety in Dart.
- Ogni regola di dominio nuova ha i suoi test in `apps/<app>/tests/`; fixture comuni in `backend/conftest.py`.
- Test e altri codici senza Redis/MQTT reali: si usano `settings_test` (LocMemCache, `MQTT_ENABLED=False`) e la cache Django.
- Brand nelle app: `lib/core/theme/wid_theme.dart` (WidColors + WidTheme). Font Nunito / Nunito Sans. Mai colori scritti a mano nei widget: si usano `WidColors`.
- Copy degli stati app vincolanti (Piano §1), ad esempio: "Il radar è spento. Accendilo quando sei pronto." · "Fatto. Come se non fosse mai successo."
## Stato attuale (16/11/2026)
 
**Fatto**
- Rebranding in wid; settings e OTP messi in sicurezza; Django 5.2.
- Modelli V16 con migrazioni: utenti, radar, chat, merchant, wallet.
- Celery: task registrati e schedulati.
- Tema V15 nelle due app; scanner merchant con QR firmato.
- **M21 / M20 (W1+W2 minimo)** — `apps/merchant_portal` e `apps/backoffice`: Django templates + HTMX, OTP+sessione per il portale merchant (ruoli owner/cashier via `MerchantStaff`), 2FA TOTP obbligatoria + `AdminAuditLog` per il back-office, richieste GDPR con scadenza 30 gg, Django admin spostato su `settings.ADMIN_URL_PATH` e riservato ai superuser. Le view chiamano gli stessi services delle API. Manca ancora: rifinitura UI (W3), ricarica Stripe dal portale (dipende da M12b), self-hosting di HTMX al posto del CDN.
- **ADR-0010** — pagina back-office "Algoritmo matching" (`apps.radar.models.MatchingConfig`): soglia Jaccard, tag min/max, pesi score, soglie layer ora configurabili a runtime da superadmin, con motivazione obbligatoria e `AdminAuditLog`. Vedi nota ⚙️ nella tabella "Costanti bloccate" sopra.
- **Back-office**: reportistica utilizzo anonimizzata (k-anonimato ≥5), sezione help con presentazione scaricabile, gestione utenze amministrative/staff, gestione anagrafica merchant (creazione manuale + auto-registrazione nel portale).
- **ADR-0011** — registrazione/accesso social: oltre a OTP, `apps.users.services.social_login()` verifica server-side Google (`google-auth`), Apple (JWKS) e Facebook (Graph API) tramite `POST /api/v1/users/auth/social/`; `User.phone_number` è ora opzionale. `google_sign_in` e `sign_in_with_apple` sono integrati nelle schermate di login di `consumer_app` e `merchant_app` (`core/auth/social_auth_service.dart`); mancano ancora le credenziali reali (`GOOGLE_OAUTH_CLIENT_ID`, `APPLE_CLIENT_ID`) e, lato iOS, il progetto Xcode (vedi M22) e la capability "Sign In with Apple". Facebook non ha ancora un package Flutter integrato.
- Build Android (debug, non firmate): entrambe le app compilano; APK scaricabili dalla homepage per test su dispositivo.
**Da fare**, in ordine di priorità. Per ogni modulo c'è un prompt in `docs/prompts/`.
1. **M09/M11** — adeguare `consumer_app` alle nuove API: tabella in `docs/GAP_REPORT_V16.md` §3.1 (nickname, radar_mode, intento, tag.macro, connection_score/unlock_level/blur_sigma, `/event/`, `/layer4-consent/`, `/close/`, `/chat/encounters/`, `qr_payload`).
2. **M13** — `merchant_app`: profilo e tier, offerte %/€/omaggio con HTTP 429, wallet `low_balance` / `is_active`.
3. **M10** — chat E2EE client→client e token MQTT temporanei. Il relay `/chat/.../send/` è **transitorio**: il testo passa dal server in chiaro.
4. **M07** — push silenziosa GPS per la modalità Passiva iOS (l'endpoint `/radar/position/` è già pronto) e push delle offerte lampo con target.
5. **M05** — provider SMS reale (`send_otp_sms` è uno stub); credenziali reali Google/Apple e package Flutter per Facebook (`flutter_facebook_auth`) — `google_sign_in`/`sign_in_with_apple` sono già integrati in entrambe le app (vedi ADR-0011 sopra).
6. **M12b** — Stripe Connect Express. **M04b** — cifratura a riposo; tabelle T10, T12–T16, T18 (fuori dal Percorso C).
7. **M03** — CI GitHub Actions, Terraform AWS UE, secret manager.
8. **M21 / M20 (W3)** — rifinitura del back-office e del portale merchant (vedi sotto).
9. **M22** — build firmate e pubblicazione Android/iOS (vedi sotto).
**Problemi noti**
- Package id ancora `com.antitinder.*` (decisione aperta D7).
- Cartelle Android duplicate (`build.gradle` e `build.gradle.kts`): tenere solo il `.kts`.
- Progetto Android isolato nella radice del repo.
- L'app merchant ascolta topic MQTT che il backend non pubblica.
- Le foto vengono sfocate dal client.
**Fuori perimetro MVP (Percorso C):** post-match, tag CPC, Boost, iBeacon, integrazione POS (C4).
 
## Webapp di gestione (da realizzare: M20, M21)
 
Due interfacce web servite dallo stesso backend. Specifica completa nel Piano V16.1 §16.
 
- **Stack:** Django templates + HTMX. Niente SPA. CSS dai token in `docs/design-tokens.json`: variante Orange per i merchant, Light per il back-office.
- **Nuove app:**
  - `apps/merchant_portal` → `wid.app/merchant`;
  - `apps/backoffice` → sottodominio dedicato (proposta `ops.wid.app`, D12).
  - Django admin su un percorso non standard, solo per i superuser.
- **Regola d'oro:** le view web chiamano gli **stessi services** delle API (`apps/*/services.py`). Nessuna regola di business duplicata nei template o nelle view.
- **Portale merchant:**
  - accesso: OTP del titolare + sessione web (cookie Secure/HttpOnly/SameSite=Lax, CSRF);
  - ruoli: `owner` (tutto) e `cashier` (solo QR e offerte lampo), gestiti dal nuovo modello `MerchantStaff`;
  - funzioni: onboarding guidato, cruscotto, offerte lampo, wallet e ricarica Stripe, collaboratori;
  - validazione QR anche da browser, con gli stessi esiti green/orange/red. L'app nativa resta lo strumento principale alla cassa.
- **Back-office:**
  - accesso: account staff con 2FA TOTP obbligatoria;
  - ruoli: superadmin, moderatore, account manager, amministrazione, supporto GDPR;
  - **ogni azione** va registrata nel modello `AdminAuditLog`;
  - funzioni: moderazione (motivazione obbligatoria, DSA), approvazione merchant, tier e promozione 0%, rimborsi, gestione dei tag, richieste GDPR con scadenza a 30 giorni.
- **Privacy nel back-office:**
  - telefono sempre mascherato;
  - genere e "cerco" mai visibili;
  - KPI solo aggregati;
  - le costanti bloccate sono in sola lettura.
- **Fasi:** W1 back-office minimo e W2 portale merchant minimo entro il Mese 4–5 (servono per l'onboarding manuale dei primi locali); W3 completamento nei Mesi 5–6.
## Build e pubblicazione delle app (M22)
 
**Prerequisiti**
- Flutter 3.44.1.
- Android: Android Studio, SDK, JDK 17.
- iOS: Mac con Xcode 26 o successivo e CocoaPods.
- File Firebase per ambiente (`google-services.json`, `GoogleService-Info.plist`), mai in git.
**Da sistemare prima della prima build**
1. **Indirizzi fissi a localhost** in `lib/core/api/api_client.dart` e `lib/core/mqtt/mqtt_service.dart` di entrambe le app. Leggerli con `String.fromEnvironment('API_BASE_URL')` / `MQTT_HOST` e passarli con `--dart-define`.
2. **Progetti iOS incompleti** (manca il progetto Xcode): `flutter create --platforms=ios --org <dominio> .` dentro ogni app, poi ripristinare l'`Info.plist` esistente con permessi e background modes.
3. **Gradle duplicato:** eliminare `android/app/build.gradle`, tenere solo `build.gradle.kts`.
4. Package id definitivi (D7), nuovo keystore (D8), `targetSdk` almeno 36, font Nunito e icone.
**Comandi**
 
```bash
# Android (keystore una sola volta, fuori dal repository)
keytool -genkey -v -keystore ~/wid-upload.jks -keyalg RSA -keysize 2048 -validity 10000 -alias wid-upload
# android/key.properties (mai in git): storePassword, keyPassword, keyAlias, storeFile
flutter build appbundle --release --obfuscate --split-debug-info=build/symbols \
  --dart-define=API_BASE_URL=https://api.wid.app/api/v1 --dart-define=MQTT_HOST=mqtt.wid.app
flutter build apk --release ...stessi parametri...     # solo per prove manuali
 
# iOS (sul Mac)
cd ios && pod install && cd ..
# Xcode → Runner.xcworkspace → Signing & Capabilities: Team, Bundle ID,
#   Push Notifications, Background Modes (Bluetooth central/peripheral, Remote notifications)
flutter build ipa --release --obfuscate --split-debug-info=build/symbols \
  --dart-define=API_BASE_URL=https://api.wid.app/api/v1 --dart-define=MQTT_HOST=mqtt.wid.app
```
 
**Regole**
- Il numero di build dopo il `+` in `pubspec.yaml` deve crescere a ogni caricamento.
- Conserva `build/symbols` di ogni versione: senza, i crash delle build offuscate non si leggono.
- iOS richiede il Privacy Manifest (`PrivacyInfo.xcprivacy`), coerente con le etichette privacy dello store.
**Vincoli degli store** (verificati il 16/11/2026)
- **Google Play:** target API 36 obbligatorio dal 31/8/2026.
- **Google Play, account personale recente:** test chiuso con almeno 12 tester per 14 giorni prima della produzione (D11).
- **App Store:** build con Xcode 26 e SDK iOS 26 obbligatorie dal 28/4/2026.
**CI:** GitHub Actions per Android e test, runner macOS (GitHub Actions o Codemagic) per iOS. Chiavi di firma come segreti cifrati, upload su test interno Play e TestFlight a ogni tag di versione.
 
## Sviluppo multi-IA
 
Lo sviluppo è diviso tra le IA secondo la matrice in `docs/prompts/`:
- **Claude:** architettura, Flutter consumer, backend core, revisione di integrazione.
- **ChatGPT:** merchant, wallet, test, bozze legali.
- **Grok:** algoritmi, MQTT, audit di sicurezza.
- **Gemini:** cloud, CI/CD, stress test, build mobile (M22).
- **Ollama:** in locale, per i dati personali reali.
Quando lavori su un modulo:
- Parti da `docs/00_CONTESTO_COMUNE.md` e dalla sezione del modulo nel file prompt.
- Lavora su un branch `feature/Mxx-nome`; template issue in `.github/ISSUE_TEMPLATE/modulo.md`.
- Una decisione nuova o una modifica a una costante → ADR in `docs/adr/` e aggiornamento di questo file.
- Dati personali reali (interviste, utenti beta, log) **non vanno mai** in prompt verso IA in cloud.
## Decisioni aperte (non inventare: chiedi al founder)
 
| ID | Decisione |
|---|---|
| D1 | Date Douja d'Or 2027 e Fiera del Tartufo 2027 |
| D2 | Conferma del Percorso C |
| D3 | Regione AWS (eu-south-1 o eu-west-1) |
| D4 | Verifica età più robusta della checkbox |
| D5 | Ricalcolo del budget con lo sviluppo assistito da IA |
| D7 | Package id definitivi |
| D8 | Rotazione del keystore Android |
| D9 | Lista definitiva dei tag: quella in `apps/users/fixtures/tags_bozza.json` è solo una bozza |
| D10 | Pagamento ricorrente dei tier Silver/Gold |
| D11 | Account Google Play personale o organizzazione |
| D12 | Indirizzi della webapp |
 
Se un requisito non è coperto da questo file, dal Piano V16.1 o da un'ADR: **fermati e chiedi**, non assumere.
 