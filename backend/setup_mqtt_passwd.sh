#!/bin/bash
# Script per generare il file passwd di Mosquitto
# Da eseguire PRIMA di avviare docker compose la prima volta
#
# Uso: chmod +x setup_mqtt_passwd.sh && ./setup_mqtt_passwd.sh

PASSWD_FILE="./mosquitto/config/passwd"

echo "Generazione file password Mosquitto..."

# Crea file vuoto
touch "$PASSWD_FILE"

# Aggiungi utente 'antitinder' con password 'mqtt_pass'
# In produzione: usa una password forte e aggiorna .env
docker run --rm -v "$(pwd)/mosquitto/config:/mosquitto/config" \
  eclipse-mosquitto:2.0 \
  mosquitto_passwd -b /mosquitto/config/passwd antitinder mqtt_pass

echo "File passwd creato in $PASSWD_FILE"
echo "ATTENZIONE: cambia la password in produzione!"
