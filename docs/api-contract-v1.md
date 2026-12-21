# PipeGuard API v1.0 Contract (Frozen)

## Endpoint
`POST https://api.usepipeguard.com/v1/verify`

## Request Headers
- `Content-Type: application/json` (Zorunlu)
- `Authorization: Bearer <API_KEY>` (Zorunlu)
- `Idempotency-Key: <UUIDv4>` (Zorunlu)
- `X-PipeGuard-Ruleset: 2026.12.1` (Opsiyonel)

## Response Headers
- `X-PipeGuard-Status: VERIFIED | REJECTED | GUARD_INTERVENED_FAIL_CLOSED`
- `X-PipeGuard-Ruleset: 2026.12.1`
- `X-PipeGuard-Latency-Ms: <ms>`
- `X-PipeGuard-Receipt-Kid: pg-ed25519-2026-12`
- `X-PipeGuard-Zero-Retention: true`

## Public Key Endpoint (JWKS)
`GET https://api.usepipeguard.com/.well-known/jwks.json`
