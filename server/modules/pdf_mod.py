import base64
from datetime import datetime, timezone
from fpdf import FPDF
from fastapi import APIRouter, Header
from fastapi.responses import Response
from pydantic import BaseModel, Field

router = APIRouter(prefix="/v1/pdf", tags=["Module 6: Deterministic PDF Document Engine"])

class LineItem(BaseModel):
    description: str = Field(..., min_length=1, max_length=140)
    quantity: float = Field(default=1.0, gt=0)
    unit_price: float = Field(..., ge=0)
    tax_rate: float = Field(default=0.0, ge=0, le=100)

class InvoicePdfReq(BaseModel):
    document_title: str = Field(default="INVOICE", max_length=40)
    invoice_number: str = Field(..., min_length=1, max_length=40)
    issue_date: str = Field(..., min_length=4, max_length=25)
    currency: str = Field(default="USD", min_length=3, max_length=5)
    seller_name: str = Field(..., min_length=1, max_length=100)
    seller_tax_id: str | None = Field(default=None, max_length=40)
    buyer_name: str = Field(..., min_length=1, max_length=100)
    buyer_tax_id: str | None = Field(default=None, max_length=40)
    notes: str | None = Field(default=None, max_length=300)
    items: list[LineItem] = Field(..., min_length=1, max_length=50)

def _clean_latin(s: str | None) -> str:
    if not s:
        return ""
    tr_map = str.maketrans("ğĞüÜşŞıİöÖçÇ", "gGuUsSiIoOcC")
    return s.translate(tr_map).encode("latin-1", "replace").decode("latin-1")

def build_invoice_pdf_bytes(req: InvoicePdfReq) -> tuple[bytes, dict]:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(120, 10, _clean_latin(req.document_title), ln=0)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 10, f"No: {_clean_latin(req.invoice_number)} | Date: {_clean_latin(req.issue_date)}", ln=1, align="R")
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(95, 6, "FROM:", ln=0)
    pdf.cell(95, 6, "BILL TO:", ln=1)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(95, 6, _clean_latin(req.seller_name), ln=0)
    pdf.cell(95, 6, _clean_latin(req.buyer_name), ln=1)
    if req.seller_tax_id or req.buyer_tax_id:
        pdf.cell(95, 6, f"Tax ID: {_clean_latin(req.seller_tax_id or '-')}", ln=0)
        pdf.cell(95, 6, f"Tax ID: {_clean_latin(req.buyer_tax_id or '-')}", ln=1)
    pdf.ln(8)

    pdf.set_fill_color(235, 240, 245)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(90, 8, "Description", border=1, fill=True)
    pdf.cell(22, 8, "Qty", border=1, fill=True, align="R")
    pdf.cell(28, 8, "Unit Price", border=1, fill=True, align="R")
    pdf.cell(20, 8, "Tax %", border=1, fill=True, align="R")
    pdf.cell(30, 8, "Total", border=1, fill=True, align="R", ln=1)

    pdf.set_font("Helvetica", "", 9)
    subtotal = 0.0
    tax_total = 0.0
    for it in req.items:
        net = round(it.quantity * it.unit_price, 2)
        tax = round(net * (it.tax_rate / 100.0), 2)
        gross = round(net + tax, 2)
        subtotal += net
        tax_total += tax
        pdf.cell(90, 7, _clean_latin(it.description)[:48], border=1)
        pdf.cell(22, 7, f"{it.quantity:g}", border=1, align="R")
        pdf.cell(28, 7, f"{it.unit_price:.2f}", border=1, align="R")
        pdf.cell(20, 7, f"{it.tax_rate:g}%", border=1, align="R")
        pdf.cell(30, 7, f"{gross:.2f}", border=1, align="R", ln=1)

    grand_total = round(subtotal + tax_total, 2)
    ccy = _clean_latin(req.currency)
    pdf.ln(4)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(160, 6, "Subtotal:", align="R")
    pdf.cell(30, 6, f"{subtotal:.2f} {ccy}", align="R", ln=1)
    pdf.cell(160, 6, "Tax:", align="R")
    pdf.cell(30, 6, f"{tax_total:.2f} {ccy}", align="R", ln=1)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(160, 8, "Grand Total:", align="R")
    pdf.cell(30, 8, f"{grand_total:.2f} {ccy}", align="R", ln=1)

    if req.notes:
        pdf.ln(6)
        pdf.set_font("Helvetica", "I", 9)
        pdf.multi_cell(0, 5, f"Notes: {_clean_latin(req.notes)}")

    pdf.ln(8)
    pdf.set_font("Helvetica", "", 8)
    pdf.cell(0, 5, f"Generated deterministically by PipeGuard (usepipeguard.com) at {datetime.now(timezone.utc).isoformat()}", align="C")

    prev_apb = pdf.auto_page_break
    pdf.set_auto_page_break(auto=False)
    pdf.set_y(-14)
    pdf.set_font("Helvetica", "I", 7)
    pdf.set_text_color(110, 110, 110)
    pdf.cell(0, 6, "Verified by PipeGuard (Ed25519 - no-application-payload-persistence) | Verify: https://usepipeguard.com/verify", align="C")
    pdf.set_text_color(0, 0, 0)
    pdf.set_auto_page_break(auto=prev_apb, margin=15)
    raw_bytes = bytes(pdf.output())
    totals = {"subtotal": round(subtotal, 2), "tax_total": round(tax_total, 2), "grand_total": grand_total, "currency": req.currency}
    return raw_bytes, totals

@router.post("/invoice")
def generate_invoice_b64(req: InvoicePdfReq, authorization: str | None = Header(default=None)):
    from app import verify_and_consume, envelope
    acc_id, rem = verify_and_consume(authorization, "pdf", 2)
    raw_bytes, totals = build_invoice_pdf_bytes(req)
    from receipt_signer import sign_receipt
    receipt = sign_receipt(
        raw_bytes,
        verdict="GENERATED",
        check_type="pdf_invoice",
        extra={"size_bytes": len(raw_bytes)},
    )
    result = envelope(acc_id, "pdf", rem, {
        "filename": f"{req.invoice_number}.pdf",
        "size_bytes": len(raw_bytes),
        "totals": totals,
        "pdf_base64": base64.b64encode(raw_bytes).decode("ascii")
    }, units=2)
    if isinstance(result, dict):
        result["receipt"] = receipt
    return result

@router.post("/invoice-file")
def generate_invoice_binary(req: InvoicePdfReq, authorization: str | None = Header(default=None)):
    from app import verify_and_consume
    verify_and_consume(authorization, "pdf", 2)
    raw_bytes, _ = build_invoice_pdf_bytes(req)
    from receipt_signer import sign_receipt
    receipt = sign_receipt(
        raw_bytes,
        verdict="GENERATED",
        check_type="pdf_invoice",
        extra={"size_bytes": len(raw_bytes)},
    )
    return Response(
        content=raw_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{req.invoice_number}.pdf"',
            "X-PipeGuard-Verified": "true",
            "X-PipeGuard-Kid": receipt["kid"],
            "X-PipeGuard-SHA256": receipt["payload_sha256"],
            "X-PipeGuard-Verify-URL": receipt["verify_url"],
            "X-PipeGuard-Retention": receipt["retention_policy"],
        }
    )
