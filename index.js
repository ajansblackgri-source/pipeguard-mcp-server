#!/usr/bin/env node
import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
} from "@modelcontextprotocol/sdk/types.js";

const API_URL = process.env.PIPEGUARD_API_URL || "https://api.usepipeguard.com";
const API_KEY = process.env.PIPEGUARD_API_KEY || "";

const server = new Server(
  {
    name: "pipeguard-mcp-server",
    version: "1.0.0",
  },
  {
    capabilities: {
      tools: {},
    },
  }
);

server.setRequestHandler(ListToolsRequestSchema, async () => {
  return {
    tools: [
      {
        name: "parse_ubl_invoice",
        description:
          "Parse Peppol BIS 3.0 / OASIS UBL 2.1 XML invoices into deterministic JSON in volatile RAM with 0ms disk retention.",
        inputSchema: {
          type: "object",
          properties: {
            xml_content: {
              type: "string",
              description: "Raw UBL 2.1 / Peppol BIS 3.0 XML invoice string",
            },
          },
          required: ["xml_content"],
        },
      },
      {
        name: "validate_xrechnung",
        description:
          "Validate German B2B XRechnung 3.0 XML invoices and extract Leitweg-ID in volatile RAM.",
        inputSchema: {
          type: "object",
          properties: {
            xml_content: {
              type: "string",
              description: "Raw XRechnung 3.0 XML string",
            },
          },
          required: ["xml_content"],
        },
      },
      {
        name: "parse_gib_ubltr",
        description:
          "Parse Turkish GIB e-Fatura / e-Arsiv UBL-TR 1.2 XML documents into clean JSON line items and KDV totals.",
        inputSchema: {
          type: "object",
          properties: {
            xml_content: {
              type: "string",
              description: "Raw GIB UBL-TR 1.2 XML string",
            },
          },
          required: ["xml_content"],
        },
      },
      {
        name: "audit_domain_security",
        description:
          "Perform zero-retention DNS, SPF/DMARC, and SSL/TLS posture checks for a target domain.",
        inputSchema: {
          type: "object",
          properties: {
            domain: {
              type: "string",
              description: "Target domain name (e.g., example.com)",
            },
          },
          required: ["domain"],
        },
      },
    ],
  };
});

server.setRequestHandler(CallToolRequestSchema, async (request) => {
  const { name, arguments: args } = request.params;

  try {
    const response = await fetch(`${API_URL}/v1/mcp/${name}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(API_KEY ? { Authorization: `Bearer ${API_KEY}` } : {}),
      },
      body: JSON.stringify(args || {}),
    });

    const data = await response.json();
    return {
      content: [
        {
          type: "text",
          text: JSON.stringify(data, null, 2),
        },
      ],
    };
  } catch (error) {
    return {
      isError: true,
      content: [
        {
          type: "text",
          text: `PipeGuard MCP error: ${error.message}`,
        },
      ],
    };
  }
});

async function main() {
  const transport = new StdioServerTransport();
  await server.connect(transport);
}

main().catch((err) => {
  console.error("Fatal error running PipeGuard MCP server:", err);
  process.exit(1);
});
