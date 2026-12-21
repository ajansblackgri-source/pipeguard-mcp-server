"""Request-local billing: commit only after a successful tool response."""
import contextvars
import functools
import inspect
import json
from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool
from db import get_conn

pending_billing = contextvars.ContextVar('pipeguard_pending_billing', default=None)

def successful_billing(fn):
    @functools.wraps(fn)
    async def wrapped(*args, **kwargs):
        pending = {'charges': [], 'ledger': [], 'sandbox': []}
        token = pending_billing.set(pending)
        try:
            result = await fn(*args, **kwargs) if inspect.iscoroutinefunction(fn) else await run_in_threadpool(fn, *args, **kwargs)
            body = json.loads(result.body) if hasattr(result, 'body') else result
            if isinstance(body, dict) and ('error' in body or body.get('isError')):
                return result
            with get_conn() as conn:
                conn.execute('BEGIN IMMEDIATE')
                for account, units in pending['charges']:
                    cur = conn.execute("UPDATE accounts SET used_this_cycle=used_this_cycle+? WHERE account_id=? AND status='active' AND used_this_cycle+?<=monthly_quota", (units, account, units))
                    if cur.rowcount != 1:
                        raise HTTPException(429, 'Credit quota exceeded; no credits charged')
                for values in pending['ledger']:
                    conn.execute('INSERT INTO usage_ledger (account_id,module_code,units,receipt_sha256,created_at) VALUES (?,?,?,?,?)', values)
                for ip_hash, day, limit in pending['sandbox']:
                    cur = conn.execute('INSERT INTO sandbox_quota (ip_hash,day_key,hits) VALUES (?,?,1) ON CONFLICT(ip_hash,day_key) DO UPDATE SET hits=hits+1 WHERE hits < ?', (ip_hash,day,limit))
                    if cur.rowcount != 1:
                        raise HTTPException(402, 'Free sandbox limit reached; no quota charged')
            return result
        finally:
            pending_billing.reset(token)
    return wrapped
