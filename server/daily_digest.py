import os, asyncio, shutil
from datetime import datetime, timezone

with open("/opt/pipeguard/.env", "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

from db import get_conn
from alerts import dispatch_alert

async def main():
    with get_conn() as conn:
        total_accs = conn.execute("SELECT COUNT(*) c FROM accounts").fetchone()["c"]
        active_paid = conn.execute("SELECT COUNT(*) c FROM accounts WHERE provider IN ('polar', 'lemonsqueezy', 'paddle') AND status='active'").fetchone()["c"]
        monitors = conn.execute("SELECT COUNT(*) c FROM monitors_and_rules WHERE is_enabled=1").fetchone()["c"]
        credits_used = conn.execute("SELECT COALESCE(SUM(units),0) s FROM usage_ledger").fetchone()["s"]
    disk = shutil.disk_usage("/")
    free_gb = round(disk.free / (1024**3), 2)
    summary = {
        "utc_time": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
        "total_accounts": total_accs,
        "active_paid_subs": active_paid,
        "active_monitors": monitors,
        "total_billed_units": credits_used,
        "disk_free_gb": free_gb
    }
    admin_tg = os.getenv("ADMIN_TG_CHAT_ID", "").strip()
    if admin_tg:
        await dispatch_alert("telegram", admin_tg, "daily.digest", summary)
        print("✓ Telegram günlük rapor gönderildi:", summary)
    else:
        print("HATA: ADMIN_TG_CHAT_ID boş")

if __name__ == "__main__":
    asyncio.run(main())
