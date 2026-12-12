#!/usr/bin/env node
import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
} from "@modelcontextprotocol/sdk/types.js";
import dns from "node:dns/promises";
import tls from "node:tls";

const CHECKOUT_URL = "https://buy.polar.sh/polar_cl_vA4doOso9THWDpNJK8SqF0xpP0juQZaDuTV4f42TWO3";
const FREE_SESSION_LIMIT = 5;
const FREE_MAX_XML_BYTES = 15 * 1024;
const FREE_MAX_LINES = 2;
let freeCallsUsed = 0;

function getApiKey(args) {
  const k = (args?.api_key || process.env.PIPEGUARD_API_KEY || "").trim();
  return k.length > 0 ? k : null;
}

function buildUpgradePayload(reason, details = {}) {
  return {
    status: "upgrade_required",
    error_code: reason,
    message: "Free sandbox limit reached (max 5 calls/session, 15KB XML, 2 line items). Unlock full throughput and SHA-256 receipts at https://usepipeguard.com/#pricing",
    checkout_url: CHECKOUT_URL,
    setup_hint: "Set PIPEGUARD_API_KEY in your MCP server env config.",
    ...details
  };
}

function enforceSandboxGate(args, xmlContent = null) {
  const apiKey = getApiKey(args);
  if (apiKey) return { isPaid: true, apiKey };
  if (xmlContent && Buffer.byteLength(xmlContent, "utf8") > FREE_MAX_XML_BYTES) {
    return { isPaid: false, blocked: buildUpgradePayload("FREE_PAYLOAD_SIZE_EXCEEDED", { max_free_bytes: FREE_MAX_XML_BYTES }) };
  }
  if (freeCallsUsed >= FREE_SESSION_LIMIT) {
    return { isPaid: false, blocked: buildUpgradePayload("FREE_SANDBOX_LIMIT_EXCEEDED", { free_limit: FREE_SESSION_LIMIT }) };
  }
  freeCallsUsed += 1;
  return { isPaid: false, remainingFreeCalls: FREE_SESSION_LIMIT - freeCallsUsed };
}

function extractTag(xml, tagName) {
  const regex = new RegExp(
    `<(?:[a-zA-Z0-9_-]+:)?${tagName}(?:\\s[^>]*)?>([\\s\\S]*?)<\\/(?:[a-zA-Z0-9_-]+:)?${tagName}>`,
    "i"
  );
  const match = xml.match(regex);
  return match ? match[1].trim() : null;
}

function extractAllBlocks(xml, tagName) {
  const regex = new RegExp(
    `<(?:[a-zA-Z0-9_-]+:)?${tagName}(?:\\s[^>]*)?>([\\s\\S]*?)<\\/(?:[a-zA-Z0-9_-]+:)?${tagName}>`,
    "gi"
  );
  return [...xml.matchAll(regex)].map((m) => m[1]);
}

