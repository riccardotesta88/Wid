# Prompt — Gemini (cloud, CI/CD, performance, ricerca)

> Anteporre sempre `docs/00_CONTESTO_COMUNE.md`.

## M03 · Infrastruttura e CI/CD (Mesi 0–1) — validatore: Claude
Agisci come Cloud/DevOps Engineer. Parti da `backend/docker-compose.yml` e `.env.example` dello starter kit e produci:
1. Il docker-compose di sviluppo completo: Django, Postgres + PostGIS, Redis, Celery worker e Beat, Mosquitto.
2. Il Terraform AWS: confronta eu-south-1 (Milano) ed eu-west-1 (Irlanda) su costo e latenza e motiva la scelta. Risorse: EC2, RDS, ElastiCache, CloudFront, budget alert, Secrets Manager.
3. Il progetto Firebase (FCM) e l'export anonimizzato verso BigQuery in regione UE.
4. GitHub Actions: lint (ruff, dart format), test, build Flutter, deploy.

Accettazione: l'ambiente parte con un solo comando e c'è una stima del costo mensile per 1.000 e 10.000 utenti.

## M07 · Push silenziosa GPS (Mese 2) — validatore: Claude
Implementa un job Celery che, ogni 5–10 minuti:
1. confronta su Redis le posizioni degli utenti in modalità Passiva iOS;
2. seleziona le coppie entro circa 100 m, con lo stesso intento, non bloccate e con affinità ≥ 0,60;
3. invia la push silenziosa (`content-available: 1`), rispettando gli orari silenziosi.

Registra la latenza in gps_wake_events.

Accettazione: test con 1.000 utenti simulati, tempo di esecuzione sotto i 10 secondi.

## M15b · Stress test (Mese 4) — validatore: Claude
Progetta ed esegui con Locust o k6 uno stress test con:
- 10.000 connessioni MQTT simultanee;
- 500 rilevamenti al secondo;
- calcolo dell'affinità su Redis.

Riporta i colli di bottiglia e la soglia oltre cui conviene passare a EMQX.

## M18 · Ricerca (continuativa)
Elenca, con fonte e data:
- il calendario di sagre ed eventi 2027 ad Alba, Asti e Cuneo;
- i bandi e i programmi startup attivi in Piemonte.

Segnala tutto ciò che non è confermato da una fonte ufficiale.
