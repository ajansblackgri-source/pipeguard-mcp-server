import json, os
import redis

REDIS_URL = os.environ.get("PIPEGUARD_REDIS_URL", "redis://127.0.0.1:6379/0")
PING_QUEUE_KEY = "pipeguard:ping_queue"
RULE_META_PREFIX = "pipeguard:rule_meta:"

_client = None

def get_redis():
    global _client
    if _client is None:
        _client = redis.Redis.from_url(
            REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=0.25,
            socket_timeout=0.25,
        )
    return _client

def cache_rule_meta(rule_id: str, interval_sec: int, grace_sec: int, is_enabled: int = 1) -> None:
    try:
        r = get_redis()
        r.setex(
            f"{RULE_META_PREFIX}{rule_id}",
            86400,
            json.dumps({
                "interval_sec": int(interval_sec),
                "grace_sec": int(grace_sec),
                "is_enabled": int(is_enabled),
            }),
        )
    except Exception:
        pass

def get_cached_rule_meta(rule_id: str) -> dict | None:
    try:
        raw = get_redis().get(f"{RULE_META_PREFIX}{rule_id}")
        return json.loads(raw) if raw else None
    except Exception:
        return None

def enqueue_ping_event(rule_id: str, ping_ts_iso: str) -> bool:
    try:
        payload = json.dumps({"rule_id": rule_id, "ping_ts_iso": ping_ts_iso})
        get_redis().lpush(PING_QUEUE_KEY, payload)
        return True
    except Exception:
        return False
