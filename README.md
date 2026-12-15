# PipeGuard MCP Server (`@voynich-x402/pipeguard-mcp-server`)

[![mcprush Security Grade A](https://img.shields.io/badge/mcprush_Security-Grade_A-10b981?style=flat-square)](https://mcprush.com) [![Zero-Retention](https://img.shields.io/badge/Retention-0ms_Volatile_RAM-0284c7?style=flat-square)](https://usepipeguard.com/legal/dpa) [![License: MIT](https://img.shields.io/badge/License-MIT-slate?style=flat-square)](LICENSE)
[![pipeguard-mcp-server MCP server – quality and maintenance score on Glama](https://glama.ai/mcp/servers/ajansblackgri-source/pipeguard-mcp-server/badges/score.svg)](https://glama.ai/mcp/servers/ajansblackgri-source/pipeguard-mcp-server)
[![pipeguard-mcp-server MCP server – quality and maintenance score on Glama](https://glama.ai/mcp/servers/ajansblackgri-source/pipeguard-mcp-server/badges/card.svg)](https://glama.ai/mcp/servers/ajansblackgri-source/pipeguard-mcp-server)

Enterprise-grade, zero-retention MCP server for deterministic **Peppol BIS 3.0**, **XRechnung 3.0**, **FatturaPA**, and **GIB UBL-TR 1.2** e-invoice parsing, **TLS/SSL + SPF/DMARC** domain security auditing, and Dead-Man's Switch cron monitoring (`https://api.usepipeguard.com`).

## Compliance & Zero-Retention Architecture
- **Volatile RAM-Only Processing (0ms Disk Persistence):** Payloads are parsed strictly in RAM and purged immediately (`X-PipeGuard-Retention: zero-memory-purged`).
- **Regulatory Alignment:** GDPR (Art. 28 DPA), KVKK, and EU Data Act (`/legal/dpa`, `/legal/tos`, `/v1/export`).
- **Cryptographic Receipts:** Verified calls return a deterministic `receipt_sha256` hash.

## Quick Start
```json
{"mcpServers":{"pipeguard":{"command":"npx","args":["-y","@voynich-x402/pipeguard-mcp-server"],"env":{"PIPEGUARD_API_KEY":""}}}}
```

## Pricing & Sandbox Limits
- **Free Sandbox (No API Key):** Up to **5 calls/session**, **15 KB max XML**, and **first 2 invoice line items**.
- **Starter ($12/mo — 2,500 credits):** [Subscribe via Polar.sh](https://buy.polar.sh/polar_cl_bAf6AqshDG55rh79NS4JkkAjyZNO8Qx67CevM3dwHnV)
- **Pro ($29/mo — 15,000 credits):** [Subscribe via Polar.sh](https://buy.polar.sh/polar_cl_vA4doOso9THWDpNJK8SqF0xpP0juQZaDuTV4f42TWO3)
- **Agency ($69/mo — 75,000 credits):** [Subscribe via Polar.sh](https://buy.polar.sh/polar_cl_K30le4myfHz3k8BHQ6AmE4rYAfGyCXpVXTrW8276KGG)

### audit_agent_payload (Zero-Retention AI Agent Firewall)
- **Mode:** ms-volatile-ram (never writes payloads to disk)
- **Detects & Redacts:** Leaked API keys (AIza..., sk-..., ghp_..., AKIA...), JWTs, private keys, IBAN/email/card PII, and prompt/shell injection patterns prior to downstream tool calls.