# wid

Radar sociale di prossimità (GPS + BLE): incontra chi ti sta accanto, non chi ti è lontano.

| Cartella | Contenuto |
|---|---|
| `backend/` | API Django 5.2 + DRF, PostgreSQL/PostGIS, Redis, Celery, Mosquitto |
| `consumer_app/` | App Flutter consumer |
| `merchant_app/` | App Flutter merchant |
| `docs/` | Contesto per le IA, prompt per modulo, ADR, design tokens, **GAP_REPORT_V16.md** |

Riferimento funzionale: *wid — Piano di Sviluppo V16*. Stato dell'allineamento e lavoro rimanente: [`docs/GAP_REPORT_V16.md`](docs/GAP_REPORT_V16.md).

## Backend: avvio rapido

```bash
cd backend
cp .env.example .env
docker compose up -d postgres redis mosquitto
pip install -r requirements.txt
python manage.py migrate && python manage.py load_tags_draft
pytest
```

## Lavorare con le IA

Incolla `docs/00_CONTESTO_COMUNE.md` all'inizio di ogni prompt, poi aggiungi la sezione del modulo da `docs/prompts/<ia>.md`. Usa il template issue in `.github/ISSUE_TEMPLATE/modulo.md`.
