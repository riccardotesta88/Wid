# ADR-0009 — Data residency UE e minimizzazione GDPR come vincolo architetturale

- **Data:** 2026-11-16
- **Stato:** accettata
- **Modulo:** trasversale (infra, backend, mobile)
- **Autore:** founder (Piano V16, vincoli) / IA: Claude (formalizzazione ADR)

## Contesto

wid tratta dati particolarmente sensibili (posizione, orientamento/preferenze
relazionali con intento dating, contenuti di chat, foto). Operando in Italia/UE, il
GDPR non è un requisito opzionale da aggiungere dopo: definisce vincoli architetturali
che toccano cloud, logging e gestione del consenso fin dal Mese 0.

## Decisione

- **Cloud:** AWS UE + GCP Firebase. **Tutti i dati restano in UE** — nessun provider o
  region extra-UE per dati utente, nemmeno per servizi accessori (push, storage).
- **Nessun dato personale nei log.** I log applicativi (`core/events.py`, Mosquitto, il
  client MQTT) non devono contenere numeri di telefono, contenuti di messaggi, o
  payload identificativi — solo id opachi ed eventi aggregati.
- **I segreti si leggono solo da variabili d'ambiente** — nessun default noto in
  `settings.py`, `SECRET_KEY` obbligatoria con `DEBUG=False`, `ALLOWED_HOSTS` mai `*`.
- **Preferenze dating (genere/"cerco")** sono **dati particolari ex art. 9 GDPR**:
  facoltative, salvate solo con **consenso esplicito** (`dating_prefs_consent`, base
  giuridica art. 9.2.a), applicate come filtro solo se **entrambi** gli utenti hanno
  consentito, e la **revoca comporta cancellazione immediata** (non soft-delete) dei
  campi `gender`/`seeking`.
- **GPS mai persistito** (vedi ADR-0002): è la principale misura di minimizzazione
  per il dato di posizione.
- **MongoDB opzionale e disattivato di default** (`MONGO_ENABLED=False`): si attiva
  solo oltre 500.000 eventi/giorno, per non introdurre un secondo sistema con dati
  personali senza necessità operativa dimostrata.
- Una **DPIA** (Data Protection Impact Assessment, modulo M16) è obbligatoria prima del
  lancio pubblico e deve coprire esplicitamente GPS, BLE, push, e le preferenze dating.

## Alternative considerate

- **Cloud multi-region globale (incl. US)** — scartata: più semplice/economico in
  teoria, ma introduce trasferimenti extra-UE che complicano la compliance GDPR senza
  un beneficio chiaro per un prodotto a vocazione iniziale italiana.
- **Log centralizzati con payload completo per debugging più facile** — scartata:
  il guadagno in velocità di debug non giustifica il rischio di un log store pieno di
  dati personali in caso di breach o accesso non autorizzato.
- **Genere/"cerco" sempre richiesti all'onboarding** — scartata: trattandosi di dati
  art. 9, renderli obbligatori per *tutti* gli intenti (anche friends/networking, dove
  non servono) violerebbe la minimizzazione; da qui la scelta di legarli solo
  all'intento dating + consenso esplicito.

## Conseguenze

- **Codice:** ogni nuova feature che tocca posizione, contenuti chat o preferenze
  relazionali deve essere verificata contro questa ADR prima del merge; qualsiasi
  deroga (es. persistenza GPS per una nuova feature) richiede una nuova ADR che
  modifichi esplicitamente ADR-0002 o questa.
- **Infrastruttura:** la scelta AWS UE + Firebase vincola anche la selezione di
  eventuali servizi terzi futuri (email transazionali, analytics, crash reporting):
  vanno preferiti provider con region UE.
- **Operatività:** l'admin Django esclude già numero di telefono e preferenze dating
  dalle liste; qualsiasi nuovo pannello admin o export deve replicare la stessa
  esclusione.
