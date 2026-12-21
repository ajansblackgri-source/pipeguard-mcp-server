import os, json, hmac, hashlib, httpx
from datetime import datetime, timezone

LEMON_SECRET = os.getenv("LEMONSQUEEZY_WEBHOOK_SECRET", "")
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
FROM_EMAIL = os.getenv("FROM_EMAIL", "PipeGuard Alerts <alerts@usepipeguard.com>")
DEFAULT_TG_TOKEN = os.getenv("PIPEGUARD_TG_TOKEN", "")

def sign_payload(secret: str, body_bytes: bytes) -> str:
    return hmac.new(secret.encode(), body_bytes, hashlib.sha256).hexdigest()

async def dispatch_alert(channel: str, target: str, event_type: str, payload: dict):
    now = datetime.now(timezone.utc).isoformat()
    envelope = {
        "source": "PipeGuard",
        "event": event_type,
        "timestamp_utc": now,
        "data": payload,
        "verified_by": "https://usepipeguard.com"
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            if channel == "webhook" and target.startswith("http"):
                raw = json.dumps(envelope, ensure_ascii=False).encode()
                sig = sign_payload(LEMON_SECRET or "pipeguard_default_sig", raw)
                await client.post(
                    target,
                    content=raw,
                    headers={
                        "Content-Type": "application/json",
                        "X-PipeGuard-Event": event_type,
                        "X-PipeGuard-Signature": sig
                    }
                )
            elif channel == "telegram" and target:
                token = DEFAULT_TG_TOKEN
                chat_id = target
                if ":" in target and not target.startswith("-"):
                    token, chat_id = target.split(":", 1)
                if token and chat_id:
                    msg = f"PipeGuard Alert ({event_type})\n\n" + "\n".join(
                        f"- {k}: {v}" for k, v in payload.items()
                    )
                    await client.post(
                        f"https://api.telegram.org/bot{token}/sendMessage",
                        json={"chat_id": chat_id, "text": msg}
                    )
            elif channel == "email" and target and RESEND_API_KEY:
                subject = f"[PipeGuard] {event_type}: {payload.get('name', payload.get('target', 'Alert'))}"
                lines = "<br>".join(f"<b>{k}:</b> {v}" for k, v in payload.items())
                html = f"<p>PipeGuard automated alert at {now}:</p><p>{lines}</p><hr><small>Automated by <a href='https://usepipeguard.com'>PipeGuard</a></small>"
                await client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {RESEND_API_KEY}", "Content-Type": "application/json"},
                    json={"from": FROM_EMAIL, "to": [target], "subject": subject, "html": html}
                )
    except Exception as e:
        print(f"[alert_error] {channel} -> {target}: {e}")
