# Indice ADR — wid

Ogni decisione bloccata del Piano V16 (sezione "Costanti bloccate" in
[`00_CONTESTO_COMUNE.md`](../00_CONTESTO_COMUNE.md)) ha una ADR dedicata. Non modificare
una costante bloccata senza prima scrivere/superare la relativa ADR.

| ADR | Titolo | Area |
|---|---|---|
| [0001](0001-decisioni-bloccate-v16.md) | Decisioni bloccate dal piano V16 (riepilogo) | Trasversale |
| [0002](0002-prossimita-e-posizione.md) | Prossimità e posizione (BLE + GPS) | Radar |
| [0003](0003-modello-affinita-ibrido.md) | Modello di affinità ibrido (Jaccard puro + pesi solo UI) | Radar |
| [0004](0004-scoring-connessione-sblocco-progressivo.md) | Scoring della connessione e sblocco progressivo (layer foto) | Chat |
| [0005](0005-chat-sessioni-e2ee.md) | Chat: sessioni, limiti e architettura E2EE stateless | Chat |
| [0006](0006-rate-limit-e-reputazione.md) | Rate limiting e sistema di reputazione | Radar / Users |
| [0007](0007-modello-merchant-tier-commissioni-coupon.md) | Modello merchant: tier, commissioni, wallet, coupon | Merchant / Wallet |
| [0008](0008-autenticazione-otp-jwt.md) | Autenticazione: identità OTP/Apple/Google, JWT solo sessione | Users |
| [0009](0009-gdpr-data-residency-ue.md) | Data residency UE e minimizzazione GDPR | Trasversale |

Template per nuove ADR: [`0000-template.md`](0000-template.md).
