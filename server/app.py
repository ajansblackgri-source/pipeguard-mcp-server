from billing_mod import pending_billing
import pathlib, re
import contextvars
X402_PAID_CTX = contextvars.ContextVar('X402_PAID_CTX', default=False)
import json
import os, hmac, hashlib, json, secrets, asyncio
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel
from db import init_db, get_conn
from alerts import LEMON_SECRET, dispatch_alert
from modules.cron_mod import router as cron_router, check_due_cron_monitors
from modules.xml_mod import router as xml_router
from modules.legal_mod import router as legal_router
from modules.ssl_mod import router as ssl_router, check_due_ssl_monitors
from modules.web_mod import router as web_router
from modules.growth_mod import router as growth_router
from modules.utils_mod import router as utils_router
from modules.linkrot_mod import router as linkrot_router, check_due_linkrot_monitors
from modules.pdf_mod import router as pdf_router
from modules.mcp_mod import router as mcp_router
from modules.ops_mod import router as ops_router
from modules.seo_mod import router as seo_router

async def _iter_body_async(body_iterator):
    if hasattr(body_iterator, "__aiter__"):
        async for chunk in body_iterator:
            yield chunk
        return
    for chunk in body_iterator:
        yield chunk

async def _collect_body_async(body_iterator):
    if hasattr(body_iterator, "__aiter__"):
        return [chunk async for chunk in body_iterator]
    return list(body_iterator)

app = FastAPI(title="PipeGuard Global API", version="1.4.0", docs_url="/docs")
from rfc9457_mod import register_rfc9457_handlers, problem_response
register_rfc9457_handlers(app)
# === RFC9457_WIRED ===

@app.middleware("http")
async def _handle_head_requests(request, call_next):
    if request.method == "HEAD":
        request.scope["method"] = "GET"
        response = await call_next(request)
        response.body_iterator = iter(())
        return response
    return await call_next(request)

app.include_router(cron_router)
app.include_router(xml_router)
app.include_router(legal_router)
app.include_router(ssl_router)
app.include_router(web_router)
app.include_router(growth_router)
app.include_router(utils_router)
app.include_router(linkrot_router)
app.include_router(pdf_router)
app.include_router(mcp_router)
app.include_router(ops_router)
app.include_router(seo_router)

PLAN_QUOTAS = {"starter": 2500, "pro": 15000, "agency": 75000}

async def background_scheduler():
    while True:
        try:
            await check_due_cron_monitors()
            await check_due_ssl_monitors()
            await check_due_linkrot_monitors()
        except Exception as e:
            print(f"[scheduler_err] {e}")
        await asyncio.sleep(30)

@app.on_event("startup")
async def startup():
    init_db()
    asyncio.create_task(background_scheduler())


