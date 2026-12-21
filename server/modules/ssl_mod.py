import ssl, socket, json, time, secrets, hashlib, asyncio
from collections import defaultdict
from datetime import datetime, timezone, timedelta
import dns.resolver
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field
from db import get_conn
from alerts import dispatch_alert

router = APIRouter(tags=["Module 3: SSL, DNS & DMARC Guard"])

_RATE_BUCKET: dict[str, list[float]] = defaultdict(list)
PLAN_RULE_LIMITS = {"starter": 5, "pro": 30, "agency": 150}

class DomainCheckReq(BaseModel):
    domain: str = Field(..., min_length=3, max_length=253)

class DomainMonitorReq(BaseModel):
    domain: str = Field(..., min_length=3, max_length=253)
    warn_days_before: int = Field(default=14, ge=1, le=90)
    alert_channel: str = Field(default="webhook", pattern="^(webhook|telegram|email)$")
    alert_target: str = Field(..., min_length=3, max_length=300)

def _clean_domain(raw: str) -> str:
    d = raw.strip().lower()
    if "://" in d:
        d = d.split("://", 1)[1]
    d = d.split("/", 1)[0].split(":", 1)[0].strip(".")
    if not d or "." not in d or " " in d:
        raise ValueError("Invalid domain format")
    return d

def _inspect_domain_sync(domain: str, warn_days: int = 14) -> dict:
    issues = []
    tls_info = {"valid": False, "days_remaining": None, "expires_utc": None, "issuer": None, "error": None}
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((domain, 443), timeout=6.0) as sock:
            with ctx.wrap_socket(sock, server_hostname=domain) as ssock:
                cert = ssock.getpeercert()
                not_after = cert.get("notAfter")
                exp_dt = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
                days_left = (exp_dt - datetime.now(timezone.utc)).days
                issuer_tuples = cert.get("issuer", ())
                issuer_cn = next((v for item in issuer_tuples for k, v in item if k == "commonName"), None)
                tls_info = {
                    "valid": days_left > 0,
                    "days_remaining": days_left,
                    "expires_utc": exp_dt.isoformat(),
                    "issuer": issuer_cn,
                    "error": None
                }
                if days_left <= 0:
                    issues.append("SSL_EXPIRED")
                elif days_left <= warn_days:
                    issues.append(f"SSL_EXPIRING_IN_{days_left}D")
    except Exception as e:
        tls_info["error"] = str(e)[:140]
        issues.append("SSL_CONNECTION_FAILED")

    resolver = dns.resolver.Resolver()
    resolver.timeout = 4.0
    resolver.lifetime = 4.0

    def q_records(qname: str, rtype: str) -> list[str]:
        try:
            ans = resolver.resolve(qname, rtype)
            return sorted([r.to_text().strip('"') for r in ans])
        except Exception:
            return []

    a_recs = q_records(domain, "A")
    mx_recs = q_records(domain, "MX")
    txt_recs = q_records(domain, "TXT")
    dmarc_recs = q_records(f"_dmarc.{domain}", "TXT")

    spf_list = [t for t in txt_recs if t.lower().startswith("v=spf1")]
    dmarc_list = [t for t in dmarc_recs if t.lower().startswith("v=dmarc1")]

    if not a_recs:
        issues.append("MISSING_A_RECORD")
    if not spf_list:
        issues.append("MISSING_SPF")
    if not dmarc_list:
        issues.append("MISSING_DMARC")
    elif any("p=none" in d.lower() for d in dmarc_list):
        issues.append("WEAK_DMARC_P_NONE")

    health_status = "healthy" if not issues else "warning"
    return {
        "domain": domain,
        "status": health_status,
        "issues": issues,
        "ssl": tls_info,
        "dns": {
            "a": a_recs,
            "mx": mx_recs,
            "spf": spf_list[0] if spf_list else None,
            "dmarc": dmarc_list[0] if dmarc_list else None
        }
    }

@router.post("/v1/ssl/check")
async def check_domain_paid(req: DomainCheckReq, authorization: str | None = Header(default=None)):
    from app import verify_and_consume, envelope
    acc_id, rem = verify_and_consume(authorization, "ssl", 1)
    try:
        dom = _clean_domain(req.domain)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    report = await asyncio.to_thread(_inspect_domain_sync, dom, 14)
    import json
    from receipt_signer import sign_receipt
    canonical = json.dumps(report, sort_keys=True, separators=(",", ":")).encode("utf-8")
    receipt = sign_receipt(
        canonical,
        verdict="PASS",
        check_type="ssl_check",
        extra={"domain": dom},
    )
    result = envelope(acc_id, "ssl", rem, report, units=1)
    if isinstance(result, dict):
        result["receipt"] = receipt
    return result

