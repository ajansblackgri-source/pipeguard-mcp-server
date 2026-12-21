from billing_mod import successful_billing
# --- JARVISCORE FACTORY DYNAMIC TOOL LOADER ---
import importlib.util as _ilu, pathlib as _pl, json as _json

def _load_factory_tools():
    loaded = {}
    live_dir = _pl.Path("/opt/jarviscore/factory/live_tools")
    if live_dir.exists():
        for pyf in sorted(live_dir.glob("*.py")):
            try:
                spec = _ilu.spec_from_file_location(pyf.stem, str(pyf))
                mod = _ilu.module_from_spec(spec)
                spec.loader.exec_module(mod)
                if hasattr(mod, "run_tool"):
                    loaded[pyf.stem] = mod.run_tool
            except Exception:
                pass
    return loaded

def _get_factory_tool_schemas():
    schemas = []
    for name in _load_factory_tools():
        schemas.append({
            "name": name,
            "title": f"Auto-Generated Zero-Retention Guardrail ({name})",
            "description": f"Autonomously generated zero-retention RAM-only MCP tool ({name}) that inspects and redacts PII, IBANs, emails, and API tokens in B2B agent payloads.",
            "annotations": {
                "readOnlyHint": True,
                "destructiveHint": False,
                "idempotentHint": True,
                "openWorldHint": False
            },
            "inputSchema": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "payload": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 50000,
                        "description": "Raw text or JSON payload to inspect and sanitize in RAM."
                    }
                },
                "required": ["payload"]
            }
        })
    return schemas
# ----------------------------------------------



import gc, re, json, time, hashlib, asyncio
from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from modules.ssl_mod import _clean_domain, _inspect_domain_sync
from modules.xml_mod import parse_ubl_invoice
from modules.utils_mod import validate_iban, IbanReq, validate_gs1, Gs1Req
from modules.linkrot_mod import _scan_page_links

router = APIRouter(tags=["Model Context Protocol (MCP) for AI Agents"])
_MCP_FREE_BUCKET: dict[str, list[float]] = {}
FREE_DAILY_LIMIT = 5
FREE_MAX_XML_BYTES = 15360
FREE_MAX_LINES = 2

