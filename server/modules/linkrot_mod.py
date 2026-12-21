import re, json, secrets, hashlib, asyncio
from urllib.parse import urljoin, urlparse
from datetime import datetime, timezone, timedelta
import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from db import get_conn
from alerts import dispatch_alert

router = APIRouter(prefix="/v1/linkrot", tags=["Module 5: Broken Link & SEO Authority Guard"])

PLAN_RULE_LIMITS = {"starter": 5, "pro": 30, "agency": 150}
HREF_RE = re.compile(r'href=["\'](https?://[^"\'#\s>]+)["\']', re.IGNORECASE)

class LinkScanReq(BaseModel):
    page_url: str = Field(..., min_length=8, max_length=500)
    max_links: int = Field(default=40, ge=1, le=100)

class LinkMonitorReq(BaseModel):
    page_url: str = Field(..., min_length=8, max_length=500)
    alert_channel: str = Field(default="webhook", pattern="^(webhook|telegram|email)$")
    alert_target: str = Field(..., min_length=3, max_length=300)

async def _scan_page_links(page_url: str, max_links: int = 40) -> dict:
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers={"User-Agent": "PipeGuard-LinkBot/1.0"}) as client:
        resp = await client.get(page_url)
        if resp.status_code >= 400:
            return {"page_url": page_url, "page_status": resp.status_code, "checked": 0, "broken_count": 1, "broken_links": [{"url": page_url, "status": resp.status_code}]}
        raw_links = list(dict.fromkeys(HREF_RE.findall(resp.text)))[:max_links]
        sem = asyncio.Semaphore(10)

        async def probe(u: str):
            async with sem:
                try:
                    r = await client.head(u, timeout=7.0)
                    if r.status_code in (403, 405):
                        r = await client.get(u, timeout=7.0)
                    if r.status_code >= 400:
                        return {"url": u, "status": r.status_code}
                except Exception as e:
                    return {"url": u, "status": "CONNECTION_ERROR", "detail": str(e)[:80]}
                return None

        results = await asyncio.gather(*(probe(u) for u in raw_links))
        broken = [x for x in results if x is not None]
        return {
            "page_url": page_url,
            "page_status": resp.status_code,
            "checked": len(raw_links),
            "broken_count": len(broken),
            "broken_links": broken
        }

@router.post("/scan")
async def scan_links_once(req: LinkScanReq, authorization: str | None = Header(default=None)):
    from app import verify_and_consume, envelope
    acc_id, rem = verify_and_consume(authorization, "linkrot", 2)
    report = await _scan_page_links(req.page_url, req.max_links)
    return envelope(acc_id, "linkrot", rem, report, units=2)

@router.post("/monitors")
async def create_link_monitor(req: LinkMonitorReq, authorization: str | None = Header(default=None)):
    from app import verify_and_consume, envelope
    acc_id, rem = verify_and_consume(authorization, "linkrot", 2)
    parsed = urlparse(req.page_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(status_code=400, detail="Valid http/https page_url required")
    report = await _scan_page_links(req.page_url, 40)
    fp = json.dumps(sorted([b["url"] for b in report["broken_links"]]))
    state_hash = hashlib.sha256(fp.encode()).hexdigest()
    now = datetime.now(timezone.utc)
    next_run = (now + timedelta(days=7)).isoformat()
    with get_conn() as conn:
        acc = conn.execute("SELECT plan_tier FROM accounts WHERE account_id = ?", (acc_id,)).fetchone()
        limit = PLAN_RULE_LIMITS.get(acc["plan_tier"], 5)
        active_cnt = conn.execute(
            "SELECT COUNT(*) c FROM monitors_and_rules WHERE account_id = ? AND is_enabled = 1", (acc_id,)
        ).fetchone()["c"]
        if active_cnt >= limit:
            raise HTTPException(status_code=403, detail=f"Plan rule limit ({limit}) reached")
        rule_id = "lnk_" + secrets.token_hex(8)
        conn.execute(
            """INSERT INTO monitors_and_rules
               (rule_id, account_id, module_code, name, target_key, config_json, alert_channel, alert_target, interval_sec, next_run_at, last_state, last_state_hash, is_enabled)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1)""",
            (rule_id, acc_id, "linkrot", parsed.netloc, req.page_url, json.dumps(report), req.alert_channel, req.alert_target, 604800, next_run, "broken" if report["broken_count"] else "healthy", state_hash)
        )
    return envelope(acc_id, "linkrot", rem, {
        "rule_id": rule_id,
        "page_url": req.page_url,
        "next_scan_utc": next_run,
        "initial_scan": report
    }, units=2)

async def check_due_linkrot_monitors():
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    next_iso = (now + timedelta(days=7)).isoformat()
    with get_conn() as conn:
        due_rows = conn.execute(
            "SELECT * FROM monitors_and_rules WHERE module_code = 'linkrot' AND is_enabled = 1 AND next_run_at IS NOT NULL AND next_run_at < ?",
            (now_iso,)
        ).fetchall()
    for r in due_rows:
        report = await _scan_page_links(r["target_key"], 40)
        fp = json.dumps(sorted([b["url"] for b in report["broken_links"]]))
        new_hash = hashlib.sha256(fp.encode()).hexdigest()
        changed = new_hash != r["last_state_hash"]
        with get_conn() as conn:
            conn.execute(
                "UPDATE monitors_and_rules SET config_json = ?, next_run_at = ?, last_state = ?, last_state_hash = ? WHERE rule_id = ?",
                (json.dumps(report), next_iso, "broken" if report["broken_count"] else "healthy", new_hash, r["rule_id"])
            )
        if changed and report["broken_count"] > 0:
            await dispatch_alert(r["alert_channel"], r["alert_target"], "linkrot.detected", {
                "rule_id": r["rule_id"],
                "page_url": r["target_key"],
                "broken_count": report["broken_count"],
                "sample_broken_url": report["broken_links"][0]["url"]
            })
