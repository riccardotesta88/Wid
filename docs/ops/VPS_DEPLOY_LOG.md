# wid — Log porting VPS (ambiente di staging)

Traccia di tutte le operazioni svolte sulla VPS per futura ispezione. Nessun segreto (password, chiavi) è mai scritto qui: vivono solo in `backend/.env` sulla VPS, non in git.

**VPS:** `80.211.157.144` (hostname `wid-beta`), AlmaLinux 9, utente `root`, accesso SSH con password.
**Scelta di scope:** accesso solo via IP (nessun dominio puntato, decisione aperta D12). Questo significa: nessun certificato TLS pubblico valido (Let's Encrypt richiede un dominio) → uso un certificato **autofirmato** per nginx. I browser mostreranno un avviso di sicurezza finché non verrà collegato un dominio reale.

## 2026-11-19 / 2026-11-20 — Provisioning iniziale

### Ricognizione (sola lettura)
- OS: AlmaLinux 9.0 "Emerald Puma", kernel iniziale 5.14.0-70.26.1.
- Risorse: 1 vCPU, 1.9 GiB RAM, 40 GB disco (35 GB liberi).
- Nulla installato: niente Docker, nginx, Postgres, Redis, Mosquitto.
- Firewall: nessuna regola (policy ACCEPT), solo porta 22 in ascolto.
- Utenti: `root` e `cloud-user`.

### Hardening (Task #1 — completato)
- `dnf -y update`: aggiornamento completo del sistema, incluso un nuovo kernel (`kernel-core` da 70.13.1 a più versioni successive, fino a `5.14.0-741.22.1.el9_9`).
- Installati `firewalld`, `fail2ban`, `dnf-automatic`.
- `firewalld` attivato: porte aperte `22 (ssh)`, `80/tcp`, `443/tcp`, `1883/tcp` (MQTT), più il servizio `cockpit` già presente di default (pannello di gestione del provider, lasciato attivo).
- `fail2ban` attivato con la jail `sshd` di default (ban automatico su tentativi di login falliti).
- `dnf-automatic.timer` abilitato: aggiornamenti di sicurezza automatici.
- **Riavvio eseguito** per applicare il nuovo kernel (`5.14.0-741.22.1.el9_9.x86_64`) — verificato che il sistema torni su con `firewalld` e `fail2ban` attivi.
- Nota: durante `dnf update` la macchina (1 vCPU) è diventata temporaneamente irraggiungibile via SSH/ping per ~3-4 minuti per saturazione CPU; non era un problema di rete né una conseguenza delle regole firewall (non ancora applicate in quel momento). Si è ripristinata da sola.

### Docker (Task #2 — completato)
- Repository ufficiale Docker CE per RHEL aggiunto (`download.docker.com/linux/rhel/docker-ce.repo`), chiave GPG verificata.
- Installati: `docker-ce 29.10.0`, `docker-ce-cli`, `containerd.io`, `docker-buildx-plugin`, `docker-compose-plugin 5.8.0`.
- `docker.service` abilitato e avviato.

### Deploy del codice (Task #3 — completato)
- `git archive main | ssh ... tar -x -C /opt/wid`: copiati **solo i file committati** su `main` (niente `.env`, niente APK, niente build locali). Verificato il contenuto arrivato in `/opt/wid`.

### Infrastruttura di produzione (Task #4 — completato)
Nuovi file aggiunti al repository (committati su git, nessun segreto al loro interno):
- `backend/requirements.txt`: aggiunto `gunicorn==23.0.0`.
- `backend/docker-compose.prod.yml`: override di `docker-compose.yml` per la VPS —
  - Postgres e Redis: porte **non pubblicate** sull'host (solo rete Docker interna).
  - Redis: password diversa da quella di sviluppo (`${REDIS_PASSWORD}`).
  - Django: comando cambiato da `runserver` a `gunicorn core.wsgi:application --workers 2`, `DEBUG=False`, `ALLOWED_HOSTS=80.211.157.144,...`, porta non pubblicata direttamente (solo nginx la raggiunge sulla rete interna).
  - Celery/Celery-beat: stessi segreti di produzione del servizio django.
  - Mosquitto: file password separato `passwd.prod` (nuova password, generata sulla VPS, mai in git).
  - Nuovo servizio `nginx` (immagine `nginx:1.27-alpine`): reverse proxy su 80/443.
- `backend/nginx/nginx.conf`: redirect 80→443, proxy verso `django:8000`, serve `/static/` da un volume condiviso.
- `.gitignore`: esclusi `backend/nginx/tls/` (chiave privata + certificato) e `backend/mosquitto/config/passwd.prod` (mai in git).

Segreti generati **sulla VPS**, mai scritti su disco locale né in git:
- `SECRET_KEY`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `MQTT_PASSWORD`, `QR_HMAC_SECRET`: generati con `openssl rand -hex`, scritti direttamente in `/opt/wid/backend/.env` (permessi `600`).
- Credenziali social login (Google/Apple/Facebook) e Stripe: lasciate vuote in `.env` — **gap noto e già esistente** (D-item aperto): servono credenziali reali dal founder, non generabili.
- Certificato TLS autofirmato: generato con `openssl req -x509` direttamente sulla VPS (`CN=80.211.157.144`, SAN `IP:80.211.157.144`, validità ~825 giorni), in `/opt/wid/backend/nginx/tls/` (chiave `600`).
- Password Mosquitto di produzione: generata con `mosquitto_passwd` (via container `eclipse-mosquitto:openssl` usato una tantum), in `/opt/wid/backend/mosquitto/config/passwd.prod` (proprietario `uid 1883`, lo stesso del processo mosquitto nel container, altrimenti non riuscirebbe a leggerla).
- Password dell'utente admin Django: generata e comunicata solo in chat all'utente (non salvata in nessun file).

### Avvio dello stack (Task #5 — completato)
- `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build`: build dell'immagine Django (con GDAL/PostGIS) e avvio di postgres, redis, mosquitto, django (gunicorn), celery, celery-beat, nginx.
- **Bug trovato e corretto durante la verifica:** il primo avvio ha pubblicato comunque le porte 5432 (Postgres) e 6379 (Redis) sull'host, nonostante `ports: []` nell'override — Docker Compose unisce le liste `ports` tra più file, un `[]` vuoto viene ignorato e resta quella del file base. Corretto con la sintassi `ports: !reset []` (supportata da Compose v2.24+); verificato con `ss -tlnp` sulla VPS che solo 80/443 (nginx) e 1883 (mosquitto) sono in ascolto pubblico, Postgres/Redis restano `5432/tcp`/`6379/tcp` solo sulla rete Docker interna.
- **Bug minore:** la healthcheck di mosquitto nel file base usa la password di sviluppo (`mqtt_pass`); corretta nell'override con la password di produzione generata (`${MQTT_PASSWORD}`).
- Stato finale, tutti i 7 container `Up`/`healthy`: `wid_postgres`, `wid_redis`, `wid_mosquitto`, `wid_django`, `wid_celery`, `wid_celery_beat`, `wid_nginx`.
- Migrazioni Django applicate automaticamente all'avvio (nessun errore). Superuser creato: telefono `+390000000001` (serve solo per il Django admin su `settings.ADMIN_URL_PATH`; password comunicata via chat all'utente, non salvata in nessun file).
- `createsuperuser` del progetto richiede `--phone_number` (campo USERNAME_FIELD custom), non `--username`/`--email` — annotazione utile per chi rifarà questo passo.

