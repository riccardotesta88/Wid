# ADR-0010 — Parametri di matching e sblocco configurabili da back-office

- **Data:** 2026-11-19
- **Stato:** accettata
- **Modulo:** M06 (radar), M10/M11 (chat), M20 (back-office)
- **Autore:** founder (richiesta esplicita in sessione) / IA: Claude (formalizzazione ADR)

## Contesto

ADR-0001/0003/0004 bloccano la soglia di affinità (Jaccard ≥ 0,60), il numero di tag per
profilo (3–8), i pesi dello score (`min_BLE×1 + testi×2 + audio×3`) e le soglie dei layer
di sblocco (L1/L2/L3/L4), modificabili finora solo cambiando `core/settings.py` e
distribuendo un nuovo deploy. ADR-0003 argomentava esplicitamente contro il renderli
"opachi e manipolabili lato founder/admin" per non introdurre un bias percepito.

Il founder ha chiesto, in sessione, di poter regolare questi parametri da pannello senza
un nuovo deploy (per calibrare la soglia durante il pilota ad Alba/Asti/Cuneo). La
richiesta è stata confermata esplicitamente dopo aver segnalato il contrasto con il
ragionamento di ADR-0003.

## Decisione

Si introduce `apps.radar.models.MatchingConfig`, riga singola in PostgreSQL con i valori
di default identici alle costanti V16, letta con cache a 5 minuti (invalidata ad ogni
salvataggio). Sostituisce `settings.BLE_AFFINITY_THRESHOLD`, `TAGS_MIN_PER_USER`,
`TAGS_MAX_PER_USER`, `SCORE_WEIGHT_*` e `UNLOCK_LAYER_THRESHOLDS` come fonte di verità a
runtime. Le altre costanti bloccate (raggio BLE, limiti chat, reputazione, tier merchant,
wallet, coupon, OTP) **restano bloccate** in `settings.py`: non fanno parte di questa
decisione, perché non riguardano l'algoritmo di matching.

Per mitigare il rischio di manipolazione opaca segnalato da ADR-0003:
- solo il ruolo **superadmin** del back-office può modificarli (`apps/backoffice`);
- ogni modifica richiede una **motivazione obbligatoria** ed è registrata, immutabile, in
  `AdminAuditLog` (valori precedenti e nuovi nei metadata);
- i valori correnti restano visibili (sola lettura, aggregato) nella pagina "Costanti
  bloccate" per chi ha un ruolo di sola consultazione.

## Alternative considerate

- **Lasciare tutto in `settings.py`** (status quo) — pro: nessun rischio di bias
  percepito, coerente con ADR-0003; contro: richiede un deploy per ogni calibrazione
  durante il pilota, il founder l'ha esplicitamente scartata.
- **File di configurazione editabile a mano sul server** — pro: nessun cambio di schema;
  contro: nessuna UI, nessun audit trail, stesso rischio di manipolazione ma senza
  tracciabilità: peggiore della soluzione scelta.

## Conseguenze

- **Codice:** `apps/radar/affinity.py`, `apps/chat/scoring.py`,
  `apps/users/serializers.py`, `apps/users/views.py` leggono `MatchingConfig.current()`
  invece di `settings.*`. Le costanti restano in `settings.py` solo come default di
  migrazione/fallback.
- **UX:** nuova pagina back-office "Algoritmo matching" (superadmin), con form e diff
  tracciato.
- **Rischio prodotto:** la soglia non è più un numero fisso verificabile via codice
  sorgente; mitigato dall'audit log obbligatorio e dal ruolo ristretto. Da rivalutare se
  si osservano cambi frequenti o sospetti durante il pilota.