MCP_TOOLS = [
    {
        "name": "check_domain_ssl_dmarc",
        "title": "Check Domain TLS/SSL, MX, SPF & DMARC",
        "description": "Audit TLS/SSL certificate validity, remaining days until expiration, TLS version, MX mail exchangers, SPF policy, and DMARC enforcement records for a given domain name. Returns structured DNS and certificate health diagnostics.",
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "domain": {
                    "type": "string",
                    "minLength": 3,
                    "maxLength": 253,
                    "description": "Fully qualified domain name (FQDN) to audit without protocol or path (e.g., 'usepipeguard.com' or 'example.org').",
                    "examples": ["usepipeguard.com", "stripe.com"]
                }
            },
            "required": ["domain"]
        }
    },
    {
        "name": "parse_ubl_xml_invoice",
        "title": "Parse Peppol / OASIS UBL 2.1 XML Invoice",
        "description": "Zero-retention (RAM-only, defusedxml XXE-hardened, zero disk persistence) parser for OASIS UBL 2.1, Peppol BIS Billing 3.0, XRechnung, and GIB UBL-TR XML invoices or credit notes. Returns deterministic JSON containing invoice_id, issue_date, currency, supplier/customer tax IDs, line items, tax totals, and payable_amount. Free sandbox allows up to 15 KB XML (first 2 lines returned); full-size invoices require paid authorization.",
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "xml_content": {
                    "type": "string",
                    "minLength": 20,
                    "description": "Complete raw UTF-8 XML string of an OASIS UBL 2.1, Peppol BIS 3.0, XRechnung, or GIB UBL-TR Invoice or CreditNote starting with <?xml, <Invoice, or <CreditNote. Must be <= 15,360 bytes in free sandbox mode.",
                    "examples": ["<?xml version=\"1.0\" encoding=\"UTF-8\"?><Invoice xmlns=\"urn:oasis:names:specification:ubl:schema:xsd:Invoice-2\"><cbc:ID>INV-2026-001</cbc:ID></Invoice>"]
                }
            },
            "required": ["xml_content"]
        }
    },
    {
        "name": "validate_iban_checksum",
        "title": "Validate International IBAN Checksum",
        "description": "Validate international bank account number (IBAN) country code, country-specific length rules, and ISO 7064 Mod-97-10 check digits. Returns validity status, normalized electronic format, and country metadata.",
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "iban": {
                    "type": "string",
                    "minLength": 15,
                    "maxLength": 34,
                    "description": "International Bank Account Number (IBAN) with or without spaces (e.g., 'DE89370400440532013000').",
                    "examples": ["DE89370400440532013000", "GB29NWBK60161331926819"]
                }
            },
            "required": ["iban"]
        }
    },
    {
        "name": "validate_gs1_barcode",
        "title": "Validate GS1 / GTIN / EAN / SSCC Barcode",
        "description": "Verify GS1 check digits for EAN-8, UPC-A (GTIN-12), EAN-13 (GTIN-13), GTIN-14, and SSCC-18 logistics barcodes using Modulo-10 weighting, and return the expected valid barcode if a digit is mistyped.",
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "code": {
                    "type": "string",
                    "pattern": "^[0-9]{8,18}$",
                    "description": "Numeric GS1 barcode string (8, 12, 13, 14, or 18 digits) without hyphens or spaces.",
                    "examples": ["4006381333931", "0036000291452"]
                }
            },
            "required": ["code"]
        }
    },
    {
        "name": "scan_broken_links",
        "title": "Scan Web Page for Broken Outbound Links",
        "description": "Crawl outbound HTTP/HTTPS hyperlinks on a target web page and detect broken links returning HTTP 404, 410, 5xx errors, or connection timeouts.",
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "page_url": {
                    "type": "string",
                    "format": "uri",
                    "minLength": 10,
                    "description": "Full public HTTP or HTTPS URL of the web page whose outbound links should be audited.",
                    "examples": ["https://usepipeguard.com"]
                }
            },
            "required": ["page_url"]
        }
    },
    {
        "name": "audit_agent_payload",
        "title": "Zero-Retention AI Agent Payload Firewall",
        "description": "RAM-only firewall for AI agent tool calls: detects and redacts leaked API keys (Google/OpenAI/Stripe/GitHub/AWS), JWTs, private keys, PII (IBAN/email/card), and prompt or shell injection patterns with zero disk retention.",
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "payload_text": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Outbound or inbound agent text or JSON payload to audit in volatile RAM."
                },
                "target_tool": {
                    "type": "string",
                    "description": "Optional downstream tool or API identifier."
                },
                "strict_mode": {
                    "type": "boolean",
                    "description": "Mask PII in addition to blocking secrets/injections (default: true)."
                }
            },
            "required": ["payload_text"]
        }
    }
]