### Verifica end-to-end (dal Mac locale verso l'IP pubblico)
- `http://80.211.157.144/` → **301** verso `https://` (redirect funzionante).
- `https://80.211.157.144/` → **200**, handshake TLS 1.3 confermato, certificato autofirmato `CN=80.211.157.144` (atteso: il browser mostrerà un avviso di sicurezza, nessun dominio = nessuna CA pubblica possibile).
- `https://80.211.157.144/ops/login/` (back-office) → **200**.
- `https://80.211.157.144/merchant/login/` (portale merchant) → **200**.
- `DEBUG=False` confermato: una URL inesistente restituisce un 404 generico Django, nessuno stack trace.
- `POST /api/v1/users/auth/social/` con un token Google falso → **400** con messaggio pulito `"Google Sign-In non configurato."`, non un 500/crash. Confirma che l'endpoint è cablato correttamente end-to-end sulla VPS; il limite è le credenziali OAuth reali ancora mancanti (**gap già noto e aperto**, non introdotto da questo porting — serve `GOOGLE_OAUTH_CLIENT_ID`/`APPLE_CLIENT_ID` reali dal founder, vedi CLAUDE.md M05).

### Riferimenti app: ambiente dev locale vs VPS (Task #6)
Le due app Flutter non hanno URL hardcoded: leggono `API_BASE_URL` e `MQTT_HOST` via `String.fromEnvironment`, passati con `--dart-define` in fase di build. Nessuna modifica di codice necessaria — serve solo usare i valori giusti:

| Ambiente | API_BASE_URL | MQTT_HOST |
|---|---|---|
| Dev locale (emulatore Android) | `http://10.0.2.2:8888/api/v1` | `10.0.2.2` |
| Dev locale (stesso Wi-Fi, dispositivo fisico) | `http://192.168.0.233:8888/api/v1` | `192.168.0.233` |
| VPS di staging | `https://80.211.157.144/api/v1` | `80.211.157.144` |

Esempio build per testare contro la VPS:
```bash
flutter build apk --debug \
  --dart-define=API_BASE_URL=https://80.211.157.144/api/v1 \
  --dart-define=MQTT_HOST=80.211.157.144
```

**Limite noto sul certificato autofirmato:** nessuna delle due app forza il "trust all certificates" (verificato in `api_client.dart`, nessun override del validatore TLS di Dio) — è la scelta corretta, disabilitare la verifica del certificato in modo permanente nel codice sarebbe una vulnerabilità. Di conseguenza, un APK normale **rifiuterà la connessione** al certificato autofirmato della VPS. Per testare manualmente contro la VPS prima di avere un dominio reale:
- opzione corretta: installare il certificato `selfsigned.crt` della VPS come CA attendibile sul dispositivo/emulatore di test (non nel codice dell'app);
- oppure aspettare un dominio reale (D12) e passare a Let's Encrypt — a quel punto nessuna modifica lato app è necessaria.

### File committati in git (nessun segreto)
- `backend/requirements.txt` (gunicorn)
- `backend/docker-compose.prod.yml`
- `backend/nginx/nginx.conf`
- `.gitignore` (esclude `backend/nginx/tls/` e `backend/mosquitto/config/passwd.prod`)
- questo file (`docs/ops/VPS_DEPLOY_LOG.md`)

### Non fatto / fuori perimetro di questa sessione
- Dominio reale e certificato Let's Encrypt (D12 ancora aperta).
- Credenziali OAuth reali Google/Apple/Facebook, chiavi Stripe reali (D-item già noti).
- Backup automatici del volume Postgres della VPS.
- CI/CD per il deploy automatico (M03, Terraform/GitHub Actions — questa VPS è un porting manuale, non sostituisce il piano AWS previsto in CLAUDE.md).
