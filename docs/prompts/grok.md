# Prompt — Grok (algoritmi, MQTT, sicurezza, social)

> Anteporre sempre `docs/00_CONTESTO_COMUNE.md`.

## M08 · Motore affinità, score, reputazione (Mese 2) — validatore: Claude
Agisci come Algorithmic Engineer. Parti da `backend/apps/radar/affinity.py` dello starter kit, che contiene già la logica ibrida e i test. Estendilo con:
1. L'ordine della pipeline: blocchi → intento → affinità ≥ 0,60.
2. Lo score incrementale, i layer e il calcolo della sigma di sfocatura, sia in Python sia in Dart per il client.
3. La reputazione: −5 per segnalazione, −2 per blocco, −3 per rate limit, +1 a settimana senza problemi, +2 per achievement. Applica le soglie del CONTESTO.
4. I rate limit su Redis (10 tap al minuto, 3 tap sullo stesso tag ogni 24 ore).

Accettazione: test property-based (hypothesis) e benchmark su 10.000 coppie.

## M10 · Broker MQTT e Kill-Signal (Mese 3) — validatore: Claude
Parti da `backend/mosquitto/config/mosquitto.conf` e configura Eclipse Mosquitto:
- solo TLS;
- autenticazione con token temporanei emessi dal backend (plugin auth o go-auth: proponi e motiva);
- ACL per i topic di sessione;
- persistenza disattivata;
- message expiry.

Definisci poi il protocollo E2EE (X25519 + AES-GCM, oppure libsodium) e il messaggio Kill-Signal, che cancella sessione e archivio su entrambi i device.

Accettazione: nessun messaggio leggibile sul broker o nei suoi log.

## M15 · Audit di sicurezza (Mese 4) — validatore: Claude
Agisci come red team. Analizza il codice che ti fornisco cercando:
- tracciamento passivo via BLE;
- persistenza delle posizioni GPS;
- fuga della chiave AES;
- replay del QR;
- race condition sul wallet;
- enumerazione degli utenti;
- aggiramento dei rate limit.

Output: una tabella con problema, gravità, PoC concettuale e correzione.

## M18 · Campagna social (Mesi 5–6) — validatore: Claude
Analizza i trend su X/Instagram/TikTok per un target 18–35 in Piemonte. Proponi un calendario editoriale di 8 settimane verso la Douja d'Or 2027 con: hook, formato, copy. Usa il tone of voice wid (diretto, curioso, energico, sofisticato, umano).
