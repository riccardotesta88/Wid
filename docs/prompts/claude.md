# Prompt — Claude (lead architect, app Flutter, backend core)

> Anteporre sempre `docs/00_CONTESTO_COMUNE.md`.

## M01 · Architettura e contratti (Mese 0) — validatore: ChatGPT
Agisci come Lead Software Architect. Usando il CONTESTO wid, produci:
1. Una ADR in `docs/adr/` per ogni decisione bloccata (usa `0000-template.md`).
2. La specifica OpenAPI 3.1 di `/api/v1` per users, radar, chat, wallet, merchant, notifications, encounters, con schema degli errori e autenticazione per ogni endpoint.
3. La revisione di `docs/design-tokens.json` e un generatore che produca `consumer_app/lib/core/theme/tokens.g.dart`.

Accettazione: la specifica OpenAPI supera la validazione e i token sono coerenti con la palette V15.

## M02 · Riallineamento codice — ✅ COMPLETATO il 16/11/2026 (vedi docs/GAP_REPORT_V16.md)
Resta da fare solo l'adeguamento delle app Flutter alle nuove API: vedi M09/M11 e la sezione 3 del gap report.

## M04 · Modelli Django — PARZIALE: T1–T11, T17 fatti; mancano T12–T16, T18 (Mese 1) — validatore: Gemini
Crea i modelli Django delle tabelle T1–T18 (Sez. 7 del piano) con:
- PostGIS per la posizione dei merchant;
- campi cifrati per phone, foto, social_package e device_fingerprint (proponi una libreria e motiva la scelta);
- indici e migrazioni.

Le tabelle T3 e T3b vivono SOLO su Redis: crea per loro un service layer, non modelli.

Accettazione: migrazioni pulite e test sui vincoli (unique, enum, default).

## M05 · Autenticazione (Mese 1) — validatore: Grok
Implementa:
- OTP via SMS con un'interfaccia astratta per il provider, TTL di 5 minuti, massimo 5 tentativi e rate limit per numero e per IP;
- Apple e Google Sign-In;
- emissione dei token JWT con SimpleJWT;
- age gate 18+ (dob + age_verified_at).

Accettazione: test sui flussi OTP valido, scaduto, errato e brute-force.

## M06 · BLE e GPS Flutter (Mesi 1–2) — validatore: Grok
Agisci come Senior Flutter Engineer esperto di BLE. Implementa:
- advertising di un UUID rotante ogni 15 minuti, ottenuto dal backend e sincronizzato via NTP;
- in modalità Attiva, scan continuo;
- in modalità Passiva: su Android scan in background ogni 30–60 s; su iOS scan di 60 s al risveglio da push silenziosa;
- geolocator: invio della posizione ogni 5–10 minuti, solo con il radar acceso;
- stato OFF/Passivo/Attivo gestito con Riverpod e transizione automatica tra foreground e background.

Accettazione: prova su 2 iPhone + 2 Android, consumo di batteria misurato, nessun identificativo stabile trasmesso.

## M09 · UI radar e onboarding (Mesi 1–2) — validatore: ChatGPT
Implementa:
- la schermata radar con i 3 stati (onde da 3000 e 2000 ms, core breathing da 2500 ms);
- le bolle: dimensione in base ai tag comuni, luminosità in base alla vicinanza, colore in base alla macro-categoria, posizione casuale;
- il selettore dell'intento e il pulsante ON/OFF;
- l'onboarding in 3 step.

Usa SOLO i copy della Sez. 1 del piano, senza modificarli.

Accettazione: golden test dei 3 stati.

## M11 · Chat, SQLCipher e storico (Mese 3) — validatore: Grok
Implementa:
- la chat testo/audio (tieni premuto per registrare, swipe up per annullare) con waveform;
- SQLCipher con la chiave tenuta solo in RAM e il wipe;
- l'unblur animato;
- lo storico degli incontri.

Accettazione: dopo il wipe il DB è illeggibile e la chiave non è recuperabile.

## M17 · Landing wid.app (Mesi 4–5) — validatore: ChatGPT
Crea una landing page su una sola pagina con: hero con radar animato, "come funziona" in 3 card, privacy, sezione merchant, CTA. Pagine aggiuntive: `/asti`, `/merchant`, `/beta`, `/fondatore`. Brand V15, nessun tracciamento senza consenso.
