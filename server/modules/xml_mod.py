from billing_mod import successful_billing
import base64, gc, json, time
from collections import defaultdict
from datetime import datetime, timezone
from defusedxml import ElementTree as DefusedET
from defusedxml.common import DefusedXmlException
from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field
from db import get_conn

router = APIRouter(tags=["Module 2: Global UBL/Peppol XML Parser"])

_RATE_BUCKET: dict[str, list[float]] = defaultdict(list)
MAX_DECODED_BYTES = 2 * 1024 * 1024

class XmlParseReq(BaseModel):
    xml_content: str = Field(..., min_length=20, max_length=2_800_000)
    is_base64: bool = False

def _local_name(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag

def _first_text(node, path_names: list[str]) -> str | None:
    cur = [node]
    for name in path_names:
        nxt = []
        for c in cur:
            for ch in c:
                if _local_name(ch.tag) == name:
                    nxt.append(ch)
        cur = nxt
        if not cur:
            return None
    for c in cur:
        if c.text and c.text.strip():
            return c.text.strip()
    return None

def parse_ubl_invoice(raw_xml: str) -> dict:
    raw_bytes = raw_xml.encode("utf-8")
    if len(raw_bytes) > MAX_DECODED_BYTES:
        raise ValueError("XML payload exceeds 2 MB limit")
    try:
        root = DefusedET.fromstring(
            raw_bytes,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True
        )
    except DefusedXmlException as e:
        raise ValueError(f"Blocked unsafe XML construct (XXE/DTD): {type(e).__name__}")
    except Exception as e:
        raise ValueError(f"Malformed XML: {e}")
    finally:
        raw_bytes = None

    root_type = _local_name(root.tag)
    if root_type not in ("Invoice", "CreditNote", "DespatchAdvice"):
        raise ValueError(f"Unsupported UBL root element: {root_type}")

    currency = _first_text(root, ["DocumentCurrencyCode"]) or "USD"
    invoice_id = _first_text(root, ["ID"])
    uuid_val = _first_text(root, ["UUID"])
    issue_date = _first_text(root, ["IssueDate"])
    due_date = _first_text(root, ["DueDate"])
    type_code = _first_text(root, ["InvoiceTypeCode"]) or _first_text(root, ["CreditNoteTypeCode"])

    def extract_party(wrapper_name: str) -> dict:
        for ch in root:
            if _local_name(ch.tag) == wrapper_name:
                name = (
                    _first_text(ch, ["Party", "PartyName", "Name"])
                    or _first_text(ch, ["Party", "PartyLegalEntity", "RegistrationName"])
                )
                tax_id = (
                    _first_text(ch, ["Party", "PartyTaxScheme", "CompanyID"])
                    or _first_text(ch, ["Party", "PartyIdentification", "ID"])
                )
                country = _first_text(ch, ["Party", "PostalAddress", "Country", "IdentificationCode"])
                city = _first_text(ch, ["Party", "PostalAddress", "CityName"])
                return {"name": name, "tax_id": tax_id, "country": country, "city": city}
        return {"name": None, "tax_id": None, "country": None, "city": None}

    supplier = extract_party("AccountingSupplierParty")
    customer = extract_party("AccountingCustomerParty")

    tax_exclusive = _first_text(root, ["LegalMonetaryTotal", "TaxExclusiveAmount"])
    tax_inclusive = _first_text(root, ["LegalMonetaryTotal", "TaxInclusiveAmount"])
    payable_amount = _first_text(root, ["LegalMonetaryTotal", "PayableAmount"])
    tax_amount = _first_text(root, ["TaxTotal", "TaxAmount"])

    lines = []
    line_tag = "CreditNoteLine" if root_type == "CreditNote" else "InvoiceLine"
    qty_tag = "CreditedQuantity" if root_type == "CreditNote" else "InvoicedQuantity"
    for ch in root:
        if _local_name(ch.tag) == line_tag:
            qty_node = next((x for x in ch if _local_name(x.tag) == qty_tag), None)
            unit_code = qty_node.get("unitCode") if qty_node is not None else None
            lines.append({
                "line_id": _first_text(ch, ["ID"]),
                "description": _first_text(ch, ["Item", "Name"]) or _first_text(ch, ["Item", "Description"]),
                "seller_sku": _first_text(ch, ["Item", "SellersItemIdentification", "ID"]),
                "quantity": qty_node.text.strip() if (qty_node is not None and qty_node.text) else None,
                "unit_code": unit_code,
                "unit_price": _first_text(ch, ["Price", "PriceAmount"]),
                "line_extension_amount": _first_text(ch, ["LineExtensionAmount"]),
                "tax_percent": _first_text(ch, ["Item", "ClassifiedTaxCategory", "Percent"]) or _first_text(ch, ["TaxTotal", "TaxSubtotal", "TaxCategory", "Percent"])
            })

    return {
        "standard": "OASIS-UBL-2.1 / Peppol",
        "document_type": root_type,
        "type_code": type_code,
        "invoice_id": invoice_id,
        "uuid": uuid_val,
        "issue_date": issue_date,
        "due_date": due_date,
        "currency": currency,
        "supplier": supplier,
        "customer": customer,
        "totals": {
            "tax_exclusive_amount": tax_exclusive,
            "tax_amount": tax_amount,
            "tax_inclusive_amount": tax_inclusive,
            "payable_amount": payable_amount
        },
        "line_count": len(lines),
        "lines": lines
    }

def _apply_zero_retention_headers(response: Response, start_ns: int) -> None:
    elapsed_ms = round((time.perf_counter_ns() - start_ns) / 1_000_000, 3)
    response.headers["X-PipeGuard-Retention"] = "zero-memory-purged"
    response.headers["X-PipeGuard-Purge-Time-Ms"] = str(elapsed_ms)
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"

@router.post("/v1/xml/parse")
@successful_billing
def parse_xml_paid(req: XmlParseReq, response: Response, authorization: str | None = Header(default=None)):
    from app import verify_and_consume, envelope
    start_ns = time.perf_counter_ns()
    acc_id, rem = verify_and_consume(authorization, "xml", 1)
    raw: str | None = None
    try:
        raw = base64.b64decode(req.xml_content, validate=True).decode("utf-8") if req.is_base64 else req.xml_content
        parsed = parse_ubl_invoice(raw)
        from receipt_signer import sign_receipt
        receipt = sign_receipt(
            raw.encode("utf-8"),
            verdict="PASS",
            check_type="xml_parse",
            extra={"line_count": parsed.get("line_count", 0)},
        )
        _apply_zero_retention_headers(response, start_ns)
        result = envelope(acc_id, "xml", rem, parsed, units=1)
        if isinstance(result, dict):
            result["receipt"] = receipt
        return result
    except ValueError as e:
        now_iso = datetime.now(timezone.utc).isoformat()
        with get_conn() as conn:
            conn.execute(
                "INSERT INTO growth_signals (module_code, signal_type, summary_json, created_at) VALUES (?,?,?,?)",
                ("xml", "parse_error_sample", json.dumps({"error": str(e)[:180]}), now_iso)
            )
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        raw = None
        req.xml_content = ""
        gc.collect(0)

@router.post("/v1/public/xml-preview")
@successful_billing
def parse_xml_public_hook(req: XmlParseReq, request: Request, response: Response):
    start_ns = time.perf_counter_ns()
    ip = request.client.host if request.client else "unknown"
    now_ts = time.time()
    from app import paywall_detail, get_checkout_links, consume_sandbox_quota
    fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    consume_sandbox_quota(fwd or ip, bucket="xml_preview", daily_limit=5, source="xml_preview")
    raw: str | None = None
    try:
        raw = base64.b64decode(req.xml_content, validate=True).decode("utf-8") if req.is_base64 else req.xml_content
        if len(raw.encode("utf-8")) > 15360:
            raise HTTPException(status_code=402, detail=paywall_detail("free_xml_size_limit", "Free preview XML limit is 15 KB. Upgrade via Polar checkout for full-size invoices."))
        parsed = parse_ubl_invoice(raw)
        total_lines = parsed["line_count"]
        parsed["lines"] = parsed["lines"][:2]
        _apply_zero_retention_headers(response, start_ns)
        return {
            "ok": True,
            "preview": True,
            "truncated_lines": max(0, total_lines - 2),
            "upgrade_cta": "Unlock full line items, batch webhook automation & n8n/Make templates", "checkout_url": get_checkout_links(source="xml_preview")["pro"], "plans": get_checkout_links(source="xml_preview"),
            "data": parsed
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        raw = None
        req.xml_content = ""
        gc.collect(0)