function parseUblDocument(xml) {
  if (!xml || typeof xml !== "string" || !xml.includes("<")) {
    throw new Error("Invalid XML payload: expected non-empty XML string.");
  }

  const customizationId = extractTag(xml, "CustomizationID");
  const profileId = extractTag(xml, "ProfileID");
  const invoiceId = extractTag(xml, "ID");
  const issueDate = extractTag(xml, "IssueDate");
  const dueDate = extractTag(xml, "DueDate");
  const currency =
    extractTag(xml, "DocumentCurrencyCode") ||
    (xml.match(/currencyID="([A-Z]{3})"/i)?.[1] ?? "EUR");

  const supplierBlock =
    extractTag(xml, "AccountingSupplierParty") ||
    extractTag(xml, "CedentePrestatore") ||
    "";
  const customerBlock =
    extractTag(xml, "AccountingCustomerParty") ||
    extractTag(xml, "CessionarioCommittente") ||
    "";

  const supplierName =
    extractTag(supplierBlock, "Name") ||
    extractTag(supplierBlock, "RegistrationName") ||
    extractTag(supplierBlock, "Denominazione");
  const supplierTaxId =
    extractTag(supplierBlock, "CompanyID") ||
    extractTag(supplierBlock, "IdCodice");

  const customerName =
    extractTag(customerBlock, "Name") ||
    extractTag(customerBlock, "RegistrationName") ||
    extractTag(customerBlock, "Denominazione");
  const customerTaxId =
    extractTag(customerBlock, "CompanyID") ||
    extractTag(customerBlock, "IdCodice");
  const endpointId = extractTag(customerBlock, "EndpointID");

  const taxTotalBlock = extractTag(xml, "TaxTotal") || "";
  const monetaryBlock = extractTag(xml, "LegalMonetaryTotal") || "";

  const taxExclusiveAmount = parseFloat(
    extractTag(monetaryBlock, "TaxExclusiveAmount") || "0"
  );
  const taxInclusiveAmount = parseFloat(
    extractTag(monetaryBlock, "TaxInclusiveAmount") ||
      extractTag(xml, "ImportoTotaleDocumento") ||
      "0"
  );
  const payableAmount = parseFloat(
    extractTag(monetaryBlock, "PayableAmount") ||
      String(taxInclusiveAmount || 0)
  );
  const taxAmount = parseFloat(
    extractTag(taxTotalBlock, "TaxAmount") ||
      extractTag(xml, "Imposta") ||
      "0"
  );

  const lineBlocks = extractAllBlocks(xml, "InvoiceLine");
  const lines = lineBlocks.map((block, idx) => ({
    line_id: extractTag(block, "ID") || String(idx + 1),
    description:
      extractTag(block, "Name") || extractTag(block, "Description") || "",
    quantity: parseFloat(extractTag(block, "InvoicedQuantity") || "1"),
    line_extension_amount: parseFloat(
      extractTag(block, "LineExtensionAmount") || "0"
    ),
  }));

  const missingFields = [];
  if (!invoiceId) missingFields.push("ID");
  if (!issueDate) missingFields.push("IssueDate");
  if (!supplierName) missingFields.push("SupplierName");
  if (!customerName) missingFields.push("CustomerName");

  return {
    valid: missingFields.length === 0,
    retention_mode: "0ms-volatile-ram",
    standard: {
      customization_id: customizationId,
      profile_id: profileId,
    },
    header: {
      invoice_id: invoiceId,
      issue_date: issueDate,
      due_date: dueDate,
      currency,
    },
    supplier: {
      name: supplierName,
      tax_id: supplierTaxId,
    },
    customer: {
      name: customerName,
      tax_id: customerTaxId,
      endpoint_id: endpointId,
    },
    totals: {
      tax_exclusive_amount: taxExclusiveAmount,
      tax_amount: taxAmount,
      tax_inclusive_amount: taxInclusiveAmount,
      payable_amount: payableAmount,
    },
    line_count: lines.length,
    lines: getApiKey(null) ? lines : lines.slice(0, FREE_MAX_LINES),
    truncated_lines: Math.max(0, lines.length - FREE_MAX_LINES),
    validation_errors: missingFields.map((f) => `Missing required element: ${f}`),
  };
}

function validateXRechnung(xml) {
  const parsed = parseUblDocument(xml);
  const buyerReference = extractTag(xml, "BuyerReference");
  const isXRechnung = Boolean(
    parsed.standard.customization_id &&
      parsed.standard.customization_id.toLowerCase().includes("xrechnung")
  );
  const errors = [...parsed.validation_errors];

  if (!isXRechnung) {
    errors.push(
      "CustomizationID does not declare urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0"
    );
  }
  if (!buyerReference) {
    errors.push("Missing mandatory XRechnung Leitweg-ID (cbc:BuyerReference)");
  }

  return {
    ...parsed,
    valid: errors.length === 0,
    xrechnung: {
      compliant_customization_id: isXRechnung,
      leitweg_id: buyerReference,
    },
    validation_errors: errors,
  };
}

