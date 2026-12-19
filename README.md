# PipeGuard Autonomous Zero-Retention MCP & x402 Server

![x402-v2](https://img.shields.io/badge/Protocol-x402--v2-0052FF?style=flat-square) ![Base USDC](https://img.shields.io/badge/Network-Base_Mainnet_USDC-0052FF?style=flat-square) ![Solana USDC](https://img.shields.io/badge/Network-Solana_Mainnet_USDC-14F195?style=flat-square) ![Zero Retention](https://img.shields.io/badge/Storage-RAM--Only_Zero--Retention-10B981?style=flat-square)

Autonomous, zero-retention (RAM-only, 0ms disk storage) Model Context Protocol (MCP) server offering real-time security auditing, multi-chain EVM/Solana telemetry, and UBL 2.1 / Peppol XML compliance tools via multi-chain USDC micropayments.

## Live Discovery Endpoints
- **MCP JSON-RPC Endpoint:** `https://api.usepipeguard.com/mcp`
- **x402 v2 Live Catalog:** `https://api.usepipeguard.com/x402/catalog.json`
- **Well-Known Discovery:** `https://api.usepipeguard.com/.well-known/x402.json`
- **LLM / Agent Index:** `https://api.usepipeguard.com/llms.txt`
- **Last Updated (UTC):** `2026-12-19T06:15:02Z`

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
| `pg_market_signal_multi_chain_ba_dc40` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_2f76` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_4aae` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_51d6` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_54e1` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_6f99` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_7ad7` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_8396` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_9980` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_9ec3` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_b33e` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_bce7` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_c2d3` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_c49b` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_d159` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_dca6` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_ef5c` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_efce` | `security-privacy` | `$0.03 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_f56b` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_market_signal_zero_retention_ff38` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_onchain_wallet_rpc_preflight_523b41` | `defi-quant` | `$0.05 USDC` | Base + Solana | RAM-Only |
| `pg_oss_agentrootdev_agentroot_c56a_cd0902` | `ai-agent-infra` | `$0.02 USDC` | Base + Solana | RAM-Only |
| `pg_oss_astranl_astranl_588d_bf61d4` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_oss_boowenchen_stellar_b99a_3cc926` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_oss_cainky_paycheck_d13d_891a12` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_oss_ccheez_referee_3b53_bd18b0` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_oss_founden_suprsonic_83c0_505153` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_oss_hours_plan_9328_08bf87` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_oss_hristovdimitri_kristo_c332_4eea41` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_oss_josher_base_9595_86b057` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_oss_rachikachain_radhika_2dc0_0fb394` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_oss_radarbg_radar_5e80_557288` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_oss_renqtooo_mario_f6f6_3ccc2b` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_oss_slfguardian_guardian_0e36_762fc6` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_oss_vicecityhub_vicecityhub_5a6e_6a46c6` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_oss_yaka_alphagate_fb2a_7a8b7f` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_peppol_ubl_einvoice_validator_907dc5` | `data-utility` | `$0.01 USDC` | Base + Solana | RAM-Only |
| `pg_pre_flight_domain_security_check_3e8a81` | `security-privacy` | `$0.03 USDC` | Base + Solana | RAM-Only |

## Payment Flow (HTTP 402)
Calling any `pg_*` tool without payment returns a standard `HTTP 402 Payment Required` JSON invoice specifying Base (`eip155:8453`) and Solana USDC recipient addresses. Pass the confirmed transaction hash via the `X-PAYMENT` HTTP header or `_x402_tx` tool argument.
