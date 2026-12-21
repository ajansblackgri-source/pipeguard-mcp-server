import base64
import hashlib
import json
import os
import time
from typing import Any, Dict, Optional
from cryptography.hazmat.primitives import serialization

KEY_PATH = "/opt/pipeguard/keys/ed25519_private.pem"
JWKS_PATH = "/opt/pipeguard/keys/jwks.json"
ISSUER = "https://api.usepipeguard.com"
RULESET_VERSION = "v1.0.0"

def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

def _load_key_and_kid():
    with open(KEY_PATH, "rb") as f:
        priv = serialization.load_pem_private_key(f.read(), password=None)
    with open(JWKS_PATH, "r", encoding="utf-8") as f:
        jwks = json.load(f)
    kid = jwks["keys"][0]["kid"]
    return priv, kid

def sign_receipt(
    payload_bytes: bytes,
    verdict: str,
    check_type: str = "verify",
    extra: Optional[Dict[str, Any]] = None,
    ttl_seconds: int = 300,
) -> Dict[str, Any]:
    priv, kid = _load_key_and_kid()
    now = int(time.time())
    digest = hashlib.sha256(payload_bytes).hexdigest()

    header = {"alg": "EdDSA", "typ": "JWT", "kid": kid}
    claims: Dict[str, Any] = {
        "iss": ISSUER,
        "iat": now,
        "nbf": now - 30,
        "exp": now + ttl_seconds,
        "payload_sha256": digest,
        "check_type": check_type,
        "ruleset": RULESET_VERSION,
        "verdict": verdict,
        "zero_disk": True,
    }
    if extra:
        claims.update(extra)

    h_b64 = _b64u(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64u(json.dumps(claims, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig_b64 = _b64u(priv.sign(signing_input))
    jws = f"{h_b64}.{p_b64}.{sig_b64}"

    return {
        "kid": kid,
        "alg": "EdDSA",
        "payload_sha256": digest,
        "ruleset": RULESET_VERSION,
        "receipt_jws": jws,
        "jwks_url": f"{ISSUER}/.well-known/jwks.json",
        "verified_by": "PipeGuard Cryptographic Receipt Service (usepipeguard.com)",
        "verify_url": f"https://usepipeguard.com/verify?kid={kid}&sha256={digest}",
        "retention_policy": "no-application-payload-persistence",
    }
