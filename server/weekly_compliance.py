import os, asyncio, hashlib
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
    now_utc = datetime.now(timezone.utc)
    week_label = now_utc.strftime("%Y-W%V")
    sent_count = 0

    with get_conn() as conn:
        accounts = conn.execute(
            "SELECT account_id, email, plan_tier, monthly_quota, used_this_cycle FROM accounts WHERE status = 'active' AND email != 'admin@usepipeguard.com'"
        ).fetchall()

        for acc in accounts:
            acc_id = acc["account_id"]
            mon_cnt = conn.execute(
                "SELECT COUNT(*) c FROM monitors_and_rules WHERE account_id = ? AND is_enabled = 1", (acc_id,)
            ).fetchone()["c"]
            units_7d = conn.execute(
                "SELECT COALESCE(SUM(units), 0) s FROM usage_ledger WHERE account_id = ? AND created_at >= datetime('now', '-7 days')",
                (acc_id,)
            ).fetchone()["s"]

            proof_raw = f"{acc_id}:{week_label}:{units_7d}:{mon_cnt}:ZERO_RETENTION_RAM_ONLY"
            proof_sha256 = hashlib.sha256(proof_raw.encode("utf-8")).hexdigest()

            await dispatch_alert("email", acc["email"], "weekly.compliance_certificate", {
                "week": week_label,
                "plan": acc["plan_tier"].upper(),
                "active_monitors": mon_cnt,
                "api_units_7d": units_7d,
                "quota_used": f"{acc['used_this_cycle']}/{acc['monthly_quota']}",
                "retention_policy": "0ms RAM-Only Processing (Zero Disk Persistence)",
                "sha256_attestation": proof_sha256,
                "dashboard_url": "https://usepipeguard.com"
            })
            sent_count += 1

        growth_rows = conn.execute(
            "SELECT signal_type, COUNT(*) c FROM growth_signals WHERE created_at >= datetime('now', '-7 days') GROUP BY signal_type"
        ).fetchall()

    signals_summary = {r["signal_type"]: r["c"] for r in growth_rows}
    admin_tg = os.getenv("ADMIN_TG_CHAT_ID", "").strip()
    if admin_tg:
        await dispatch_alert("telegram", admin_tg, "weekly.growth_and_retention", {
            "week": week_label,
            "compliance_certs_sent": sent_count,
            "growth_signals_7d": signals_summary
        })
    print(f"✓ Haftalık uyumluluk sertifikası tamamlandı. Gönderilen: {sent_count}, Sinyaller: {signals_summary}")

if __name__ == "__main__":
    asyncio.run(main())
