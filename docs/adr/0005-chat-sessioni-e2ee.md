# ADR-0005 — Chat: sessioni, limiti e architettura E2EE stateless

- **Data:** 2026-11-16
- **Stato:** accettata (transito server in chiaro ancora attivo come debito tecnico, vedi M10)
- **Modulo:** M10/M11 (chat)
- **Autore:** founder (Piano V16 §1) / IA: Claude (formalizzazione ADR)

## Contesto

La chat post-match deve restare privata: wid non vuole essere nella posizione di poter
leggere le conversazioni degli utenti, né di doverle conservare. Allo stesso tempo serve
un segnale minimo (lunghezza testo, durata audio) per calcolare lo score di connessione
(ADR-0004) e servono limiti di sessione chiari per evitare che le connessioni restino
aperte indefinitamente.

## Decisione

- **Trasporto:** Eclipse Mosquitto (MQTT), **E2EE**, **stateless** lato broker — il
  contenuto dei messaggi non è mai persistito sul server. Oltre i 10.000 connessioni
  simultanee si valuta la migrazione a EMQX (stessa interfaccia MQTT, già previsto nel
  piano).
- **Metadati, non contenuto:** l'endpoint `POST /chat/session/{id}/event/` riceve solo
  `{"type": "text", "length": 42}` o `{"type": "audio", "seconds": 7.5}` — mai il
  contenuto del messaggio. Questo è l'endpoint che i client E2EE devono usare
  (sostituisce il relay in chiaro `/send/`, da rimuovere in M10).
- **Limiti di contenuto:** testo massimo **160 caratteri**, audio massimo **20 secondi**.
- **Ciclo di vita sessione:**
  - scadenza **rolling 24 ore** dall'ultimo evento (ogni messaggio/audio/ping BLE
    allunga `expires_at` di altre 24h);
  - **riapertura possibile entro 48 ore** dalla chiusura (`reopen_window_until`);
  - alla chiusura, l'**archivio locale cifrato dura 7 giorni** sul device, poi sparisce;
  - **wipe totale** irreversibile tramite **Kill-Signal MQTT**, che cancella lo storico
    su entrambi i device al commit lato server.
- Lo storico incontri (`EncounterHistory`, tabella T17) si crea **solo quando entrambi
  gli utenti hanno scritto almeno un messaggio** (`both_have_written`); i metadati
  restano visibili 90 giorni dopo la chiusura; **nessun pulsante "ricontatta"**.

## Alternative considerate

- **Nessuna E2EE, solo TLS in transito** — pro: più semplice da implementare e debuggare;
  contro: il server (e chiunque vi acceda, incluso un attaccante con accesso al DB) potrebbe
  leggere i contenuti; incompatibile con la promessa di privacy del prodotto.
- **Persistenza dei messaggi sul server con cifratura at-rest** — pro: permette
  funzionalità come la ricerca nello storico o la sincronizzazione multi-device lato
  server; contro: anche cifrati, i messaggi diventano un dato da proteggere e da poter
  rivelare su richiesta legale; wid vuole poter dire "non li abbiamo".
- **Nessun limite di caratteri/durata** — scartata: aumenta il carico sul broker e rende
  più difficile normalizzare lo score di connessione (ADR-0004).

## Conseguenze

- **Codice:** `apps/chat/views.py` deve smettere di esporre `SendMessageView` (`/send/`)
  in produzione una volta che i client sono migrati a `/event/` + MQTT E2EE (M10);
  oggi coesistono entrambi gli endpoint per compatibilità con l'app non ancora migrata.
- **Sicurezza:** finché `/send/` resta attivo, il contenuto passa in chiaro dal backend
  — è un debito tecnico tracciato esplicitamente nel GAP_REPORT_V16 e da chiudere prima
  del lancio pubblico.
- **GDPR:** la minimizzazione (il server non vede i contenuti) semplifica la DPIA (M16)
  e riduce l'impatto di un eventuale data breach sul contenuto delle chat.
- **Roadmap:** token MQTT temporanei e ACL per topic (oggi user/password sono hardcoded
  nel client Flutter, vedi GAP_REPORT_V16 §3.1) sono parte dello stesso modulo M10.