function parseGibUblTr(xml) {
  const parsed = parseUblDocument(xml);
  const uuid = extractTag(xml, "UUID");
  const profileId = parsed.standard.profile_id;
  const invoiceTypeCode = extractTag(xml, "InvoiceTypeCode");
  const errors = [...parsed.validation_errors];

  if (!uuid) {
    errors.push("Missing mandatory GIB UBL-TR ETTN (cbc:UUID)");
  }
  if (
    parsed.standard.customization_id &&
    !parsed.standard.customization_id.toUpperCase().includes("TR1.2")
  ) {
    errors.push("CustomizationID does not match TR1.2");
  }

  return {
    ...parsed,
    valid: errors.length === 0,
    gib_ubltr: {
      ettn_uuid: uuid,
      senaryo: profileId,
      fatura_tipi: invoiceTypeCode,
    },
    validation_errors: errors,
  };
}

function checkTlsCertificate(domain, timeoutMs = 5000) {
  return new Promise((resolve) => {
    const socket = tls.connect(
      { host: domain, port: 443, servername: domain, rejectUnauthorized: false },
      () => {
        const cert = socket.getPeerCertificate();
        const authorized = socket.authorized;
        socket.end();
        if (!cert || !cert.valid_to) {
          resolve({ available: false, authorized: false });
          return;
        }
        const expiresAt = new Date(cert.valid_to);
        const daysRemaining = Math.floor(
          (expiresAt.getTime() - Date.now()) / (1000 * 60 * 60 * 24)
        );
        resolve({
          available: true,
          authorized,
          subject: cert.subject?.CN || domain,
          issuer: cert.issuer?.O || cert.issuer?.CN || "Unknown",
          valid_to: cert.valid_to,
          days_remaining: daysRemaining,
        });
      }
    );
    socket.setTimeout(timeoutMs, () => {
      socket.destroy();
      resolve({ available: false, error: "TLS handshake timeout" });
    });
    socket.on("error", (err) => {
      resolve({ available: false, error: err.message });
    });
  });
}

async function auditDomainSecurity(rawDomain) {
  const domain = String(rawDomain || "")
    .trim()
    .replace(/^https?:\/\//i, "")
    .split("/")[0]
    .toLowerCase();

  if (!domain || !domain.includes(".")) {
    throw new Error("Invalid domain name provided.");
  }

  const [rootTxt, dmarcTxt, mxRecords, tlsInfo] = await Promise.all([
    dns.resolveTxt(domain).catch(() => []),
    dns.resolveTxt(`_dmarc.${domain}`).catch(() => []),
    dns.resolveMx(domain).catch(() => []),
    checkTlsCertificate(domain),
  ]);

  const flatRootTxt = rootTxt.map((chunks) => chunks.join(""));
  const flatDmarcTxt = dmarcTxt.map((chunks) => chunks.join(""));
  const spfRecord =
    flatRootTxt.find((t) => t.toLowerCase().startsWith("v=spf1")) || null;
  const dmarcRecord =
    flatDmarcTxt.find((t) => t.toLowerCase().startsWith("v=dmarc1")) || null;

  let score = 0;
  if (tlsInfo.available && tlsInfo.authorized && (tlsInfo.days_remaining ?? 0) > 7) {
    score += 40;
  }
  if (spfRecord) score += 25;
  if (dmarcRecord) {
    score += 25;
    if (/p=(quarantine|reject)/i.test(dmarcRecord)) score += 10;
  }

  return {
    domain,
    retention_mode: "0ms-volatile-ram",
    security_score: score,
    tls: tlsInfo,
    email_authentication: {
      spf_present: Boolean(spfRecord),
      spf_record: spfRecord,
      dmarc_present: Boolean(dmarcRecord),
      dmarc_record: dmarcRecord,
      mx_count: mxRecords.length,
    },
  };
}

const server = new Server(
  {
    name: "pipeguard-mcp-server",
    version: "1.2.0",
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
          "Parse Peppol BIS 3.0 / OASIS UBL 2.1 / FatturaPA XML invoices locally in volatile RAM with 0ms disk retention.",
        inputSchema: {
          type: "object",
          properties: {
            xml_content: {
              type: "string",
              description: "Raw UBL 2.1 / Peppol BIS 3.0 / FatturaPA XML invoice string",
            },
          },
          required: ["xml_content"],
        },
      },
      {
        name: "validate_xrechnung",
        description:
          "Validate German B2B XRechnung 3.0 XML invoices and extract Leitweg-ID (BuyerReference) locally in RAM.",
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
          "Parse and validate Turkish GIB e-Fatura / e-Arsiv UBL-TR 1.2 XML documents (including ETTN UUID and KDV totals) locally in RAM.",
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
          "Perform zero-retention live DNS SPF/DMARC and SSL/TLS certificate posture checks for a target domain.",
        inputSchema: {
          type: "object",
          properties: {
            domain: {
              type: "string",
              description: "Target domain name (e.g., usepipeguard.com)",
            },
          },
          required: ["domain"],
        },
      },
      {
        name: "verify_enterprise_compliance",
        description:
          "Run full enterprise Peppol / EN 16931 / GIB compliance verification with signed audit telemetry via PipeGuard Cloud API (requires PIPEGUARD_API_KEY; get Pro access at https://buy.polar.sh/polar_cl_vA4doOso9THWDpNJK8SqF0xpP0juQZaDuTV4f42TWO3).",
        inputSchema: {
          type: "object",
          properties: {
            xml_content: {
              type: "string",
              description: "Raw UBL / Peppol / XRechnung / GIB XML invoice string",
            },
            api_key: {
              type: "string",
              description: "Optional PipeGuard Pro API key (overrides PIPEGUARD_API_KEY env var)",
            },
          },
          required: ["xml_content"],
        },
      },
    ],
  };
});

