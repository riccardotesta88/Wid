"""
wid — Gestione del tunnel Cloudflare per esporre temporaneamente il server di
sviluppo locale a internet (test con le app mobile). Solo per uso interno/dev:
avvia/ferma un processo `cloudflared` fisso, nessun input utente nel comando.
"""
import os
import re
import shutil
import signal
import subprocess
from pathlib import Path

from django.conf import settings

RUN_DIR = Path(settings.BASE_DIR) / ".run"
PID_FILE = RUN_DIR / "cloudflared.pid"
LOG_FILE = RUN_DIR / "cloudflared.log"
TARGET_URL = "http://localhost:8888"

_URL_RE = re.compile(r"https://[a-zA-Z0-9.-]+\.trycloudflare\.com")


def _read_pid() -> int | None:
    if not PID_FILE.exists():
        return None
    try:
        return int(PID_FILE.read_text().strip())
    except ValueError:
        return None


def _is_running(pid: int | None) -> bool:
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def status() -> dict:
    pid = _read_pid()
    running = _is_running(pid)
    url = None
    if running and LOG_FILE.exists():
        match = _URL_RE.search(LOG_FILE.read_text(errors="ignore"))
        url = match.group(0) if match else None
    return {
        "running": running,
        "pid": pid if running else None,
        "url": url,
        "cloudflared_available": shutil.which("cloudflared") is not None,
    }


def start() -> int:
    if not shutil.which("cloudflared"):
        raise RuntimeError("cloudflared non è installato su questo host.")
    if _is_running(_read_pid()):
        raise RuntimeError("Il tunnel è già attivo.")
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    log_fh = open(LOG_FILE, "w")
    proc = subprocess.Popen(
        ["cloudflared", "tunnel", "--url", TARGET_URL],
        stdout=log_fh, stderr=subprocess.STDOUT, start_new_session=True,
    )
    PID_FILE.write_text(str(proc.pid))
    return proc.pid


def stop() -> None:
    pid = _read_pid()
    if not _is_running(pid):
        PID_FILE.unlink(missing_ok=True)
        raise RuntimeError("Il tunnel non è attivo.")
    os.kill(pid, signal.SIGTERM)
    PID_FILE.unlink(missing_ok=True)
