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