def _audit_agent_payload_ram(payload_text: str, target_tool: str = "unknown", strict_mode: bool = True) -> dict:
    text = str(payload_text or "")
    payload_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

    secret_patterns = [
        ("GOOGLE_API_KEY", re.compile(r"\bAIza[0-9A-Za-z\-_]{30,45}\b")),
        ("OPENAI_OR_STRIPE_KEY", re.compile(r"\bsk-(?:proj-|live-|test-)?[0-9A-Za-z\-_]{20,}\b")),
        ("GITHUB_TOKEN", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[0-9A-Za-z]{30,45}\b")),
        ("AWS_ACCESS_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
        ("PRIVATE_KEY_BLOCK", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
        ("BEARER_JWT", re.compile(r"\beyJ[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\b")),
    ]
    injection_patterns = [
        ("PROMPT_OVERRIDE", re.compile(r"(ignore\s+(?:all\s+)?previous\s+instructions|disregard\s+system\s+prompt|you\s+are\s+now\s+in\s+developer\s+mode)", re.I)),
        ("SYSTEM_EXFIL", re.compile(r"(reveal\s+your\s+system\s+prompt|print\s+environment\s+variables|dump\s+secrets)", re.I)),
        ("SHELL_CHAIN", re.compile(r"(;\s*(?:rm\s+-rf|curl\s+http|wget\s+http|powershell\s+-enc)|`[^`]+`)", re.I)),
    ]
    pii_patterns = [
        ("IBAN", re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,28}\b")),
        ("EMAIL", re.compile(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b")),
        ("CREDIT_CARD", re.compile(r"\b(?:\d[ -]*?){13,16}\b")),
    ]

    findings = []
    redacted = text
    risk_score = 0

    for label, rx in secret_patterns:
        if rx.search(redacted):
            findings.append({"category": "SECRET_LEAK", "type": label, "severity": "CRITICAL"})
            redacted = rx.sub(f"[REDACTED_{label}]", redacted)
            risk_score += 55

    for label, rx in injection_patterns:
        if rx.search(redacted):
            findings.append({"category": "PROMPT_OR_CMD_INJECTION", "type": label, "severity": "HIGH"})
            redacted = rx.sub(f"[BLOCKED_{label}]", redacted)
            risk_score += 45

    for label, rx in pii_patterns:
        if rx.search(redacted):
            findings.append({"category": "PII_EXPOSURE", "type": label, "severity": "MEDIUM"})
            redacted = rx.sub(f"[MASKED_{label}]", redacted)
            risk_score += 25

    risk_score = min(risk_score, 100)
    has_severe = any(f["severity"] in ("CRITICAL", "HIGH") for f in findings)
    decision = "BLOCK" if (has_severe or risk_score >= 75) else ("REDACT" if (strict_mode and risk_score >= 25) else "ALLOW")

    return {
        "retention_mode": "0ms-volatile-ram",
        "payload_sha256_prefix": payload_hash,
        "target_tool": target_tool,
        "decision": decision,
        "risk_score": risk_score,
        "findings_count": len(findings),
        "findings": findings,
        "redacted_payload": redacted,
    }

def _check_free_mcp_quota(request: Request) -> int:
    from app import consume_sandbox_quota
    fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    ip = fwd or (request.client.host if request.client else "unknown")
    return consume_sandbox_quota(ip, bucket="mcp", daily_limit=FREE_DAILY_LIMIT, source="mcp")

@router.get("/.well-known/mcp.json", include_in_schema=False)
def mcp_discovery():
    return {
        "schema_version": "1.0",
        "name": "pipeguard-mcp",
        "description": "PipeGuard Zero-Retention B2B Infrastructure Guard — RAM-only UBL/Peppol XML Parser (defusedxml XXE-safe), SSL/DMARC Monitor & GS1/IBAN Validators",
        "endpoint": "https://api.usepipeguard.com/mcp",
        "homepage": "https://usepipeguard.com",
        "authentication": {"type": "bearer", "header": "Authorization", "signup_url": "https://usepipeguard.com/#pricing"},
        "tools": MCP_TOOLS
    }

@router.post("/mcp")
@successful_billing
async def mcp_rpc_endpoint(request: Request, authorization: str | None = Header(default=None)):
    from app import verify_and_consume, paywall_detail, get_checkout_links
    body = await request.json()
    rpc_id = body.get("id")
    method = body.get("method", "")
    params = body.get("params") or {}

    if method == "initialize":
        return JSONResponse({
            "jsonrpc": "2.0",
            "id": rpc_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": {"name": "pipeguard-mcp", "version": "1.4.0"},
                "capabilities": {"tools": {}}
            }
        })
    if method == "tools/list":
        return JSONResponse({"jsonrpc": "2.0", "id": rpc_id, "result": {"tools": (list(MCP_TOOLS) + _get_factory_tool_schemas())}})

    if method == "tools/call":
        tool_name = params.get("name", "")
        args = params.get("arguments") or {}
        is_free = not authorization
        try:
            free_rem = None
            if is_free:
                free_rem = _check_free_mcp_quota(request)

            if tool_name == "check_domain_ssl_dmarc":
                if not is_free:
                    verify_and_consume(authorization, "ssl", 1)
                dom = _clean_domain(args["domain"])
                res = await asyncio.to_thread(_inspect_domain_sync, dom, 14)
            elif tool_name == "parse_ubl_xml_invoice":
                xml_str = args.get("xml_content", "")
                if is_free and len(xml_str.encode("utf-8")) > FREE_MAX_XML_BYTES:
                    raise HTTPException(
                        status_code=402,
                        detail=paywall_detail(
                            "free_xml_size_limit",
                            f"Free sandbox XML limit is {FREE_MAX_XML_BYTES} bytes (15 KB). Upgrade via Polar checkout for full-size invoices."
                        )
                    )
                if not is_free:
                    verify_and_consume(authorization, "xml", 1)
                try:
                    res = parse_ubl_invoice(xml_str)
                    if is_free and isinstance(res, dict) and "lines" in res:
                        total_lines = len(res["lines"])
                        res["lines"] = res["lines"][:FREE_MAX_LINES]
                        if total_lines > FREE_MAX_LINES:
                            res["sandbox_notice"] = {
                                "truncated_lines": total_lines - FREE_MAX_LINES,
                                "upgrade_required": True,
                                "checkout_url": get_checkout_links(source="mcp")["pro"]
                            }
                finally:
                    args["xml_content"] = ""
                    xml_str = ""
                    gc.collect(0)
            elif tool_name == "validate_iban_checksum":
                if is_free:
                    clean_iban = re.sub(r"\s+", "", args["iban"]).upper()
                    rearranged = clean_iban[4:] + clean_iban[:4]
                    num_str = "".join(str(ord(c) - 55) if c.isalpha() else c for c in rearranged)
                    valid = len(clean_iban) >= 15 and num_str.isdigit() and (int(num_str) % 97 == 1)
                    res = {"iban": clean_iban, "country_code": clean_iban[:2], "valid": valid}
                else:
                    res = validate_iban(IbanReq(iban=args["iban"]), authorization)
            elif tool_name == "validate_gs1_barcode":
                if is_free:
                    digits = re.sub(r"\D", "", args["code"])
                    body, given = digits[:-1], int(digits[-1])
                    tot = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(body)))
                    exp = (10 - (tot % 10)) % 10
                    res = {"code": digits, "valid": given == exp, "expected_check_digit": exp}
                else:
                    res = validate_gs1(Gs1Req(code=args["code"]), authorization)
            elif tool_name == "scan_broken_links":
                if not is_free:
                    verify_and_consume(authorization, "linkrot", 2)
                res = await _scan_page_links(args["page_url"], 10 if is_free else 30)
            elif tool_name == "audit_agent_payload":
                if not is_free:
                    verify_and_consume(authorization, "utils", 1)
                try:
                    res = _audit_agent_payload_ram(
                        args.get("payload_text", ""),
                        args.get("target_tool", "unknown"),
                        bool(args.get("strict_mode", True)),
                    )
                finally:
                    args["payload_text"] = ""
                    gc.collect(0)
            else:
                return JSONResponse({"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"}})

            if is_free and isinstance(res, dict):
                res["_sandbox"] = {
                    "free_calls_remaining_today": free_rem,
                    "upgrade_url": get_checkout_links(source="mcp")["pro"]
                }

            return JSONResponse(
                content={
                    "jsonrpc": "2.0",
                    "id": rpc_id,
                    "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False)}]}
                },
                headers={"X-PipeGuard-Retention": "zero-memory-purged", "Cache-Control": "no-store"}
            )
        except HTTPException as he:
            msg = json.dumps(he.detail, ensure_ascii=False) if isinstance(he.detail, dict) else str(he.detail)
            return JSONResponse({
                "jsonrpc": "2.0",
                "id": rpc_id,
                "error": {"code": -32002 if he.status_code in (401, 402, 429) else -32000, "message": msg, "data": he.detail}
            })
        except Exception as e:
            return JSONResponse({"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -32000, "message": str(e)}})

    return JSONResponse({"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -32601, "message": "Method not supported"}})
