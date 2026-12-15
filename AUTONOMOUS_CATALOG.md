# PipeGuard Autonomous Zero-Retention MCP & x402 Server

![x402-v2](https://img.shields.io/badge/Protocol-x402--v2-0052FF?style=flat-square) ![Base USDC](https://img.shields.io/badge/Network-Base_Mainnet_USDC-0052FF?style=flat-square) ![Solana USDC](https://img.shields.io/badge/Network-Solana_Mainnet_USDC-14F195?style=flat-square) ![Zero Retention](https://img.shields.io/badge/Storage-RAM--Only_Zero--Retention-10B981?style=flat-square)

Autonomous, zero-retention (RAM-only, 0ms disk storage) Model Context Protocol (MCP) server offering real-time security auditing, multi-chain EVM/Solana telemetry, and UBL 2.1 / Peppol XML compliance tools via multi-chain USDC micropayments.

## Live Discovery Endpoints
- **MCP JSON-RPC Endpoint:** `https://api.usepipeguard.com/mcp`
- **x402 v2 Live Catalog:** `https://api.usepipeguard.com/x402/catalog.json`
- **Well-Known Discovery:** `https://api.usepipeguard.com/.well-known/x402.json`
- **LLM / Agent Index:** `https://api.usepipeguard.com/llms.txt`
- **Last Updated (UTC):** `2026-12-15T23:10:42Z`

## Quick MCP Client Configuration
```json
{
  "mcpServers": {
    "pipeguard-x402": {
      "url": "[https://api.usepipeguard.com/mcp](https://api.usepipeguard.com/mcp)"
    }
  }
}
```

## Live Paid Tools Catalog
| Tool Name | Category | Price (USDC) | Networks | Retention |
| :--- | :--- | :--- | :--- | :--- |
| `pg_hackernews_cvs_s_mandatory_pres_3603` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_hackernews_openpilot_1_0_https_5534` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_multi_chain_ba_dc40` | `defi-quant` | `$0.05 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_51d6` | `security-privacy` | `$0.03 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_7ad7` | `compliance-xml` | `$0.03 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_c2d3` | `security-privacy` | `$0.03 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_f56b` | `security-privacy` | `$0.03 USDC` | Base + Solana | RAM-Only |

## Payment Flow (HTTP 402)
Calling any `pg_*` tool without payment returns a standard `HTTP 402 Payment Required` JSON invoice specifying Base (`eip155:8453`) and Solana USDC recipient addresses. Pass the confirmed transaction hash via the `X-PAYMENT` HTTP header or `_x402_tx` tool argument.
