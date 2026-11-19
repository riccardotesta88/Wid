# ADR-0011 — Registrazione/accesso social: Google, Apple, Facebook

- **Data:** 2026-11-19
- **Stato:** accettata
- **Modulo:** M05 (estensione), apps/users
- **Autore:** founder (richiesta diretta in sessione) / IA: Claude (formalizzazione ADR)

## Contesto

ADR-0008 prevedeva solo OTP telefono + Sign in with Apple + Sign in with Google come
canali di identità. Il founder ha chiesto di estendere la registrazione/accesso
nell'app anche ad altri provider social oltre a Google e Apple (richiesta: "google e i
social"). Questo va oltre quanto previsto dal Piano V16.1 §M05, che cita solo Google e
Apple: serve quindi una decisione esplicita, qui formalizzata.

## Decisione

- Si aggiunge **Facebook Login** come terzo provider OAuth, oltre a Google e Apple.
- `User.phone_number` diventa **opzionale** (`null=True`, resta `unique=True`: Postgres
  ammette più NULL con un vincolo unique): un account creato via social non richiede un
  numero di telefono. Il numero resta obbligatorio solo per il canale OTP.
- Nuovo modello `apps.users.models.SocialAccount` (provider, provider_uid, email,
  utente): collega l'identità del provider all'utente wid. Un `(provider,
  provider_uid)` è unico — stesso account social non può creare due utenti wid.
- Verifica **sempre server-side** del token ricevuto dall'app, mai fiducia nel client:
  - **Google:** `id_token` verificato con `google-auth` contro
    `GOOGLE_OAUTH_CLIENT_ID`.
  - **Apple:** `identityToken` JWT verificato contro le chiavi pubbliche JWKS di Apple
    (`https://appleid.apple.com/auth/keys`), issuer/audience controllati.
  - **Facebook:** `access_token` verificato chiamando il Graph API
    (`GET /me`) con quel token; il campo `id` restituito è l'`provider_uid`.
- Nuovo endpoint unico `POST /api/v1/users/auth/social/` (`provider`, `token`) che
  restituisce gli stessi JWT di sessione di `otp/verify/` (nessun nuovo meccanismo di
  sessione: resta JWT come da ADR-0008).
- L'email eventualmente restituita dal provider si salva solo per identificare
  l'account (non obbligatoria, non esposta ad altri utenti né nelle liste admin, mai
  usata per dating preference/filtri).

## Alternative considerate

- **Solo Google + Apple (ambito originale del Piano)** — scartata: il founder ha
  chiesto esplicitamente "i social" oltre a Google, non solo i due già pianificati.
- **Un provider OAuth generico unico (es. Firebase Auth)** — scartata per ora: avrebbe
  semplificato il codice ma introdotto una dipendenza cloud aggiuntiva non prevista nel
  Piano; si preferisce la verifica diretta dei tre provider lato Django.

## Conseguenze

- **Codice:** `apps/users/services.py` guadagna `verify_google_id_token`,
  `verify_apple_id_token`, `verify_facebook_token`, `social_login`;
  `apps/users/serializers.py::SocialLoginSerializer` è l'unico altro punto che emette
  JWT oltre a `OTPVerifySerializer`.
- **Migrazione:** `phone_number` passa a nullable — nessun dato esistente è toccato
  (tutti gli utenti attuali hanno già un numero).
- **Segreti:** `GOOGLE_OAUTH_CLIENT_ID`, `FACEBOOK_APP_ID`, `FACEBOOK_APP_SECRET`,
  `APPLE_CLIENT_ID` (Services ID) vanno in `.env`, mai in git.
- **App Flutter:** `consumer_app` deve integrare gli SDK nativi (`google_sign_in`,
  `sign_in_with_apple`, `flutter_facebook_auth`) e inviare il token ottenuto
  all'endpoint `/users/auth/social/`.
