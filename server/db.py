import sqlite3, hashlib, secrets
from datetime import datetime, timezone, timedelta

DB_PATH = "/opt/pipeguard/pipeguard.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn

def init_db():
    with get_conn() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS accounts (
            account_id TEXT PRIMARY KEY,
            email TEXT UNIQUE NOT NULL,
            provider TEXT NOT NULL,
            provider_sub_id TEXT,
            plan_tier TEXT NOT NULL,
            status TEXT NOT NULL,
            monthly_quota INTEGER NOT NULL,
            used_this_cycle INTEGER DEFAULT 0,
            cycle_reset_at TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS api_keys (
            key_hash TEXT PRIMARY KEY,
            account_id TEXT NOT NULL REFERENCES accounts(account_id),
            key_prefix TEXT NOT NULL,
            scopes TEXT NOT NULL,
            is_active INTEGER DEFAULT 1,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS monitors_and_rules (
            rule_id TEXT PRIMARY KEY,
            account_id TEXT NOT NULL REFERENCES accounts(account_id),
            module_code TEXT NOT NULL,
            name TEXT NOT NULL,
            target_key TEXT NOT NULL,
            config_json TEXT NOT NULL,
            alert_channel TEXT NOT NULL,
            alert_target TEXT NOT NULL,
            interval_sec INTEGER DEFAULT 0,
            next_run_at TEXT,
            last_state TEXT DEFAULT 'pending',
            last_state_hash TEXT,
            is_enabled INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS usage_ledger (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id TEXT NOT NULL,
            module_code TEXT NOT NULL,
            units INTEGER DEFAULT 1,
            receipt_sha256 TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS growth_signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            module_code TEXT NOT NULL,
            signal_type TEXT NOT NULL,
            summary_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_rules_due ON monitors_and_rules(is_enabled, next_run_at);
        CREATE INDEX IF NOT EXISTS idx_ledger_acc ON usage_ledger(account_id, created_at);
        """)

        cur = conn.execute("SELECT account_id FROM accounts WHERE email = ?", ("admin@usepipeguard.com",)).fetchone()
        if not cur:
            now = datetime.now(timezone.utc)
            acc_id = "acc_" + secrets.token_hex(8)
            raw_key = "pg_live_" + secrets.token_urlsafe(24)
            key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
            conn.execute(
                "INSERT INTO accounts VALUES (?,?,?,?,?,?,?,?,?,?)",
                (acc_id, "admin@usepipeguard.com", "internal", "sub_root", "agency", "active", 100000, 0, (now + timedelta(days=30)).isoformat(), now.isoformat())
            )
            conn.execute(
                "INSERT INTO api_keys VALUES (?,?,?,?,?,?)",
                (key_hash, acc_id, raw_key[:12], "all", 1, now.isoformat())
            )
            print("ADMIN_API_KEY:", raw_key)
        else:
            print("DB zaten kurulu.")

if __name__ == "__main__":
    init_db()
