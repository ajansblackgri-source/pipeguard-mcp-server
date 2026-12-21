# Ed25519 Key Rotation (Zero-Downtime)

PipeGuard signs audit receipts using Ed25519 (`EdDSA`, RFC 7515 JWS) and exposes public keys at `[https://api.usepipeguard.com/.well-known/jwks.json](https://api.usepipeguard.com/.well-known/jwks.json)`.

## Active Behavior
- `receipt_signer.py` reads the active private key from `/opt/pipeguard/keys/ed25519_private.pem` (`0600`) and selects `keys[0].kid` from `/opt/pipeguard/keys/jwks.json`.
- Verification clients match the JWS header `kid` against the `keys` array in `/.well-known/jwks.json`.
- No service restart is required after rotation.

## Rotating Keys
Run: `/opt/pipeguard/venv/bin/python3 /opt/pipeguard/rotate_keys.py`

`rotate_keys.py`:
1. Archives the current private key to `/opt/pipeguard/keys/archive/ed25519_private_<UTC_TIMESTAMP>.pem` (`0600`).
2. Generates a new Ed25519 key pair and writes it atomically.
3. Prepends the new public JWK to `keys[0]` in `jwks.json` while retaining previous public keys (up to `MAX_KEYS = 3`).

## Monitoring
A 15-minute cron job monitors `/.well-known/jwks.json` and logs outages to `/var/log/pipeguard_watchdog.log`.

## Rollback
To roll back to a previous `kid`, copy the archived `.pem` file over `/opt/pipeguard/keys/ed25519_private.pem` (`0600`) and move that key entry back to `keys[0]` in `/opt/pipeguard/keys/jwks.json`.
