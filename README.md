# PipeGuard MCP Server

Zero-retention Model Context Protocol (MCP) server for parsing, validating, and auditing structured e-invoices (**Peppol BIS 3.0**, **XRechnung 3.0**, **FatturaPA**, **GIB UBL-TR 1.2**) and domain security postures in volatile RAM with **0ms disk storage**.

## Features

- **Zero-Data-Retention Architecture:** Payloads are processed strictly in volatile memory (RAM) and purged immediately after response serialization.
- **Multi-Standard E-Invoicing:** Deterministic XML-to-JSON conversion for OASIS UBL 2.1, Pan-European Peppol, German XRechnung, Italian SDI FatturaPA, and Turkish GIB UBL-TR 1.2.
- **Automated Domain & SSL Audit:** Real-time DNS, SPF/DMARC, and TLS certificate validation tools for AI agents.

## Available Tools

| Tool Name | Description |
| :--- | :--- |
| `parse_ubl_invoice` | Parses Peppol BIS 3.0 / UBL 2.1 XML invoices into deterministic JSON in RAM. |
| `validate_xrechnung` | Validates German B2B XRechnung 3.0 XML and extracts `Leitweg-ID`. |
| `parse_gib_ubltr` | Extracts supplier, buyer, line items, and KDV totals from Turkish GIB UBL-TR 1.2 XML. |
| `audit_domain_security` | Performs zero-retention DNS, DMARC, and SSL/TLS posture checks. |

## Claude Desktop / Cursor Configuration

Add the following configuration to your `claude_desktop_config.json` or MCP client settings:

```json
{
  "mcpServers": {
    "pipeguard": {
      "command": "npx",
      "args": ["-y", "@pipeguard/mcp-server"],
      "env": {
        "PIPEGUARD_API_KEY": "your_api_key_here",
        "PIPEGUARD_API_URL": "[https://api.usepipeguard.com](https://api.usepipeguard.com)"
      }
    }
  }
}
```

## Links

- **Website & Standards:** https://usepipeguard.com/standards
- **API Endpoint:** https://api.usepipeguard.com
