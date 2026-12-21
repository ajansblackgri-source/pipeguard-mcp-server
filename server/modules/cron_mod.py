import json, secrets, hashlib
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field
from db import get_conn
from alerts import dispatch_alert
from modules.queue_mod import cache_rule_meta, get_cached_rule_meta, enqueue_ping_event

router = APIRouter(prefix="/v1/cron", tags=["Module 1: Cron Dead-Man's Switch"])

class CronCreateReq(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    interval_sec: int = Field(..., ge=60, le=2592000)
    grace_sec: int = Field(default=300, ge=30, le=86400)
    alert_channel: str = Field(default="webhook", pattern="^(webhook|telegram|email)$")
    alert_target: str = Field(..., min_length=3, max_length=300)

PLAN_RULE_LIMITS = {"starter": 5, "pro": 30, "agency": 150}

@router.post("/monitors")
def create_cron_monitor(req: CronCreateReq, authorization: str | None = Header(default=None)):
    from app import verify_and_consume, envelope
    acc_id, rem = verify_and_consume(authorization, "cron", 1)
    now = datetime.now(timezone.utc)
    with get_conn() as conn:
        acc = conn.execute("SELECT plan_tier FROM accounts WHERE account_id = ?", (acc_id,)).fetchone()
        limit = PLAN_RULE_LIMITS.get(acc["plan_tier"], 5)
        active_cnt = conn.execute(
            "SELECT COUNT(*) c FROM monitors_and_rules WHERE account_id = ? AND is_enabled = 1", (acc_id,)
        ).fetchone()["c"]
        if active_cnt >= limit:
            raise HTTPException(status_code=403, detail=f"Plan rule limit ({limit}) reached")
        rule_id = "crn_" + secrets.token_hex(8)
        next_due = (now + timedelta(seconds=req.interval_sec + req.grace_sec)).isoformat()
        cfg = json.dumps({"grace_sec": req.grace_sec, "ping_count": 0, "last_ping_at": None})
        conn.execute(
            """INSERT INTO monitors_and_rules
               (rule_id, account_id, module_code, name, target_key, config_json, alert_channel, alert_target, interval_sec, next_run_at, last_state, last_state_hash, is_enabled)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1)""",
            (rule_id, acc_id, "cron", req.name, rule_id, cfg, req.alert_channel, req.alert_target, req.interval_sec, next_due, "pending", "pending")
        )
    cache_rule_meta(rule_id, req.interval_sec, req.grace_sec, 1)
    ping_url = f"https://api.usepipeguard.com/v1/cron/ping/{rule_id}"
    return envelope(acc_id, "cron", rem, {
        "rule_id": rule_id,
        "name": req.name,
        "ping_url": ping_url,
        "interval_sec": req.interval_sec,
        "grace_sec": req.grace_sec,
        "first_deadline_utc": next_due
    })

@router.get("/monitors")
def list_cron_monitors(authorization: str | None = Header(default=None)):
    from app import verify_and_consume, envelope
    acc_id, rem = verify_and_consume(authorization, "cron", 0)
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT rule_id, name, interval_sec, next_run_at, last_state, config_json, is_enabled FROM monitors_and_rules WHERE account_id = ? AND module_code = 'cron'",
            (acc_id,)
        ).fetchall()
    items = []
    for r in rows:
        cfg = json.loads(r["config_json"])
        items.append({
            "rule_id": r["rule_id"],
            "name": r["name"],
            "interval_sec": r["interval_sec"],
            "next_run_at": r["next_run_at"],
            "last_state": r["last_state"],
            "ping_count": cfg.get("ping_count", 0),
            "last_ping_at": cfg.get("last_ping_at"),
            "enabled": bool(r["is_enabled"])
        })
    return envelope(acc_id, "cron", rem, {"monitors": items}, units=0)

