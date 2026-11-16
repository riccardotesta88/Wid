# ADR-0001 — Decisioni bloccate dal piano V16

- **Data:** 2026-11-16
- **Stato:** accettata
- **Fonte:** wid — Piano di Sviluppo V16 (base V15 del 7/6/2026)

## Decisioni

| Area | Decisione |
|---|---|
| Mobile | Flutter (no React Native) + Riverpod 2.x |
| Backend | Django 5.x + DRF, PostgreSQL + PostGIS, Redis, Celery 5 + Beat |
| Chat | Mosquitto, E2EE, stateless (passaggio a EMQX oltre 10.000 connessioni) |
| BLE iOS | Soluzione A: push silenziosa GPS → scan BLE di 60 s |
| BLE Android | Scan nativo in background |
| Modalità radar | Passiva (default, in background) + Attiva (solo in foreground, ON/OFF) |
| Affinità | **Ibrida [V16]:** soglia sul Jaccard puro ≥ 0,60; pesi per categoria solo per ordinare i tag nell'interfaccia |
| GPS | Solo Redis con TTL di 10 minuti, mai PostgreSQL |
| Autenticazione | **[V16]** OTP / Apple / Google per l'identità; JWT SimpleJWT come token di sessione |
| Pagamenti | Stripe Connect Express; wallet merchant prepagato |
| Merchant MVP | **[16/11/2026]** App merchant Flutter nativa già esistente (sostituisce la webapp della V15) |
| Log eventi | MongoDB solo oltre 500.000 eventi al giorno (`MONGO_ENABLED=False` di default) |
| Preferenze dating | **[16/11/2026]** genere/"cerco" facoltativi, solo con intento Dating e consenso esplicito art. 9.2.a GDPR; revoca = cancellazione immediata; filtro applicato solo se entrambi hanno consentito |
| Geocoding | Nominatim |
| Percorso finanziario | C (MVP ridotto), con A e B in parallelo |

## Decisioni ancora aperte
C4 (POS), D1–D6: vedi la Sez. 15 del piano V16.
