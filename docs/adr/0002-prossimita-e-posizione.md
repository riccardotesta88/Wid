# ADR-0002 — Prossimità e posizione (BLE + GPS)

- **Data:** 2026-11-16
- **Stato:** accettata
- **Modulo:** M06/M07 (radar), M04b (sicurezza dati)
- **Autore:** founder (Piano V16 §1) / IA: Claude (formalizzazione ADR)

## Contesto

wid è un radar sociale di prossimità. Deve rilevare altri utenti nelle vicinanze senza
diventare uno strumento di tracciamento: il GPS è un dato particolarmente sensibile e la
UE/GDPR impone minimizzazione e limiti di conservazione. Allo stesso tempo il rilevamento
deve funzionare in modo affidabile sia in foreground (modalità Attiva) che in background
(modalità Passiva, soprattutto su iOS dove il BLE background scan è molto limitato).

## Decisione

- **BLE** come rilevamento primario di prossimità, raggio **30 m**.
- **GPS** usato solo come "wake-up" a raggio largo (~100 m) per decidere quando vale la
  pena avviare uno scan BLE (necessario su iOS, dove il BLE background è silenziato dal
  sistema): soluzione A = push silenziosa → scan BLE di 60 s. Su Android lo scan nativo in
  background resta sempre attivo.
- Gli **UUID rotanti** (identificativo BLE pubblico, non il vero user id) ruotano ogni
  **15 minuti**, con **sincronizzazione NTP** tra i device per evitare finestre di overlap
  che permetterebbero la correlazione tra UUID successivi.
- Il **GPS vive solo su Redis**, con **TTL di 10 minuti**, e **non viene mai scritto su
  PostgreSQL**. Il modello `RotatingUUID` è stato rimosso dallo schema relazionale: tutto lo
  stato di prossimità volatile sta in `apps.radar.registry` (Redis).
- Spegnere il radar o cancellare l'account cancella immediatamente UUID e posizione
  (nessuna attesa del TTL).

## Alternative considerate

- **Solo BLE, nessun GPS** — pro: massima privacy; contro: su iOS il BLE background scan
  non si avvia senza un trigger di sistema (push silenziosa o region monitoring); il radar
  Passivo non funzionerebbe.
- **GPS persistito con retention breve (es. 24h) su PostgreSQL** — pro: più semplice da
  interrogare per feature analitiche merchant; contro: incompatibile con la minimizzazione
  GDPR e con l'impegno "GPS mai salvato", aumenta la superficie di attacco in caso di
  breach.
- **UUID statico per sessione (no rotazione)** — pro: meno carico su Redis; contro:
  permette il tracciamento persistente di un dispositivo via BLE sniffing.

## Conseguenze

- **Codice:** nessuna tabella PostgreSQL per posizione/UUID; tutta la logica di
  prossimità passa da `apps/radar/registry.py` (Redis) — un'eventuale migrazione cloud
  deve preservare TTL e atomicità delle operazioni Redis.
- **Costi:** il carico ricade su Redis (scritture frequenti, basso ingombro per via dei
  TTL) invece che su PostgreSQL; nessun costo di storage a lungo termine per i dati di
  posizione.
- **Privacy:** nessun dato di posizione sopravvive più di 10 minuti; la DPIA (M16) deve
  documentare questa scelta come misura di minimizzazione (art. 5.1.c GDPR).
- **Roadmap:** il job di wake-up GPS per iOS (M07) è ancora da implementare; l'endpoint
  `POST /api/v1/radar/position/` è già pronto e accetta scritture solo se il radar è acceso.
