#!/usr/bin/env python3
import asyncio, json, os, sys, time
sys.path.insert(0, "/opt/pipeguard")

import redis
from db import get_conn
from alerts import dispatch_alert
from modules.cron_mod import apply_ping_db
from modules.queue_mod import REDIS_URL, PING_QUEUE_KEY, cache_rule_meta

def warm_cache():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT rule_id, interval_sec, config_json, is_enabled FROM monitors_and_rules WHERE module_code = 'cron' AND is_enabled = 1"
        ).fetchall()
        for r in rows:
            cfg = json.loads(r["config_json"])
            cache_rule_meta(r["rule_id"], int(r["interval_sec"]), int(cfg.get("grace_sec", 300)), int(r["is_enabled"]))

async def run_worker():
    warm_cache()
    r = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    while True:
        try:
            item = r.brpop(PING_QUEUE_KEY, timeout=5)
            if not item:
                continue
            _, raw_payload = item
            data = json.loads(raw_payload)
            _, recovered_alert = apply_ping_db(data["rule_id"], data["ping_ts_iso"])
            if recovered_alert:
                await dispatch_alert(recovered_alert[0], recovered_alert[1], "cron.recovered", recovered_alert[2])
        except Exception as exc:
            print(f"[worker] error: {exc}", flush=True)
            time.sleep(1)

if __name__ == "__main__":
    asyncio.run(run_worker())