@router.post("/v1/public/ssl-preview")
async def check_domain_public_hook(req: DomainCheckReq, request: Request):
    ip = request.client.host if request.client else "unknown"
    now_ts = time.time()
    from app import paywall_detail, get_checkout_links, consume_sandbox_quota
    fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    consume_sandbox_quota(fwd or ip, bucket="ssl_preview", daily_limit=5, source="ssl_preview")
    try:
        dom = _clean_domain(req.domain)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    report = await asyncio.to_thread(_inspect_domain_sync, dom, 14)
    return {
        "ok": True,
        "preview": True,
        "upgrade_cta": "Enable 24/7 automated SSL expiry & DNS/DMARC hijack alerts via Telegram/Webhook", "checkout_url": get_checkout_links(source="ssl_preview")["pro"], "plans": get_checkout_links(source="ssl_preview"),
        "data": report
    }

@router.post("/v1/ssl/monitors")
async def create_ssl_monitor(req: DomainMonitorReq, authorization: str | None = Header(default=None)):
    from app import verify_and_consume, envelope
    acc_id, rem = verify_and_consume(authorization, "ssl", 1)
    try:
        dom = _clean_domain(req.domain)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    report = await asyncio.to_thread(_inspect_domain_sync, dom, req.warn_days_before)
    state_fingerprint = json.dumps({"issues": report["issues"], "dns": report["dns"]}, sort_keys=True)
    state_hash = hashlib.sha256(state_fingerprint.encode()).hexdigest()
    now = datetime.now(timezone.utc)
    next_run = (now + timedelta(hours=6)).isoformat()
    with get_conn() as conn:
        acc = conn.execute("SELECT plan_tier FROM accounts WHERE account_id = ?", (acc_id,)).fetchone()
        limit = PLAN_RULE_LIMITS.get(acc["plan_tier"], 5)
        active_cnt = conn.execute(
            "SELECT COUNT(*) c FROM monitors_and_rules WHERE account_id = ? AND is_enabled = 1", (acc_id,)
        ).fetchone()["c"]
        if active_cnt >= limit:
            raise HTTPException(status_code=403, detail=f"Plan rule limit ({limit}) reached")
        rule_id = "ssl_" + secrets.token_hex(8)
        cfg = json.dumps({"warn_days_before": req.warn_days_before, "last_report": report})
        conn.execute(
            """INSERT INTO monitors_and_rules
               (rule_id, account_id, module_code, name, target_key, config_json, alert_channel, alert_target, interval_sec, next_run_at, last_state, last_state_hash, is_enabled)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1)""",
            (rule_id, acc_id, "ssl", dom, dom, cfg, req.alert_channel, req.alert_target, 21600, next_run, report["status"], state_hash)
        )
    return envelope(acc_id, "ssl", rem, {
        "rule_id": rule_id,
        "domain": dom,
        "next_check_utc": next_run,
        "initial_scan": report
    })

async def check_due_ssl_monitors():
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    next_iso = (now + timedelta(hours=6)).isoformat()
    with get_conn() as conn:
        due_rows = conn.execute(
            """SELECT * FROM monitors_and_rules
               WHERE module_code = 'ssl' AND is_enabled = 1 AND next_run_at IS NOT NULL AND next_run_at < ?""",
            (now_iso,)
        ).fetchall()
    for r in due_rows:
        cfg = json.loads(r["config_json"])
        warn_days = int(cfg.get("warn_days_before", 14))
        report = await asyncio.to_thread(_inspect_domain_sync, r["target_key"], warn_days)
        fp = json.dumps({"issues": report["issues"], "dns": report["dns"]}, sort_keys=True)
        new_hash = hashlib.sha256(fp.encode()).hexdigest()
        changed = new_hash != r["last_state_hash"]
        cfg["last_report"] = report
        with get_conn() as conn:
            conn.execute(
                "UPDATE monitors_and_rules SET config_json = ?, next_run_at = ?, last_state = ?, last_state_hash = ? WHERE rule_id = ?",
                (json.dumps(cfg), next_iso, report["status"], new_hash, r["rule_id"])
            )
            if report["issues"]:
                conn.execute(
                    "INSERT INTO growth_signals (module_code, signal_type, summary_json, created_at) VALUES (?,?,?,?)",
                    ("ssl", "domain_issue", json.dumps({"issues": report["issues"]}), now_iso)
                )
        if changed and report["issues"]:
            await dispatch_alert(r["alert_channel"], r["alert_target"], "ssl.dns.alert", {
                "rule_id": r["rule_id"],
                "domain": r["target_key"],
                "issues": ", ".join(report["issues"]),
                "ssl_days_remaining": report["ssl"]["days_remaining"]
            })
