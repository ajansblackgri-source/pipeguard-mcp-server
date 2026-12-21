#!/usr/bin/env python3
import os, subprocess, urllib.request, json

ENV_FILE = "/opt/pipeguard/.env"
if os.path.exists(ENV_FILE):
    for line in open(ENV_FILE):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
STATE_FILE = "/tmp/pipeguard_watchdog_down"

def send_tg(msg):
    if not BOT_TOKEN or not CHAT_ID:
        return
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = json.dumps({"chat_id": CHAT_ID, "text": msg}).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=10)
    except Exception:
        pass

def check_url(u):
    try:
        with urllib.request.urlopen(u, timeout=10) as r:
            return r.status == 200
    except Exception:
        return False

api_ok = check_url("https://api.usepipeguard.com/health")
web_ok = check_url("https://usepipeguard.com")

if not (api_ok and web_ok):
    subprocess.run("systemctl restart pipeguard 2>/dev/null || supervisorctl restart pipeguard 2>/dev/null || pkill -HUP -f 'uvicorn.*app:app'", shell=True)
    if not os.path.exists(STATE_FILE):
        open(STATE_FILE, "w").write("1")
        send_tg(f"🚨 PIPEGUARD KESİNTİ UYARISI\nAPI Health: {api_ok} | Web: {web_ok}\nOtomatik restart tetiklendi.")
else:
    if os.path.exists(STATE_FILE):
        os.remove(STATE_FILE)
        send_tg("✅ PIPEGUARD KURTARILDI\nAPI ve Web tekrar HTTP 200 (Sağlıklı) durumuna döndü.")