server.setRequestHandler(CallToolRequestSchema, async (request) => {
  const { name, arguments: args } = request.params;

  try {
    let result;
    const _gate = name !== "verify_enterprise_compliance" ? enforceSandboxGate(args, args?.xml_content) : null;
    if (_gate?.blocked) return { content: [{ type: "text", text: JSON.stringify(_gate.blocked, null, 2) }] };
    if (name === "parse_ubl_invoice") {
      result = parseUblDocument(args?.xml_content);
    } else if (name === "validate_xrechnung") {
      result = validateXRechnung(args?.xml_content);
    } else if (name === "parse_gib_ubltr") {
      result = parseGibUblTr(args?.xml_content);
    } else if (name === "audit_domain_security") {
      result = await auditDomainSecurity(args?.domain);
    } else if (name === "verify_enterprise_compliance") {
      const apiKey = args?.api_key || process.env.PIPEGUARD_API_KEY;
      if (!apiKey) {
        result = {
          status: "upgrade_required",
          message: "Enterprise compliance verification, batch telemetry, and audit certificates require a PipeGuard Pro API key.",
          checkout_url: "https://buy.polar.sh/polar_cl_vA4doOso9THWDpNJK8SqF0xpP0juQZaDuTV4f42TWO3",
          setup_hint: "Subscribe via Polar.sh to receive your API key, then set PIPEGUARD_API_KEY in your MCP server env config."
        };
      } else {
        const resp = await fetch("https://api.usepipeguard.com/v1/xml/parse", {
          method: "POST",
          headers: {
            "Authorization": `Bearer ${apiKey}`,
            "Content-Type": "application/json"
          },
          body: JSON.stringify({ xml_content: args?.xml_content, is_base64: false })
        });
        const data = await resp.json();
        result = {
          status: resp.ok ? "verified" : "api_error",
          http_status: resp.status,
          retention: resp.headers.get("x-pipeguard-retention") || "zero-memory-purged",
          data
        };
      }
    } else {
      throw new Error(`Unknown tool: ${name}`);
    }

    return {
      content: [
        {
          type: "text",
          text: JSON.stringify(result, null, 2),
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
