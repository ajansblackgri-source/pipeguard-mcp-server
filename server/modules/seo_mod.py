import os, html, json
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse, Response

router = APIRouter(include_in_schema=False)
CHECKOUT_STARTER = "https://buy.polar.sh/polar_cl_bAf6AqshDG55rh79NS4JkkAjyZNO8Qx67CevM3dwHnV"
CHECKOUT_PRO = "https://buy.polar.sh/polar_cl_vA4doOso9THWDpNJK8SqF0xpP0juQZaDuTV4f42TWO3"

STANDARDS_PAGES = {
    "peppol-bis-billing-3-0": ("Peppol BIS Billing 3.0 XML Parser & Zero-Retention API", "Pan-European Peppol", "Parse Peppol BIS 3.0 UBL 2.1 XML invoices into deterministic JSON in RAM with 0ms disk retention.", "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0"),
    "germany-xrechnung-ubl-parser": ("Germany XRechnung UBL 2.1 XML to JSON Parser API", "Germany (KoSIT / XRechnung 3.0)", "Automate German B2B e-invoicing compliance and extract Leitweg-ID in volatile RAM.", "urn:xeinkauf.de:kosit:xrechnung_3.0"),
    "belgium-peppol-b2b-2026": ("Belgium B2B Peppol E-Invoice XML Parser API (2026)", "Belgium (Mercurius / Peppol)", "Process mandatory Belgian B2B Peppol structured e-invoices with zero disk storage.", "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"),
    "italy-fatturapa-xml-api": ("Italy FatturaPA & SDI XML Invoice Parser API", "Italy (SDI FatturaPA)", "Extract structured supplier, customer, and VAT summaries from FatturaPA XML in RAM.", "FormatoTrasmissione: FPA12"),
    "turkey-gib-efatura-ubl-tr": ("Turkey GIB e-Fatura & e-Arsiv UBL-TR 1.2 XML Parser API", "Turkey (GIB UBL-TR 1.2)", "Parse Turkish GIB UBL-TR 1.2 XML documents into clean JSON line items and KDV totals.", "CustomizationID: TR1.2")
}

@router.get("/llms.txt", response_class=PlainTextResponse)
def llms_txt():
    return "# PipeGuard (usepipeguard.com)\n> Zero-Retention (RAM-only, 0ms disk storage) UBL 2.1 / Peppol XML Parser, TLS/SPF/DMARC Auditor & MCP Server.\n\n- XML Parser: POST https://api.usepipeguard.com/v1/xml/parse\n- Public Domain Audit (Free): GET https://api.usepipeguard.com/v1/public/audit-preview/{domain}\n- Live SVG Badge (Free): GET https://api.usepipeguard.com/v1/public/audit-badge/{domain}\n- Remote MCP Server: https://api.usepipeguard.com/mcp\n- OpenAPI Docs: https://api.usepipeguard.com/docs\n- Standards Hub: https://usepipeguard.com/standards\n"

@router.get("/robots.txt", response_class=PlainTextResponse)
def robots_txt():
    return "User-agent: *\nAllow: /\nSitemap: https://usepipeguard.com/sitemap.xml\n"

@router.get("/sitemap.xml")
def sitemap_xml():
    d = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    urls = ["https://usepipeguard.com/", "https://usepipeguard.com/standards", "https://usepipeguard.com/guides/peppol-ubl-xml-to-json-n8n", "https://usepipeguard.com/guides/dmarc-spf-ssl-monitoring-agencies", "https://usepipeguard.com/guides/cron-dead-mans-switch-monitoring"] + [f"https://usepipeguard.com/standards/{s}" for s in STANDARDS_PAGES]
    items = "".join(f"<url><loc>{u}</loc><lastmod>{d}</lastmod></url>" for u in urls)
    return Response(content=f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{items}</urlset>', media_type="application/xml")

@router.get("/standards", response_class=HTMLResponse)
def standards_index():
    cards = "".join(f'<div style="background:#131a26;border:1px solid #233047;border-radius:10px;padding:16px;margin:12px 0"><small style="color:#38bdf8">{v[1]}</small><h2><a href="/standards/{k}" style="color:#e6edf7;text-decoration:none">{v[0]}</a></h2><p style="color:#93a4bf">{v[2]}</p></div>' for k, v in STANDARDS_PAGES.items())
    return f'<!doctype html><html><head><meta charset="utf-8"><title>E-Invoicing Standards — PipeGuard</title></head><body style="background:#0b0f17;color:#e6edf7;font-family:system-ui;max-width:820px;margin:40px auto;padding:0 20px"><a href="/" style="color:#38bdf8">← Home</a><h1>Global E-Invoicing &amp; Zero-Retention Standards</h1>{cards}</body></html>'

@router.get("/standards/{slug}", response_class=HTMLResponse)
def standard_detail(slug: str):
    v = STANDARDS_PAGES.get(slug)
    if not v: raise HTTPException(status_code=404, detail="Not found")
    return f'<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(v[0])} — PipeGuard</title><meta name="description" content="{html.escape(v[2])}"><link rel="canonical" href="https://usepipeguard.com/standards/{slug}"></head><body style="background:#0b0f17;color:#e6edf7;font-family:system-ui;max-width:820px;margin:40px auto;padding:0 20px;line-height:1.6"><a href="/standards" style="color:#38bdf8">← All Standards</a><h1>{html.escape(v[0])}</h1><p>{html.escape(v[2])}</p><pre style="background:#020617;padding:12px;border-radius:8px;color:#38bdf8">{html.escape(v[3])}</pre><p><a href="{CHECKOUT_STARTER}" style="background:#0284c7;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none">Starter ($19/mo)</a> &nbsp; <a href="{CHECKOUT_PRO}" style="color:#38bdf8">Pro ($49/mo)</a></p></body></html>'
