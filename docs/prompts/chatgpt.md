# Prompt — ChatGPT (merchant, wallet, coupon, test, documenti)

> Anteporre sempre `docs/00_CONTESTO_COMUNE.md`.

## M12 · Coupon, QR e wallet (Mese 4) — validatore: Grok
Agisci come Backend Engineer Django/Stripe. Implementa:

**Coupon e QR**
- Modelli e API dei coupon: standard, flash, post_match. Tipi di offerta: %, € fisso, omaggio.
- QR firmato con HMAC, monouso; TTL di 48 ore per i post-match.
- Validazione con esito verde (valido), arancio (già usato nei 7 giorni) o rosso (non valido).

**Commissioni e wallet**
- Il merchant inserisce l'importo dello scontrino; la commissione del tier si detrae in modo atomico (`transaction.atomic` + `select_for_update`).
- Ricarica del wallet con Stripe Connect Express, con webhook idempotenti.
- Alert sotto €15. A €0: locale nascosto e coupon sospesi.
- Limite di 1 coupon per utente e per merchant ogni 7 giorni.

Accettazione: test su doppia scansione concorrente, saldo insufficiente e webhook duplicato.

## M13 · App merchant nativa (Mese 4) — validatore: Claude
Decisione del 16/11/2026: si mantiene l'app merchant Flutter già esistente (`merchant_app/`) al posto della webapp.
Aggiornala alle API V16:
1. Profilo: tier, commission_rate, geofence per tier, post_match_opt_in.
2. Offerte lampo: offer_type percentage/fixed/gift, valore stimato per l'omaggio, limite giornaliero per tier (HTTP 429).
3. Wallet: low_balance (sotto €15), is_active (a €0 il locale è nascosto).
4. Rimuovi le sottoscrizioni MQTT che il backend non pubblica (coupon/validated, wallet/low, flash/ack) oppure concorda gli eventi con il backend.

Lo scanner QR con i 3 esiti (green/orange/red) è già aggiornato.

## M14 · Test (Mesi 1–5) — validatore: Gemini
Scrivi la strategia di test e le suite:
- backend: pytest + factory_boy;
- app: flutter test + integration_test;
- test di contratto contro l'OpenAPI.

Copertura minima dell'80% su radar, chat e wallet. Usa solo dati sintetici, generati da script o con Ollama.

## M16 · Documenti legali in bozza (Mesi 0–4) — validatore: Claude
Redigi in italiano le bozze di:
- informativa privacy (art. 13 GDPR);
- consensi separati per GPS, BLE e push;
- termini d'uso consumer e termini merchant;
- termini di acquisto dei Boost (Codice del Consumo, D.Lgs. 206/2005);
- schema di DPIA (art. 35 GDPR).

Evidenzia ogni punto che richiede la validazione di un legale. Non inventare riferimenti normativi: se non sei sicuro di un articolo, scrivi "DA VERIFICARE".
