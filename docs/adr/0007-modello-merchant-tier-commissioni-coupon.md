# ADR-0007 — Modello merchant: tier, commissioni, wallet prepagato e coupon

- **Data:** 2026-11-16
- **Stato:** accettata
- **Modulo:** M12b (Stripe Connect), M13 (app merchant)
- **Autore:** founder (Piano V16 §5) / IA: Claude (formalizzazione ADR)

## Contesto

wid monetizza lato merchant (bar, ristoranti, locali) tramite commissioni su coupon
riscattati, non lato utente finale. Serve un modello che sia semplice da spiegare a un
locale, scalabile per dimensione/impegno del merchant, e che non lasci il locale esposto
a debiti (da cui il wallet prepagato invece del post-fatturato).

## Decisione

- **Tier Bronze / Silver / Gold**, con:
  - commissione standard **18% / 15% / 12%**;
  - commissione post-match **15% / 12% / 9%** (−3 punti percentuali rispetto allo
    standard, per incentivare il post-match come canale);
  - geofence **50 / 100 / 200 m** per la generazione coupon e i lead aggregati;
  - offerte lampo **1 / 5 / illimitate** al giorno;
  - **wallet minimo di ricarica €100 / €100 / €200**.
- **Wallet prepagato**, non post-fatturato: ogni commissione viene scalata dal saldo al
  momento della validazione del coupon. Alert sotto **€15**; a **€0** il locale è
  **nascosto dal radar** e i coupon/CPC sono sospesi (`is_active = False`), per evitare
  che un merchant acquisisca lead senza poter onorare le commissioni.
- **1 coupon riscattabile per utente per merchant ogni 7 giorni** (anti-abuso); **QR
  firmato** (`wid://coupon/<token>`) con **TTL di 48 ore**, generato solo su richiesta e
  solo se l'utente è nel geofence del locale attivo.
- **`zero_commission_until`**: finestra temporale di commissione 0%, pensata per
  eventi/sagre dove il founder vuole azzerare l'attrito di adozione.
- **Pagamenti:** Stripe Connect Express (un account Stripe per merchant) per il
  versamento diretto; oggi (debito tecnico M12b) i depositi passano ancora da un
  PaymentIntent sull'account piattaforma.

## Alternative considerate

- **Commissione fissa indipendente dal tier** — pro: semplice da comunicare; contro:
  non incentiva i merchant più coinvolti (geofence più ampio, offerte illimitate) a
  salire di tier, perdendo un lever di monetizzazione/retention.
- **Fatturazione posticipata (post-pay) invece di wallet prepagato** — pro: meno
  frizione all'onboarding; contro: rischio di credito verso merchant che chiudono o
  non pagano; il prepagato sposta il rischio di credito a monte.
- **Nessun limite sui coupon per utente/merchant** — scartata: abilita l'abuso
  (riscatti ripetuti dello stesso utente nello stesso locale in un solo giorno).

## Conseguenze

- **Codice:** `MerchantProfile.tier_config`/`commission_rate()` centralizzano tutta
  l'economia del tier in `settings.MERCHANT_TIERS` — cambiare le percentuali non
  richiede modifiche al modello, solo ai settings (comunque da trattare come modifica
  bloccata da ADR, essendo una costante V16).
- **Finanza:** il wallet prepagato riduce il rischio di mancato incasso lato wid, al
  costo di una frizione di onboarding più alta (il merchant deve ricaricare prima di
  operare).
- **Percorso finanziario:** questa ADR implementa il "Percorso C (MVP ridotto)" scelto
  nella ADR-0001, con i percorsi A e B (funzionalità finanziarie più ampie) previsti in
  parallelo ma fuori dall'ambito Mese 0.
