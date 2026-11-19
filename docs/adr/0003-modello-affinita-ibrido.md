# ADR-0003 — Modello di affinità ibrido (Jaccard puro + pesi solo UI)

- **Data:** 2026-11-16
- **Stato:** accettata
- **Modulo:** M06 (radar — pipeline di rilevamento)
- **Autore:** founder (Piano V16 §1, decisione del 16/11/2026) / IA: Claude (formalizzazione ADR)

## Contesto

Il match tra due utenti deve basarsi sulla sovrapposizione dei tag di interesse scelti
(da 3 a 8 tag per profilo, albero TagMacro → TagCategory → Tag). Serve una soglia
oggettiva e non manipolabile per decidere chi vede chi, ma anche un modo per presentare i
tag condivisi in un ordine sensato nell'interfaccia (es. mostrare prima i tag di macro
più "forti" per quell'incontro).

## Decisione

**Modello ibrido [V16]:**
- Lo **sblocco del match** dipende esclusivamente dall'**indice di Jaccard puro**
  (`|intersezione| / |unione|` dei tag) con **soglia ≥ 0,60**. Nessun peso entra nel
  calcolo della soglia.
- I **pesi per categoria** (`TagMacro.ui_weight`) servono **solo per ordinare** i tag
  condivisi mostrati nella nuvola/bolla del radar — non influenzano in alcun modo se il
  match scatta o meno.
- La pipeline di rilevamento valuta i filtri in quest'ordine vincolante, PRIMA del calcolo
  Jaccard: blocchi → stato/radar dell'altro utente → stesso intento (dating/friends/
  networking, esclusivo) → preferenze dating (se consentite da entrambi) → raggio ridotto
  per reputazione → affinità Jaccard ≥ 0,60.

## Alternative considerate

- **Jaccard pesato** (i pesi entrano nella soglia) — pro: permette di dare più peso a
  categorie "forti"; contro: rende la soglia opaca e manipolabile lato founder/admin,
  difficile da spiegare agli utenti, rischio di bias percepito tra categorie.
- **Soglia assoluta sul numero di tag condivisi** (es. ≥ 2 tag in comune) — pro: semplice;
  contro: penalizza profili con molti tag (8) rispetto a profili con pochi tag (3), non
  normalizza per dimensione dell'insieme.

## Conseguenze

- **Codice:** `apps/radar/affinity.py` calcola `calculate_affinity()` sul solo Jaccard
  puro; `get_top_shared_tags()` applica i pesi di `TagMacro` solo per l'ordinamento in
  output, mai per filtrare.
- **UX:** i founder possono cambiare `ui_weight` per migliorare la presentazione senza
  alcun impatto su chi fa match con chi — basso rischio di regressione.
- **Trasparenza:** la soglia 0,60 è un numero singolo, verificabile e testabile
  unitariamente, utile anche in sede di audit/pentest (M15).
