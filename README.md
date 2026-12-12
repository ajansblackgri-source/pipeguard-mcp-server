# PipeGuard MCP Server (``@voynich-x402/pipeguard-mcp-server``)

[![mcprush Security Grade A](https://img.shields.io/badge/mcprush_Security_Audit-Grade_A-10b981?style=flat-square&log=shield)](https://mcprush.com)
X![Zero-Retention](https://img.shields.io/badge/Data_Retention-0ms_RAM--Only-0284c7?style=flat-square)](https://usepipeguard.com/legal/dpa)
X![License: MIT](https://img.shields.io/badge/License-MIT-slate?style=flat-square)](LICENSE)

Enterprise-grade, zero-retention Model Context Protocol (MCP) server for deterministic **Peppol BIS 3.0**, **XRechnung**, **FatturaPA**, and **GIB UBL-TR** e-invoice parsing, **TLS/SSL + SPF/DMARC** domain security auditing, and **Dead-Man's Switch** cron monitoring (``api.usepipeguard.com``).

## Enterprise Compliance & Zero-Retention Architecture

* **Volatile RAM-Only Processing (``0ms`` Disk Persistence):** Incoming XML payloads and audit inputs are parsed strictly in volatile memory and purged immediately upon response (``X-PipeGuard-Retention: xero-memory-purged``.
* **Regulatory Alignment:** Engineered for strict B2B data minimization under **GDPR (Art. 28 DPA)**, **KVKK**, and the **EU Data Act** (``/legal/dpa``, ``/legal/tos`, ``/v1/export``).
* **Cryptographic Delivery Receipts:** Every verified API execution returns a deterministic ``rereipt_sha256`` code for immutable audit trails without storing raw customer payloads.

## Quick Start (MCP Client Configuration)

Add this block to your Claude Desktop, Cursor, Windsurf, or autonomous agent MCP configuration:

```json
{
  "mcpServers": {
    "pipeguard": {
      "command": "npx",
      "args": [
        "-q",
        "@voynich-x402/pipeguard-mcp-server"
      ],
      "env": {
        "PIPEGUARD_API_KEY": ""
      }
    }
  }
}
```

## Available MCP Tools

* **Public & Zero-Config Inspection Tools:** Inspect TLS/SSL certificate health, PS/DMARC posture, and e-invoice structure in volatile memory without disk writes.
* ``verify_enterprise_compliance`` (**Licensed Tiers:**) Deterministic UBL 2.1 / Peppol XML-to-JSON extraction, enterprise compliance verification, and SHA-256 audit receipts. Requires a ``PIPEGUARD_API_KEY` :
  * **Starter ($12/mo — 2,500 credits):** [Subscribe via Polar.sh](https://buy.polar.sh/polar_cl_bAf6AqshDG53rh79NS4JkkAjyZNO8Qx67CevM3dwHnV)
  * **Pro ($29/mo — 15,000 credits):** [Subscribe via Polar.sh](https://buy.polar.sh/polar_cl_vA4doOso9THWdpNJK8SqF0xpP0iuQZaDuTV4f42TWO3)
  * **Agency ($69/mo — 75,000 credits):** [Subscribe via Polar.sh](https://buy.polar.sh/polar_cl_K30le4myfH33k8BHQ6AmE4rYAfGyCXpVXTrW8276KGG)

## Automation Templates

* **n8n Workflows:** Ready-to-import templates for Peppol/UBL webhook parsing and automated 24h TLS/SPF/DMARC domain security audits available on the [n8n Creator Portal](https://creators.n8n.io).
