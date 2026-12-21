import os, shutil
from datetime import datetime, timezone
from fastapi import APIRouter, Header, HTTPException
from db import get_conn
from alerts import dispatch_alert

router = APIRouter(tags=["Operations & Integration Blueprints"])

@router.get("/v1/public/integrations")
def public_integrations():
    return {
        "ok": True,
        "mcp_client_config": {
            "mcpServers": {
                "pipeguard": {
                    "url": "https://api.usepipeguard.com/mcp",
                    "headers": {"Authorization": "Bearer YOUR_PIPEGUARD_API_KEY"}
                }
            }
        },
        "n8n_http_node_examples": {
            "ubl_xml_to_json": {
                "method": "POST",
                "url": "https://api.usepipeguard.com/v1/xml/parse",
                "headers": {"Authorization": "Bearer YOUR_PIPEGUARD_API_KEY"},
                "body": {"xml_content": "{{ $json.xml }}"}
            },
            "cron_heartbeat_ping": {
                "method": "GET",
                "url": "https://api.usepipeguard.com/v1/cron/ping/YOUR_RULE_ID"
            },
            "invoice_pdf_generate": {
                "method": "POST",
                "url": "https://api.usepipeguard.com/v1/pdf/invoice",
                "headers": {"Authorization": "Bearer YOUR_PIPEGUARD_API_KEY"},
                "body": {
                    "invoice_number": "INV-1001",
                    "issue_date": "2026-12-09",
                    "seller_name": "Your Company",
                    "buyer_name": "Client Ltd",
                    "items": [{"description": "Monthly Retainer", "quantity": 1, "unit_price": 490.0, "tax_rate": 20}]
                }
            }
        }
    }

@router.post("/v1/admin/send-digest")
async def send_admin_digest(authorization: str | None = Header(default=None)):
    from app import verify_and_consume
    acc_id, _ = verify_and_consume(authorization, "all", 0)
    with get_conn() as conn:
        caller = conn.execute("SELECT email FROM accounts WHERE account_id = ?", (acc_id,)).fetchone()
        if not caller or caller["email"] != "admin@usepipeguard.com":
            raise HTTPException(status_code=403, detail="Admin only")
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
    admin_tg = os.getenv("ADMIN_TG_CHAT_ID", "")
    if admin_tg:
        await dispatch_alert("telegram", admin_tg, "daily.digest", summary)
    return {"ok": True, "digest": summary}