def apply_ping_db(rule_id: str, now_iso: str) -> tuple[str | None, tuple | None]:
    now_dt = datetime.fromisoformat(now_iso)
    recovered_alert = None
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM monitors_and_rules WHERE rule_id = ? AND module_code = 'cron' AND is_enabled = 1",
            (rule_id,)
        ).fetchone()
        if not row:
            return None, None
        cfg = json.loads(row["config_json"])
        grace = int(cfg.get("grace_sec", 300))
        cfg["ping_count"] = int(cfg.get("ping_count", 0)) + 1
        cfg["last_ping_at"] = now_iso
        next_due = (now_dt + timedelta(seconds=int(row["interval_sec"]) + grace)).isoformat()
        was_down = row["last_state"] == "down"
        new_hash = hashlib.sha256(f"healthy:{cfg['ping_count']}".encode()).hexdigest()
        conn.execute(
            "UPDATE monitors_and_rules SET config_json = ?, next_run_at = ?, last_state = 'healthy', last_state_hash = ? WHERE rule_id = ?",
            (json.dumps(cfg), next_due, new_hash, rule_id)
        )
        cache_rule_meta(rule_id, int(row["interval_sec"]), grace, int(row["is_enabled"]))
        if was_down:
            recovered_alert = (row["alert_channel"], row["alert_target"], {
                "rule_id": rule_id,
                "name": row["name"],
                "status": "RECOVERED",
                "recovered_at_utc": now_iso,
                "next_deadline_utc": next_due
            })
    return next_due, recovered_alert

@router.api_route("/ping/{rule_id}", methods=["GET", "POST", "HEAD"], operation_id="receive_cron_ping_any")
async def receive_ping(rule_id: str, request: Request, response: Response):
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    meta = get_cached_rule_meta(rule_id)
    if meta and meta.get("is_enabled") == 1:
        if enqueue_ping_event(rule_id, now_iso):
            next_due = (now + timedelta(seconds=int(meta["interval_sec"]) + int(meta["grace_sec"]))).isoformat()
            response.headers["X-PipeGuard-Queue"] = "redis-async"
            return {"ok": True, "rule_id": rule_id, "state": "healthy", "next_deadline_utc": next_due}

    next_due, recovered_alert = apply_ping_db(rule_id, now_iso)
    if not next_due:
        raise HTTPException(status_code=404, detail="Unknown or disabled cron monitor")
    response.headers["X-PipeGuard-Queue"] = "sqlite-direct"
    if recovered_alert:
        await dispatch_alert(recovered_alert[0], recovered_alert[1], "cron.recovered", recovered_alert[2])
    return {"ok": True, "rule_id": rule_id, "state": "healthy", "next_deadline_utc": next_due}

async def check_due_cron_monitors():
    now_iso = datetime.now(timezone.utc).isoformat()
    alerts_to_send = []
    with get_conn() as conn:
        due_rows = conn.execute(
            """SELECT * FROM monitors_and_rules
               WHERE module_code = 'cron' AND is_enabled = 1 AND next_run_at IS NOT NULL AND next_run_at < ? AND last_state != 'down'""",
            (now_iso,)
        ).fetchall()
        for r in due_rows:
            cfg = json.loads(r["config_json"])
            down_hash = hashlib.sha256(f"down:{r['next_run_at']}".encode()).hexdigest()
            conn.execute(
                "UPDATE monitors_and_rules SET last_state = 'down', last_state_hash = ? WHERE rule_id = ?",
                (down_hash, r["rule_id"])
            )
            conn.execute(
                "INSERT INTO growth_signals (module_code, signal_type, summary_json, created_at) VALUES (?,?,?,?)",
                ("cron", "missed_heartbeat", json.dumps({"interval_sec": r["interval_sec"]}), now_iso)
            )
            alerts_to_send.append((r["alert_channel"], r["alert_target"], {
                "rule_id": r["rule_id"],
                "name": r["name"],
                "status": "DOWN (Missed Heartbeat)",
                "expected_by_utc": r["next_run_at"],
                "last_ping_at_utc": cfg.get("last_ping_at") or "never"
            }))
    for ch, tgt, data in alerts_to_send:
        await dispatch_alert(ch, tgt, "cron.missed", data)
