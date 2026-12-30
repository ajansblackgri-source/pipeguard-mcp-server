# PipeGuard — E-Invoice Preflight & Cryptographic Receipt API

Validate EU & Türkiye e-invoices (UBL 2.1, Peppol, XRechnung, UBL-TR) **before your ERP or AI agent acts** — with **no application-level payload persistence**, **fail-closed authentication**, and **independently verifiable Ed25519 receipts**.

- **Web & Verifier:** https://usepipeguard.com · https://usepipeguard.com/verify
- **API & OpenAPI:** https://api.usepipeguard.com/openapi.json
- **Public JWKS (Ed25519):** https://api.usepipeguard.com/.well-known/jwks.json
- **LLM / Agent Index:** https://usepipeguard.com/llms.txt

## Security & Trust Architecture
- **Fail-Closed Auth:** Protected /v1/* endpoints require Authorization: Bearer <API_KEY> and return 401 before body validation.
- **No Application-Level Payload Persistence:** Invoice, XML, IBAN, VAT, and barcode inputs are not stored by the app layer or logs.
- **Cryptographic Receipts (Ed25519 JWS):** Responses include receipt_jws, verified_by, verify_url, and retention_policy.
- **Local Browser Verification:** Verify signatures and local file SHA-256 at https://usepipeguard.com/verify without uploading files.
- **Preflight Notice:** Fast structural/field-level checks prior to ERP ingestion; not a substitute for official KoSIT/Schematron certification.

## Repository Structure
- server/ — Python/FastAPI core (app.py, receipt_signer.py, rotate_keys.py, modules/*.py).
- docs/verify.html — Browser-side Ed25519 JWS & SHA-256 verifier.
- docs/key-rotation.md — Zero-downtime Ed25519 key rotation procedure.

## Quick API Usage (curl)
```bash
curl -X POST https://api.usepipeguard.com/v1/xml/parse \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"xml_content": "<Invoice>...</Invoice>"}'
```

## Verify Receipt Locally (Python)
```python
import base64, json, urllib.request
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

def b64u_dec(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
jwks = json.loads(urllib.request.urlopen("https://api.usepipeguard.com/.well-known/jwks.json").read())
# jws = response["receipt"]["receipt_jws"]
h_b64, p_b64, s_b64 = jws.split(".")
hdr = json.loads(b64u_dec(h_b64))
jwk = next(k for k in jwks["keys"] if k["kid"] == hdr["kid"])
pub = Ed25519PublicKey.from_public_bytes(b64u_dec(jwk["x"]))
pub.verify(b64u_dec(s_b64), f"{h_b64}.{p_b64}".encode())
print("VALID RECEIPT:", json.loads(b64u_dec(p_b64)))
```

## v5.0 Idempotency, Replay & RFC 9457 Errors
- Send `Idempotency-Key` on paid `/v1/*` requests. Repeating the key within TTL returns `200 OK`, `X-Idempotency-Replayed: true`, and the original `receipt_id` without extra ledger debit.
- Errors follow RFC 9457 (`application/problem+json`), including `ERR_AUTH_MISSING_KEY` (401) and `ERR_SCHEMA_VALIDATION` (422).
- Receipts carry `receipt_id`, `ruleset_version`, `ruleset_pinned`, `mode`, and fragment-based `verify_url` (`https://usepipeguard.com/verify#kid=...&sha256=...`).


## Project contact and publications

For technical feedback and collaboration: [Samet Şiranlı (Samet Siranli)](https://tr.linkedin.com/in/samet-%C5%9Firanli-99941862).

- [PipeGuard](https://usepipeguard.com)
- [DEV Community articles](https://dev.to/ajansblackgrisource)
- [Medium articles](https://medium.com/@ajansblackgri)
- [Technical blog](docs/blog/INDEX.md)