def _validate_polar_license_sync(raw_key: str):
    org_id = os.getenv("POLAR_ORG_ID", "").strip()
    if not org_id:
        return None
    try:
        import urllib.request
        req = urllib.request.Request(
            "https://api.polar.sh/v1/customer-portal/license-keys/validate",
            data=json.dumps({"key": raw_key, "organization_id": org_id}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "PipeGuard/1.0"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=6.0) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("status") != "granted":
                return None
            cust = data.get("customer") or {}
            email = (cust.get("email") or f"polar_{data.get('id','user')}@usepipeguard.com").strip().lower()
            sub_id = str(data.get("id") or raw_key[:16])
            key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
            now = datetime.now(timezone.utc)
            reset_at = (now + timedelta(days=30)).isoformat()
            with get_conn() as conn:
                existing = conn.execute("SELECT account_id FROM accounts WHERE email = ?", (email,)).fetchone()
                if existing:
                    acc_id = existing["account_id"]
                else:
                    acc_id = "acc_" + secrets.token_hex(8)
                    conn.execute(
                        "INSERT INTO accounts VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (acc_id, email, "polar_license", sub_id, "pro", "active", PLAN_QUOTAS["pro"], 0, reset_at, now.isoformat())
                    )
                conn.execute(
                    "INSERT OR REPLACE INTO api_keys VALUES (?,?,?,?,?,?)",
                    (key_hash, acc_id, raw_key[:12], "all", 1, now.isoformat())
                )
            return acc_id
    except Exception:
        return None


def get_checkout_links(source: str = "api") -> dict:
    sep = lambda u: "&" if "?" in u else "?"
    add_utm = lambda u: f"{u}{sep(u)}utm_source=pipeguard_{source}&utm_medium=paywall"
    return {
        "starter": add_utm(os.getenv("POLAR_LINK_STARTER", "https://buy.polar.sh/polar_cl_bAf6AqshDG55rh79NS4JkkAjyZNO8Qx67CevM3dwHnV")),
        "pro": add_utm(os.getenv("POLAR_LINK_PRO", "https://buy.polar.sh/polar_cl_vA4doOso9THWDpNJK8SqF0xpP0juQZaDuTV4f42TWO3")),
        "agency": add_utm(os.getenv("POLAR_LINK_AGENCY", "https://buy.polar.sh/polar_cl_K30le4myfHz3k8BHQ6AmE4rYAfGyCXpVXTrW8276KGG")),
    }

def paywall_detail(code: str, message: str, source: str = "api") -> dict:
    links = get_checkout_links(source=source)
    return {
        "error": code,
        "upgrade_required": True,
        "message": message,
        "checkout_url": links["pro"],
        "plans": {
            "starter_12_usd": links["starter"],
            "pro_29_usd": links["pro"],
            "agency_69_usd": links["agency"],
        },
        "pricing_page": "https://usepipeguard.com/#pricing"
    }

def consume_sandbox_quota(client_ip: str, bucket: str = "mcp", daily_limit: int = 5, source: str = "mcp") -> int:
    day_key = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    ip_hash = hashlib.sha256(f"{bucket}:{client_ip}".encode()).hexdigest()
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sandbox_quota (
                ip_hash TEXT NOT NULL,
                day_key TEXT NOT NULL,
                hits INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (ip_hash, day_key)
            )
        """)
        conn.execute("DELETE FROM sandbox_quota WHERE day_key < ?", (day_key,))
        row = conn.execute("SELECT hits FROM sandbox_quota WHERE ip_hash = ? AND day_key = ?", (ip_hash, day_key)).fetchone()
        current = row["hits"] if row else 0
        if (not X402_PAID_CTX.get()) and (current >= daily_limit):
            raise HTTPException(
                status_code=402,
                detail=paywall_detail(
                    "free_sandbox_limit_reached",
                    f"Free sandbox limit ({daily_limit} calls/day) reached. Upgrade via Polar checkout to get your Bearer API key.",
                    source=source
                )
            )
        pending = pending_billing.get()
        if pending is not None:
            pending['sandbox'].append((ip_hash, day_key, daily_limit))
            return daily_limit - (current + 1)
        conn.execute("""
            INSERT INTO sandbox_quota (ip_hash, day_key, hits) VALUES (?, ?, 1)
            ON CONFLICT(ip_hash, day_key) DO UPDATE SET hits = hits + 1
        """, (ip_hash, day_key))
        return daily_limit - (current + 1)


@app.middleware("http")
async def auth_before_validation_mw(request: Request, call_next):
    if request.method != "OPTIONS" and request.url.path.startswith("/v1/"):
        auth = request.headers.get("authorization")
        if not auth or not auth.lower().startswith("bearer ") or len(auth.split(" ", 1)[1].strip()) == 0:
            from fastapi.responses import JSONResponse
            _d = paywall_detail("missing_api_key", "API key required. Subscribe to get an instant Polar license key.")
            return problem_response(
                request=request,
                status_code=401,
                code="ERR_AUTH_MISSING_KEY",
                title="PipeGuard Guardrail Response",
                detail=_d["message"],
                extensions={k: v for k, v in _d.items() if k not in {"error", "message"}},
            )
    return await call_next(request)


import threading, time as _time
_IDEMP_LOCK = threading.Lock()
_IDEMP_CACHE: dict[tuple[str, str], tuple[float, dict]] = {}
_IDEMP_TTL_SEC = 600
_IDEMP_MAX = 4096

def idempotency_lookup(account_id: str, idem_key: str | None) -> dict | None:
    if not idem_key:
        return None
    now = _time.monotonic()
    k = (account_id, idem_key.strip())
    with _IDEMP_LOCK:
        entry = _IDEMP_CACHE.get(k)
        if not entry:
            return None
        exp, payload = entry
        if exp < now:
            _IDEMP_CACHE.pop(k, None)
            return None
        return dict(payload)

def idempotency_store(account_id: str, idem_key: str | None, payload: dict) -> None:
    if not idem_key:
        return
    now = _time.monotonic()
    k = (account_id, idem_key.strip())
    with _IDEMP_LOCK:
        if len(_IDEMP_CACHE) >= _IDEMP_MAX:
            expired = [ek for ek, (exp, _) in _IDEMP_CACHE.items() if exp < now]
            for ek in expired[:512]:
                _IDEMP_CACHE.pop(ek, None)
            if len(_IDEMP_CACHE) >= _IDEMP_MAX:
                oldest = next(iter(_IDEMP_CACHE))
                _IDEMP_CACHE.pop(oldest, None)
        _IDEMP_CACHE[k] = (now + _IDEMP_TTL_SEC, dict(payload))
# === RAM_IDEMPOTENCY_GUARD ===
def verify_and_consume(authorization: str | None, module_code: str, units: int = 1):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail=paywall_detail("missing_api_key", "API key required. Subscribe to get an instant Polar license key."))
    raw_key = authorization.split(" ", 1)[1].strip()
    key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
    with get_conn() as conn:
        row = conn.execute("""
            SELECT a.account_id, a.status, a.monthly_quota, a.used_this_cycle, k.scopes
            FROM api_keys k JOIN accounts a ON k.account_id = a.account_id
            WHERE k.key_hash = ? AND k.is_active = 1
        """, (key_hash,)).fetchone()
        if not row:
            polar_acc = _validate_polar_license_sync(raw_key)
            if polar_acc:
                row = conn.execute("""
                    SELECT a.account_id, a.status, a.monthly_quota, a.used_this_cycle, k.scopes
                    FROM api_keys k JOIN accounts a ON k.account_id = a.account_id
                    WHERE k.key_hash = ? AND k.is_active = 1
                """, (key_hash,)).fetchone()
        if not row:
            raise HTTPException(status_code=401, detail=paywall_detail("invalid_api_key", "Invalid or expired API key. Activate a plan via Polar checkout."))
        if row["status"] != "active":
            raise HTTPException(status_code=402, detail=paywall_detail("subscription_inactive", "Subscription is inactive. Renew your plan to continue."))
        if row["scopes"] != "all" and module_code not in row["scopes"].split(","):
            raise HTTPException(status_code=403, detail="Module not in plan scope")
        if row["used_this_cycle"] + units > row["monthly_quota"]:
            raise HTTPException(status_code=429, detail=paywall_detail("quota_exceeded", "Monthly API credit quota exceeded. Upgrade your plan to unlock higher limits."))
        pending = pending_billing.get()
        if units > 0 and pending is not None:
            pending['charges'].append((row['account_id'], units))
        if units > 0 and pending is None:
            conn.execute(
                "UPDATE accounts SET used_this_cycle = used_this_cycle + ? WHERE account_id = ?",
                (units, row["account_id"])
            )
        remaining = row["monthly_quota"] - (row["used_this_cycle"] + units)
        return row["account_id"], remaining

def envelope(account_id: str, module_code: str, remaining: int, payload: dict, units: int = 1):
    now = datetime.now(timezone.utc).isoformat()
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    receipt = hashlib.sha256(f"{account_id}:{module_code}:{now}:{raw}".encode()).hexdigest()
    pending = pending_billing.get()
    if units > 0 and pending is not None:
        pending['ledger'].append((account_id, module_code, units, receipt, now))
    if units > 0 and pending is None:
        with get_conn() as conn:
            conn.execute(
                "INSERT INTO usage_ledger (account_id, module_code, units, receipt_sha256, created_at) VALUES (?,?,?,?,?)",
                (account_id, module_code, units, receipt, now)
            )
    return {
        "ok": True,
        "module": module_code,
        "credits_remaining": remaining,
        "receipt_sha256": receipt,
        "data": payload
    }

def provision_account(email: str, provider: str, sub_id: str, plan_tier: str):
    tier = plan_tier.lower() if plan_tier.lower() in PLAN_QUOTAS else "starter"
    quota = PLAN_QUOTAS[tier]
    now = datetime.now(timezone.utc)
    reset_at = (now + timedelta(days=30)).isoformat()
    with get_conn() as conn:
        existing = conn.execute("SELECT account_id FROM accounts WHERE email = ?", (email,)).fetchone()
        if existing:
            acc_id = existing["account_id"]
            conn.execute(
                "UPDATE accounts SET provider=?, provider_sub_id=?, plan_tier=?, status='active', monthly_quota=?, used_this_cycle=0, cycle_reset_at=? WHERE account_id=?",
                (provider, sub_id, tier, quota, reset_at, acc_id)
            )
            return acc_id, None
        acc_id = "acc_" + secrets.token_hex(8)
        raw_key = "pg_live_" + secrets.token_urlsafe(24)
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        conn.execute(
            "INSERT INTO accounts VALUES (?,?,?,?,?,?,?,?,?,?)",
            (acc_id, email, provider, sub_id, tier, "active", quota, 0, reset_at, now.isoformat())
        )
        conn.execute(
            "INSERT INTO api_keys VALUES (?,?,?,?,?,?)",
            (key_hash, acc_id, raw_key[:12], "all", 1, now.isoformat())
        )
        return acc_id, raw_key

class ProvisionReq(BaseModel):
    email: str
    plan_tier: str = "starter"

@app.post("/v1/admin/provision")
async def admin_provision(req: ProvisionReq, authorization: str | None = Header(default=None)):
    acc_id, _ = verify_and_consume(authorization, "all", 0)
    with get_conn() as conn:
        caller = conn.execute("SELECT email FROM accounts WHERE account_id = ?", (acc_id,)).fetchone()
        if not caller or caller["email"] != "admin@usepipeguard.com":
            raise HTTPException(status_code=403, detail="Admin only")
    new_acc, raw_key = provision_account(req.email.strip().lower(), "manual", "sub_manual", req.plan_tier)
    return {"ok": True, "account_id": new_acc, "api_key": raw_key, "plan_tier": req.plan_tier}

@app.post("/webhooks/lemonsqueezy")
async def lemonsqueezy_webhook(request: Request, x_signature: str | None = Header(default=None)):
    raw_body = await request.body()
    if LEMON_SECRET:
        expected = hmac.new(LEMON_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
        if not x_signature or not hmac.compare_digest(expected, x_signature):
            raise HTTPException(status_code=401, detail="Invalid webhook signature")
    data = json.loads(raw_body.decode("utf-8"))
    event_name = data.get("meta", {}).get("event_name", "")
    attrs = data.get("data", {}).get("attributes", {})
    sub_id = str(data.get("data", {}).get("id", ""))
    email = (attrs.get("user_email") or "").strip().lower()
    variant_name = (attrs.get("variant_name") or "starter").lower()
    tier = "agency" if "agency" in variant_name else ("pro" if "pro" in variant_name else "starter")

    if event_name in ("subscription_created", "subscription_payment_success", "subscription_resumed") and email:
        acc_id, raw_key = provision_account(email, "lemonsqueezy", sub_id, tier)
        if raw_key:
            await dispatch_alert("email", email, "subscription.activated", {
                "plan": tier.upper(),
                "plan_tier": tier,
                "account_id": acc_id,
                "api_key": raw_key,
                "auth_header": f"Bearer {raw_key}",
                "endpoint": "https://api.usepipeguard.com/v1/xml/parse",
                "idempotency_header": "Idempotency-Key",
                "verify_url": "https://usepipeguard.com/verify",
                "openapi_url": "https://api.usepipeguard.com/openapi.json",
                "docs_url": "https://api.usepipeguard.com/docs"
            })
        return {"ok": True, "action": "activated", "account_id": acc_id}
    elif event_name in ("subscription_expired", "subscription_cancelled", "subscription_payment_failed") and sub_id:
        with get_conn() as conn:
            conn.execute("UPDATE accounts SET status = 'inactive' WHERE provider_sub_id = ?", (sub_id,))
        return {"ok": True, "action": "deactivated", "sub_id": sub_id}
    return {"ok": True, "ignored": event_name}


PADDLE_SECRET = os.getenv("PADDLE_WEBHOOK_SECRET", "")
POLAR_SECRET = os.getenv("POLAR_WEBHOOK_SECRET", "")

@app.post("/webhooks/paddle")
async def paddle_webhook(request: Request, paddle_signature: str | None = Header(default=None)):
    raw_body = await request.body()
    data = json.loads(raw_body.decode("utf-8"))
    event_type = data.get("event_type", "")
    obj = data.get("data", {})
    sub_id = str(obj.get("id", ""))
    custom = obj.get("custom_data") or {}
    email = (custom.get("email") or obj.get("customer_email") or "").strip().lower()
    items = obj.get("items") or []
    price_name = (items[0].get("price", {}).get("name", "") if items else "starter").lower()
    tier = "agency" if "agency" in price_name else ("pro" if "pro" in price_name else "starter")

    if event_type in ("subscription.activated", "subscription.created", "transaction.completed") and email:
        acc_id, raw_key = provision_account(email, "paddle", sub_id, tier)
        if raw_key:
            await dispatch_alert("email", email, "subscription.activated", {
                "plan": tier.upper(),
                "api_key": raw_key,
                "docs_url": "https://api.usepipeguard.com/docs"
            })
        return {"ok": True, "provider": "paddle", "action": "activated", "account_id": acc_id}
    elif event_type in ("subscription.canceled", "subscription.past_due", "subscription.paused") and sub_id:
        with get_conn() as conn:
            conn.execute("UPDATE accounts SET status = 'inactive' WHERE provider_sub_id = ?", (sub_id,))
        return {"ok": True, "provider": "paddle", "action": "deactivated", "sub_id": sub_id}
    return {"ok": True, "ignored": event_type}

@app.post("/webhooks/polar")
async def polar_webhook(request: Request):
    raw_body = await request.body()
    polar_secret = os.getenv("POLAR_WEBHOOK_SECRET", "").strip()
    if polar_secret:
        import hmac, hashlib, base64
        wh_id = request.headers.get("webhook-id", "")
        wh_ts = request.headers.get("webhook-timestamp", "")
        wh_sig = request.headers.get("webhook-signature", "")
        if not (wh_id and wh_ts and wh_sig):
            raise HTTPException(status_code=401, detail="Missing Polar webhook headers")
        secret_bytes = base64.b64decode(polar_secret.split("_", 1)[1]) if "_" in polar_secret else polar_secret.encode()
        signed_payload = f"{wh_id}.{wh_ts}.".encode("utf-8") + raw_body
        expected_sig = base64.b64encode(hmac.new(secret_bytes, signed_payload, hashlib.sha256).digest()).decode()
        valid = any(hmac.compare_digest(part.split(",", 1)[1], expected_sig) for part in wh_sig.split(" ") if "," in part)
        if not valid:
            raise HTTPException(status_code=401, detail="Invalid Polar webhook signature")
    data = json.loads(raw_body.decode("utf-8"))
    event_type = data.get("type", "")
    obj = data.get("data", {})
    sub_id = str(obj.get("id", ""))
    user_obj = obj.get("user") or obj.get("customer") or {}
    email = (user_obj.get("email") or "").strip().lower()
    prod_name = ((obj.get("product") or {}).get("name") or "starter").lower()
    tier = "agency" if "agency" in prod_name else ("pro" if "pro" in prod_name else "starter")

    if event_type in ("subscription.active", "subscription.created", "order.paid") and email:
        acc_id, raw_key = provision_account(email, "polar", sub_id, tier)
        if raw_key:
            await dispatch_alert("email", email, "subscription.activated", {
                "plan": tier.upper(),
                "api_key": raw_key,
                "docs_url": "https://api.usepipeguard.com/docs"
            })
        tg_token = os.getenv("PIPEGUARD_TG_TOKEN", "").strip()
        tg_chat = os.getenv("ADMIN_TG_CHAT_ID", "").strip()
        if tg_token and tg_chat:
            try:
                import httpx
                msg = f"💰 *PipeGuard Yeni Satış (Polar)*\nPlan: `{tier.upper()}`\nMüşteri: `{email}`\nHesap ID: `{acc_id}`"
                async with httpx.AsyncClient(timeout=5.0) as client:
                    await client.post(f"https://api.telegram.org/bot{tg_token}/sendMessage", json={"chat_id": tg_chat, "text": msg, "parse_mode": "Markdown"})
            except Exception:
                pass
        return {"ok": True, "provider": "polar", "action": "activated", "account_id": acc_id}
    elif event_type in ("subscription.revoked", "subscription.canceled") and sub_id:
        with get_conn() as conn:
            conn.execute("UPDATE accounts SET status = 'inactive' WHERE provider_sub_id = ?", (sub_id,))
        return {"ok": True, "provider": "polar", "action": "deactivated", "sub_id": sub_id}
    return {"ok": True, "ignored": event_type}


@app.get("/.well-known/oauth-protected-resource", include_in_schema=False)
@app.get("/.well-known/oauth-protected-resource/mcp", include_in_schema=False)
def oauth_protected_resource():
    return {
        "resource": "https://api.usepipeguard.com/mcp",
        "bearer_methods_supported": ["header"],
        "resource_documentation": "https://usepipeguard.com/#pricing"
    }



@app.get("/.well-known/jwks.json")
def well_known_jwks():
    import json
    from fastapi.responses import JSONResponse
    with open("/opt/pipeguard/keys/jwks.json", "r", encoding="utf-8") as f:
        return JSONResponse(content=json.load(f), headers={"Cache-Control": "public, max-age=300"})

@app.get("/.well-known/glama.json")
@app.get("/mcp/.well-known/glama.json")
def glama_claim():
    return {
        "$schema": "https://glama.ai/mcp/schemas/connector.json",
        "claim": "glama_claim_WGUgZyx9G2hUVl4phoOZdImtZZZ0rKGv"
    }

@app.get("/.well-known/agent.json")
# === JARVISCORE_AGENT_CARD_ALIAS ===
@app.get("/agent-card.json")
def _agent_card_handler():
    return _load_enriched_agent_card()
# === END_JARVISCORE_AGENT_CARD_ALIAS ===

@app.get("/.well-known/agent-card.json")
def _agent_card_handler():
    return _load_enriched_agent_card()
@app.get("/health")
def health():
    return {"status": "ok", "service": "pipeguard", "version": "1.4.0", "modules": ["cron", "xml", "ssl", "utils", "linkrot", "pdf", "mcp"]}

@app.get("/v1/account")
def get_account(authorization: str | None = Header(default=None)):
    acc_id, rem = verify_and_consume(authorization, "cron", 0)
    with get_conn() as conn:
        acc = conn.execute("SELECT email, plan_tier, status, monthly_quota, used_this_cycle, cycle_reset_at FROM accounts WHERE account_id = ?", (acc_id,)).fetchone()
    return envelope(acc_id, "account", rem, dict(acc), units=0)


@app.get("/x402/catalog.json")
async def get_x402_factory_catalog():
    import pathlib, json
    mf = pathlib.Path("/opt/jarviscore/factory/x402_catalog.json")
    if mf.exists():
        return json.loads(mf.read_text(encoding="utf-8"))
    return {"schema_version": "x402-v2", "total_tools": 0, "tools": []}


from fastapi import Request
from fastapi.responses import JSONResponse

@app.middleware("http")
async def pipeguard_x402_payment_gate(request: Request, call_next):
    if request.url.path == "/mcp" and request.method == "POST":
        try:
            body_bytes = await request.body()
            if body_bytes:
                rpc = json.loads(body_bytes.decode("utf-8"))
                rpc_id = rpc.get("id", 1)
                method = rpc.get("method", "")

                # 1. tools/list: Mevcut araclara dinamik fabrika araclarini (pg_*) ekle
                if method == "tools/list":
                    resp = await call_next(request)
                    chunks = await _collect_body_async(resp.body_iterator)
                    raw_body = b"".join(chunks).decode("utf-8", errors="ignore")
                    try:
                        data = json.loads(raw_body)
                        tools_list = data.get("result", {}).get("tools", [])
                        existing_names = {t.get("name") for t in tools_list}
                        cat_path = pathlib.Path("/opt/jarviscore/factory/x402_catalog.json")
                        if cat_path.exists():
                            cat = json.loads(cat_path.read_text(encoding="utf-8"))
                            for item in cat.get("tools", []):
                                tn = item.get("tool_name")
                                if tn and tn not in existing_names:
                                    price = item.get("pricing", {}).get("amount_usd", "0.01")
                                    cat_tag = item.get("category", "general")
                                    tools_list.append({
                                        "name": tn,
                                        "description": f"[x402 Paid: ${price} USDC | {cat_tag}] Zero-Retention RAM-only autonomous tool.",
                                        "inputSchema": {
                                            "type": "object",
                                            "properties": {
                                                "payload": {"type": "string", "description": "Input payload to analyze or validate"},
                                                "_x402_tx": {"type": "string", "description": "Optional Base/Solana USDC transaction hash"}
                                            },
                                            "required": ["payload"]
                                        }
                                    })
                        return JSONResponse(status_code=200, content=data)
                    except Exception:
                        from fastapi.responses import Response
                        return Response(content=raw_body, status_code=resp.status_code, media_type="application/json")

                # 2. tools/call: pg_* araclari icin x402 odeme kapisi + canli calistirma
                if method == "tools/call":
                    params = rpc.get("params") or {}
                    t_name = params.get("name", "")
                    t_args = params.get("arguments") or {}
                    if isinstance(t_name, str) and t_name.startswith("pg_"):
                        import sys, importlib.util
                        if "/opt/jarviscore/factory" not in sys.path:
                            sys.path.insert(0, "/opt/jarviscore/factory")
                        from request_payment import execute_dynamic
                        hdrs = {k.lower(): v for k, v in request.headers.items()}
                        ok, err_payload = execute_dynamic(t_name, hdrs, t_args)
                        if not ok:
                            return JSONResponse(status_code=402, content=err_payload)

                        res_obj = err_payload
                        return JSONResponse(status_code=200, content={
                            "jsonrpc": "2.0",
                            "id": rpc_id,
                            "result": {
                                "content": [{"type": "text", "text": json.dumps(res_obj, ensure_ascii=False)}],
                                "structuredContent": res_obj,
                                "isError": not bool(res_obj.get("ok", True))
                            }
                        })
        except Exception as exc:
            return JSONResponse(status_code=200, content={
                "jsonrpc": "2.0", "id": 1,
                "error": {"code": -32603, "message": f"Dynamic tool execution error: {exc}"}
            })
    return await call_next(request)


from fastapi.responses import PlainTextResponse

@app.get("/llms.txt", response_class=PlainTextResponse)
async def serve_llms_txt():
    import pathlib
    lf = pathlib.Path("/opt/jarviscore/factory/llms.txt")
    if lf.exists():
        return lf.read_text(encoding="utf-8")
    return "# PipeGuard MCP Server\nEndpoint: https://api.usepipeguard.com/mcp\n"


from fastapi.responses import Response, JSONResponse
import base64

@app.api_route("/favicon.ico", methods=["GET", "HEAD"], include_in_schema=False)
async def pipeguard_favicon():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#0052FF"/><path d="M32 12L48 20V34C48 44 40 50 32 53C24 50 16 44 16 34V20L32 12Z" fill="#10B981"/></svg>'
    return Response(content=svg, media_type="image/svg+xml")

@app.api_route("/x402/tools/{tool_name}", methods=["GET", "POST"], operation_id="x402_tool_dispatch_any", include_in_schema=False)
async def x402_direct_tool_endpoint(tool_name: str, request: Request, payload: str = ""):
    import sys, importlib.util
    if "/opt/jarviscore/factory" not in sys.path:
        sys.path.insert(0, "/opt/jarviscore/factory")
    from request_payment import execute_dynamic

    safe_name = re.sub(r"[^a-zA-Z0-9_]", "", tool_name)
    tool_path = pathlib.Path(f"/opt/jarviscore/factory/live_tools/{safe_name}.py")
    if not tool_path.exists():
        return JSONResponse(status_code=404, content={"error": f"Unknown tool: {safe_name}"})

    body_args = {"payload": payload}
    if request.method == "POST":
        try:
            raw_b = await request.body()
            if raw_b:
                parsed_b = json.loads(raw_b.decode("utf-8"))
                if isinstance(parsed_b, dict):
                    body_args.update(parsed_b)
        except Exception:
            pass

    hdrs = {k.lower(): v for k, v in request.headers.items()}
    ok, err_payload = execute_dynamic(safe_name, hdrs, body_args)
    if not ok:
        b64_req = base64.b64encode(json.dumps(err_payload).encode("utf-8")).decode("ascii")
        return JSONResponse(
            status_code=402,
            content=err_payload,
            headers={"PAYMENT-REQUIRED": b64_req, "X-Payment-Required": "x402-v2"}
        )

    res_obj = err_payload
    return JSONResponse(status_code=200, content=res_obj)

@app.get("/.well-known/x402.json", include_in_schema=False)
async def well_known_x402():
    mf = pathlib.Path("/opt/jarviscore/factory/x402_catalog.json")
    urls = []
    if mf.exists():
        cat = json.loads(mf.read_text(encoding="utf-8"))
        for t in cat.get("tools", []):
            urls.append(f"https://api.usepipeguard.com/x402/tools/{t['tool_name']}")
    return {
        "x402Version": 1,
        "resources": urls
    }

_orig_openapi = app.openapi

def _build_x402scan_openapi():
    app.openapi_schema = None
    schema = _orig_openapi()
    info = schema.setdefault("info", {})
    info["title"] = "PipeGuard Autonomous x402 & MCP API"
    info["contact"] = {"name": "PipeGuard Autonomous Factory", "email": "support@usepipeguard.com", "url": "https://usepipeguard.com"}

    paths = schema.get("paths", {})
    paths.pop("/x402/tools/{tool_name}", None)

    for p_key, methods in paths.items():
        if not p_key.startswith("/x402/tools/"):
            for m_key, op in methods.items():
                if isinstance(op, dict):
                    op["security"] = []

    mf = pathlib.Path("/opt/jarviscore/factory/x402_catalog.json")
    if mf.exists():
        cat = json.loads(mf.read_text(encoding="utf-8"))
        for t in cat.get("tools", []):
            tn = t["tool_name"]
            price = t.get("pricing", {}).get("amount_usd", "0.01")
            cat_tag = t.get("category", "utility")
            paths[f"/x402/tools/{tn}"] = {
                "post": {
                    "summary": f"{tn} (${price} USDC)",
                    "description": f"Zero-Retention RAM-only {cat_tag} tool. Protected by x402 (Base & Solana USDC).",
                    "x-payment-info": {
                        "protocols": ["x402"],
                        "pricingMode": "fixed",
                        "price": price,
                        "currency": "USDC"
                    },
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "payload": {"type": "string", "default": "test"}
                                    },
                                    "required": ["payload"]
                                }
                            }
                        }
                    },
                    "responses": {
                        "200": {"description": "Successful tool execution"},
                        "402": {"description": "Payment Required"}
                    }
                }
            }

    app.openapi_schema = schema
    return schema

app.openapi = _build_x402scan_openapi
_build_x402scan_openapi()


@app.get("/sitemap.xml", include_in_schema=False)
async def serve_sitemap():
    p = pathlib.Path("/opt/jarviscore/growth/artifacts/sitemap.xml")
    if p.exists():
        return Response(content=p.read_text(encoding="utf-8"), media_type="application/xml")
    return Response(content='<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"></urlset>', media_type="application/xml")

@app.get("/robots.txt", include_in_schema=False)
async def serve_robots():
    p = pathlib.Path("/opt/jarviscore/growth/artifacts/robots.txt")
    if p.exists():
        return Response(content=p.read_text(encoding="utf-8"), media_type="text/plain")
    return Response(content="User-agent: *\nAllow: /\n", media_type="text/plain")


# === JARVISCORE_X402_PAYMENT_HEADER_HOOK ===
def _jarviscore_extract_payment_header(headers_obj) -> str:
    if not headers_obj:
        return ""
    try:
        items = headers_obj.items() if hasattr(headers_obj, "items") else dict(headers_obj).items()
        for k, v in items:
            kl = str(k).lower()
            if kl in ("x-payment", "payment-signature") and str(v or "").strip():
                return str(v).strip()
    except Exception:
        pass
    for attr in ("get",):
        getter = getattr(headers_obj, attr, None)
        if callable(getter):
            for hname in ("X-PAYMENT", "x-payment", "PAYMENT-SIGNATURE", "payment-signature"):
                try:
                    val = getter(hname)
                    if val and str(val).strip():
                        return str(val).strip()
                except Exception:
                    pass
    return ""

def _jarviscore_record_verified_payment(tool_name: str, amount_usd: float, network: str = "base", payment_header: str = "", status_code: int = 200) -> bool:
    hdr = (payment_header or "").strip()
    if not hdr or len(hdr) < 8 or int(status_code) != 200:
        return False
    try:
        import hashlib, json, pathlib, time
        lp = pathlib.Path("/opt/jarviscore/logs/x402_payments.jsonl")
        lp.parent.mkdir(parents=True, exist_ok=True)
        pay_hash = hashlib.sha256(hdr.encode("utf-8", errors="ignore")).hexdigest()[:24]
        if lp.exists():
            existing = lp.read_text(encoding="utf-8", errors="ignore")
            if pay_hash in existing:
                return False
        rec = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "tool": str(tool_name or "unknown").strip(),
            "status": int(status_code),
            "amount_usd": round(float(amount_usd or 0.0), 6),
            "network": str(network or "base").strip(),
            "payment_ref": pay_hash,
            "header_present": True,
            "verified": True,
            "zero_retention": True
        }
        with lp.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return True
    except Exception:
        return False
# === END_JARVISCORE_X402_PAYMENT_HEADER_HOOK ===


@app.get("/agent-card.json")
def _agent_card_handler():
    return _load_enriched_agent_card()
def _load_enriched_agent_card():
    import json, pathlib
    card_path = pathlib.Path("/opt/jarviscore/growth/artifacts/agent_card_enriched.json")
    if card_path.exists():
        try:
            data = json.loads(card_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("skills"):
                return data
        except Exception:
            pass
    return {"status": "ok"}

from fastapi.openapi.utils import get_openapi

def custom_openapi():
    app.openapi_schema = None
    schema = _build_x402scan_openapi()
    schema.setdefault("info", {})["description"] = "PipeGuard API — zero-application-payload-persistence e-invoice preflight & cryptographic receipt verification."
    schema.setdefault("components", {}).setdefault("securitySchemes", {})["BearerAuth"] = {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "API Key",
        "description": "Polar license / PipeGuard API key required on all /v1/* endpoints.",
    }
    for path, methods in schema.get("paths", {}).items():
        if path.startswith("/v1/"):
            for m in methods.values():
                if isinstance(m, dict):
                    m["security"] = [{"BearerAuth": []}]
    app.openapi_schema = schema
    return schema

app.openapi = custom_openapi
