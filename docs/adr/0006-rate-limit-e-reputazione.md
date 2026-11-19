# ADR-0006 — Rate limiting e sistema di reputazione ("Minority Report")

- **Data:** 2026-11-16
- **Stato:** accettata
- **Modulo:** M06 (radar), M09 (users — sicurezza community)
- **Autore:** founder (Piano V16 §1) / IA: Claude (formalizzazione ADR)

## Contesto

Un radar di prossimità è esposto ad abusi: spam di tap, harassment, profili falsi,
minorenni. Serve un meccanismo automatico che limiti il danno in tempo reale (rate
limit) e un punteggio di fiducia che riduca progressivamente la visibilità di un
account problematico prima di arrivare al ban, evitando sia l'abuso sia i falsi
positivi da ban istantaneo.

## Decisione

- **Rate limit sui tap:** massimo **10 tap al minuto**; massimo **3 tap sullo stesso tag
  ogni 24 ore** (oltre: penalità di reputazione, non blocco hard immediato).
- **Reputazione:** si parte da **100**.
  - sotto **80** → il raggio radar scende da 30 m a **15 m** (`BLE_RADAR_RANGE_MONITORED_METERS`);
  - sotto **50** → **account sospeso**;
  - sotto **20** → **revisione manuale** obbligatoria prima di qualsiasi riattivazione.
- **3 segnalazioni indipendenti in 24 ore** portano a **sospensione automatica**, a
  prescindere dal punteggio di reputazione puntuale.
- Una **segnalazione implica anche un blocco** automatico tra i due utenti, e il blocco
  **chiude in silenzio** le connessioni attive (nessuna notifica "sei stato bloccato").
- **Irreversibilità controllata:** sospensioni e stati di revisione si rimuovono **solo
  manualmente** (bug corretto in V16: prima una sospensione poteva essere annullata
  automaticamente da un blocco successivo non collegato).

## Alternative considerate

- **Nessun rate limit sui tap, solo moderazione reattiva** — pro: meno frizione per
  utenti onesti; contro: non scala, lascia aperta la porta a spam automatizzato prima
  che un moderatore intervenga.
- **Ban immediato alla prima segnalazione** — pro: massima protezione percepita; contro:
  alto rischio di abuso del sistema di segnalazione stesso (segnalazioni false o
  coordinate per silenziare un utente), nessun margine per errori di buona fede.
- **Reputazione che si auto-ripristina col tempo** — scartata per gli stati di
  sospensione/revisione: un ripristino automatico avrebbe vanificato l'intervento dei
  moderatori (è esattamente il bug corretto in questa versione).

## Conseguenze

- **Codice:** `apps/users/services.py::apply_reputation()` è l'unico punto che modifica
  `reputation_score`; `ReputationEvent` registra ogni delta con causa (`event_type`) per
  audit; `Profile.radar_range_meters` legge `ban_status` per applicare il raggio ridotto.
- **UX:** un utente "monitorato" non riceve alcun messaggio esplicito sulla riduzione di
  raggio — è intenzionale, per non dare informazioni utili a chi sta abusando del sistema
  su come evaderlo.
- **Operatività:** la revisione manuale sotto reputazione 20 richiede un minimo di
  tooling di moderazione (coda admin) prima del lancio pubblico — non ancora
  nell'ambito del Mese 0.
