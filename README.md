# PipeGuard MCP Server (`voynich-x402/pipeguard-mcp-server`)

Zero-retention Model Context Protocol (MCP) server for parsing **Peppol BIS 3.0**, **XRechnung**, **FatturaPA**, and **GIB UBL-TR** e-invoices in volatile RAM with millisecond destruction (`api.usepipeguard.com`).

## Quick Start (MCP Client Configuration)

Add this block to your Claude Desktop, Cursor, Windsurf, or autonomous agent MCP configuration:

```json
{
  "mcpServers": {
    "pipeguard": {
      "command": "npx",
      "args": [
        "-y",
        "@voynich-x402/pipeguard-mcp-server"
      ],
      "env": {
        "PIPEGUARD_API_KEY": ""
      }
    }
  }
}
```

## Available Tools

* **Free Parsing & Validation Tools:** Parse and inspect Peppol BIS 3.0, XRechnung, FatturaPA, and GIB UBL-TR XML invoices in volatile memory without disk persistence.
* `verify_enterprise_compliance` (**Pro:**) Enterprise compliance verification, batch telemetry, and audit certificates. Requires a `PIPEGUARD_API_KEY` ([Subscribe via Polar.sh](https://buy.polar.sh/polar_cl_vA4doOso9THWDpNJK8SqF0xpP0juQZaDuTV4f42TWO3)).
