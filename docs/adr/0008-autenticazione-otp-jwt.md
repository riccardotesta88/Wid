# ADR-0008 — Autenticazione: identità via OTP/Apple/Google, JWT solo come sessione

- **Data:** 2026-11-16
- **Stato:** accettata
- **Modulo:** M05 (provider reali), apps/users
- **Autore:** founder (Piano V16, decisione del 16/11/2026) / IA: Claude (formalizzazione ADR)

## Contesto

wid non richiede un'email né una password: l'identità deve essere verificabile (per il
controllo età e per ridurre i profili falsi) con l'attrito minimo possibile
sull'onboarding. Serve inoltre un meccanismo di sessione standard per autorizzare le
chiamate API senza dover verificare l'OTP ad ogni richiesta.

## Decisione

- **L'identità** passa esclusivamente da uno di questi tre canali: **OTP via numero di
  telefono**, **Sign in with Apple**, **Sign in with Google**. Non esiste un endpoint di
  login con password: `User.objects.create_user()` imposta sempre una password
  **inutilizzabile** (`set_unusable_password()`) per gli utenti app.
- **JWT (SimpleJWT)** è usato **solo come token di sessione** dopo che l'identità è
  stata verificata — non è un meccanismo di autenticazione primaria.
  - `POST /users/auth/otp/request/` + `POST /users/auth/otp/verify/` restituiscono
    `access`/`refresh` dopo verifica OTP.
  - `POST /auth/token/refresh/` rinnova l'access token; `POST /auth/token/logout/`
    mette in blacklist il refresh token.
  - L'endpoint legacy di login con password (`/auth/token/`) è stato **rimosso**.
- **OTP:** generato con CSPRNG (`secrets`), salvato **solo come hash HMAC** (mai in
  chiaro), **massimo 5 tentativi**, rate limit per IP, e la risposta a
  `otp/request/` è **identica indipendentemente dal fatto che il numero sia già
  registrato** (anti-enumerazione).

## Alternative considerate

- **Email + password** — scartata: l'identità telefonica è più adatta a un prodotto
  di prossimità reale (riduce i profili multipli/falsi rispetto a un'email usa-e-getta)
  e riduce l'attrito di onboarding.
- **Sessione stateful (cookie + sessione server-side)** — pro: revoca istantanea;
  contro: più complesso da gestire su mobile multi-device rispetto a JWT con
  refresh/blacklist, che è già lo standard per le API DRF usate dalle app Flutter.
- **OTP via email invece di SMS** — scartata come canale primario: meno adatta a un
  contesto di incontro in presenza dove il numero di telefono è un segnale di identità
  più forte; resta eventualmente disponibile come fallback futuro, non deciso qui.

## Conseguenze

- **Codice:** `apps/users/serializers.py::OTPVerifySerializer.get_tokens()` è l'unico
  punto che emette JWT; nessuna vista esistente deve reintrodurre un endpoint di login
  con password.
- **Sicurezza:** l'invio SMS reale (`send_otp_sms()`) è oggi uno **stub** — è il lavoro
  tracciato come M05 nel GAP_REPORT_V16, prerequisito per il lancio pubblico.
- **GDPR/Admin:** il numero di telefono è escluso dalle liste admin e dai log; una
  futura cifratura a riposo del campo (M04b) non cambia questa ADR, solo
  l'implementazione dello storage.
