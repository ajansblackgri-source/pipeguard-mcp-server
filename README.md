# PipeGuard MCP Server

[![pipeguard-mcp-server MCP server – quality and maintenance score on Glama](https://glama.ai/mcp/servers/ajansblackgri-source/pipeguard-mcp-server/badges/card.svg)](https://glama.ai/mcp/servers/ajansblackgri-source/pipeguard-mcp-server)

<a href="https://mcprush.com/to/pipeguard-mcp-server?ref=badge"><img width="380" height="200" src="https://mcprush.com/badge/pipeguard-mcp-server/card.svg" alt="PipeGuard MCP server" /></a>

Standalone, zero-retention Model Context Protocol (MCP) server for parsing and validating e-invoice XML standards (**Peppol BIS Billing 3.0**, **OASIS UBL 2.1**, **Germany XRechnung 3.0**, **Italy FatturaPA**, **Turkey GIB UBL-TR 1.2**) and auditing domain **TLS/SPF/DMARC** posture directly in volatile RAM with zero disk persistence.

No external API key or cloud account is required — all XML parsing, schema validation, and DNS/TLS checks execute locally inside the MCP server process.

## Available Tools

- **`parse_ubl_invoice`**: Parses Peppol BIS 3.0, OASIS UBL 2.1, and FatturaPA XML invoices into structured JSON (header, supplier, customer, tax totals, and line items).
- **`validate_xrechnung`**: Validates German XRechnung 3.0 compliance (`CustomizationID`) and extracts mandatory `Leitweg-ID` (`cbc:BuyerReference`).
- **`parse_gib_ubltr`**: Parses Turkish GIB e-Fatura / e-Arsiv UBL-TR 1.2 documents and validates ETTN `UUID` and `TR1.2` customization rules.
- **`audit_domain_security`**: Performs live DNS `SPF`/`DMARC` and SSL/TLS certificate expiration checks for any target domain.

## Quick Start

### Run with Node.js / npx

```json
{
  "mcpServers": {
    "pipeguard": {
      "command": "npx",
      "args": ["-y", "github:ajansblackgri-source/pipeguard-mcp-server"]
    }
  }
}
