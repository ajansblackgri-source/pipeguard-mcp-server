import os
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

router = APIRouter(include_in_schema=False)

CHECKOUT_STARTER = os.getenv("POLAR_LINK_STARTER") or os.getenv("LEMON_CHECKOUT_STARTER") or "https://buy.polar.sh/polar_cl_bAf6AqshDG55rh79NS4JkkAjyZNO8Qx67CevM3dwHnV"
CHECKOUT_PRO = os.getenv("POLAR_LINK_PRO") or os.getenv("LEMON_CHECKOUT_PRO") or "https://buy.polar.sh/polar_cl_vA4doOso9THWDpNJK8SqF0xpP0juQZaDuTV4f42TWO3"
CHECKOUT_AGENCY = os.getenv("POLAR_LINK_AGENCY") or os.getenv("LEMON_CHECKOUT_AGENCY") or "https://buy.polar.sh/polar_cl_K30le4myfHz3k8BHQ6AmE4rYAfGyCXpVXTrW8276KGG"

SEO_GUIDES = {
    "peppol-ubl-xml-to-json-n8n": {
        "title": "How to Parse Peppol BIS 3.0 & OASIS UBL 2.1 XML Invoices to JSON in n8n & Make",
        "desc": "Convert complex UBL 2.1 and Peppol e-Invoices into deterministic JSON line items with SHA-256 audit receipts via a single REST API call.",
        "module": "xml",
        "curl": """curl -X POST https://api.usepipeguard.com/v1/xml/parse -H "Authorization: Bearer YOUR_API_KEY" -H "Content-Type: application/json" -d '{"xml_content":"<Invoice>...</Invoice>"}'"""
    },
    "dmarc-spf-ssl-monitoring-agencies": {
        "title": "Automated SSL Expiry, SPF & DMARC Hijack Monitoring for Agencies",
        "desc": "Prevent silent email deliverability drops and expired TLS certificates across client domains with 24/7 automated DNS and DMARC change alerts.",
        "module": "ssl",
        "curl": """curl -X POST https://api.usepipeguard.com/v1/ssl/monitors -H "Authorization: Bearer YOUR_API_KEY" -H "Content-Type: application/json" -d '{"domain":"example.com","warn_days_before":14,"alert_channel":"telegram","alert_target":"CHAT_ID"}'"""
    },
    "cron-dead-mans-switch-monitoring": {
        "title": "Dead-Man's Switch Monitoring for Nightly Backups & Scheduled Jobs",
        "desc": "Catch silent cron failures, stalled ETL pipelines, and missed backup jobs within seconds via HTTP ping URLs and instant Telegram/Webhook alerts.",
        "module": "cron",
        "curl": "curl -fsS -m 10 --retry 3 https://api.usepipeguard.com/v1/cron/ping/YOUR_RULE_ID"
    }
}

LANDING_HTML = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>PipeGuard — Autonomous Pipeline Monitoring, UBL XML Parsing & SSL/DMARC Guard</title>
<meta name="description" content="Zero-touch B2B automation API: Dead-Man's Switch cron monitoring, Peppol/UBL XML-to-JSON parsing, and 24/7 SSL, SPF & DMARC protection under one API key.">
<style>
  :root {{ --bg:#0b0f17; --card:#131a26; --border:#233047; --text:#e6edf7; --muted:#93a4bf; --accent:#38bdf8; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:Inter,system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--text); line-height:1.55; }}
  .wrap {{ max-width:1080px; margin:0 auto; padding:24px; }}
  header {{ display:flex; justify-content:space-between; align-items:center; padding:12px 0 36px; border-bottom:1px solid var(--border); }}
  .logo {{ font-weight:800; font-size:1.25rem; letter-spacing:-0.02em; }}
  .logo span {{ color:var(--accent); }}
  nav a {{ color:var(--muted); text-decoration:none; margin-left:20px; font-size:0.95rem; }}
  nav a:hover {{ color:var(--text); }}
  .hero {{ padding:54px 0 36px; text-align:center; }}
  .badge {{ display:inline-block; background:#16243b; color:var(--accent); border:1px solid #264066; padding:4px 12px; border-radius:999px; font-size:0.82rem; font-weight:600; }}
  h1 {{ font-size:2.55rem; line-height:1.15; margin:18px auto 16px; max-width:820px; letter-spacing:-0.03em; }}
  .sub {{ color:var(--muted); font-size:1.1rem; max-width:680px; margin:0 auto 28px; }}
  .cta-row {{ display:flex; gap:12px; justify-content:center; flex-wrap:wrap; }}
  .btn {{ background:var(--accent); color:#06121e; font-weight:700; padding:12px 22px; border-radius:8px; text-decoration:none; border:none; cursor:pointer; font-size:0.95rem; }}
  .btn.sec {{ background:transparent; color:var(--text); border:1px solid var(--border); }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); gap:18px; margin:32px 0; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:22px; }}
  .card h3 {{ margin:0 0 8px; font-size:1.15rem; }}
  .card p {{ color:var(--muted); font-size:0.94rem; margin:0 0 14px; }}
  input, textarea {{ width:100%; background:#0b0f17; border:1px solid var(--border); color:var(--text); border-radius:8px; padding:10px 12px; font-family:ui-monospace,monospace; font-size:0.86rem; margin-bottom:10px; }}
  pre {{ background:#070a10; border:1px solid var(--border); border-radius:8px; padding:12px; overflow-x:auto; font-size:0.8rem; color:#cbd5e1; max-height:240px; }}
  .price {{ font-size:2rem; font-weight:800; margin:8px 0; }}
  .price span {{ font-size:0.9rem; color:var(--muted); font-weight:400; }}
  ul {{ padding-left:18px; color:var(--muted); font-size:0.92rem; }}
  li {{ margin-bottom:6px; }}
  footer {{ margin-top:56px; padding:24px 0; border-top:1px solid var(--border); color:var(--muted); font-size:0.88rem; display:flex; justify-content:space-between; flex-wrap:wrap; gap:12px; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="logo">Pipe<span>Guard</span></div>
    <nav>
      <a href="#live-tools">Live Sandbox</a>
      <a href="#pricing">Pricing</a>
      <a href="/guides/peppol-ubl-xml-to-json-n8n">Guides</a>
      <a href="/docs">API Docs</a>
    </nav>
  </header>

  <section class="hero">
    <span class="badge">One API Key · 7 Modular Automation & Guard Engines</span>
    <h1>Silent Infrastructure Insurance & Structured Data Pipelines</h1>
    <p class="sub">Stop losing revenue to silent cron failures, expired SSL/DMARC records, and manual XML e-invoice parsing. Built for developers, agencies, and n8n/Make workflows.</p>
    <div class="cta-row">
      <a href="#pricing" class="btn">Get Instant API Key</a>
      <a href="#live-tools" class="btn sec">Test Free Without Signup</a>
    </div>
  </section>

  <div style="max-width:1040px;margin:18px auto 8px;padding:14px 20px;background:#0d1b2a;border:1px solid #1e3a5f;border-radius:10px;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;font-size:0.9rem;color:#cbd5e1;">
    <div>
      <strong style="color:#38bdf8;">Zero-Retention by Design:</strong> Payloads are parsed in RAM and purged in milliseconds (<code>X-PipeGuard-Retention: zero-memory-purged</code>). Zero disk writes.
    </div>
    <div style="display:flex;gap:14px;flex-wrap:wrap;">
      <a href="/legal/dpa" style="color:#38bdf8;text-decoration:none;">GDPR DPA</a>
      <a href="/legal/tos" style="color:#38bdf8;text-decoration:none;">B2B ToS</a>
      <a href="/v1/export" style="color:#38bdf8;text-decoration:none;">EU Data Act Export</a>
      <a href="https://mcprush.com" target="_blank" rel="noopener" style="display:inline-flex;align-items:center;"><img src="https://img.shields.io/badge/mcprush_Security-Grade_A-10b981?style=flat-square" alt="mcprush Security Grade A" height="20"></a>
      <span style="color:#94a3b8;">· RFC 9457 &amp; Idempotency-Key</span>
    </div>
  </div>

  <section id="live-tools">
    <h2>Live No-Signup Sandbox <span style="font-size:0.85rem;color:#94a3b8;font-weight:400;">(Free Tier: 5 calls/session · 15 KB max XML · First 2 line items)</span></h2>
    <div class="grid">
      <div class="card">
        <h3>1. Domain SSL, SPF & DMARC X-Ray</h3>
        <p>Inspect TLS expiration, MX routing, and email spoofing gaps in 3 seconds.</p>
        <input id="domInput" value="usepipeguard.com" placeholder="yourdomain.com">
        <button class="btn" onclick="runSsl()">Scan Domain Now</button>
        <pre id="sslOut">Click "Scan Domain Now" to run a live check...</pre><div id="sslCta" style="display:none;margin-top:10px;padding:10px 12px;background:#16243b;border:1px solid #264066;border-radius:8px;font-size:0.86rem;"></div>
      </div>
      <div class="card">
        <h3>2. UBL 2.1 / Peppol XML → JSON</h3>
        <p>Paste any OASIS UBL or Peppol e-Invoice XML to extract structured JSON.</p>
        <textarea id="xmlInput" rows="4">&lt;Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2" xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2" xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"&gt;&lt;cbc:ID&gt;INV-2026-001&lt;/cbc:ID&gt;&lt;cbc:IssueDate&gt;2026-12-09&lt;/cbc:IssueDate&gt;&lt;cbc:DocumentCurrencyCode&gt;USD&lt;/cbc:DocumentCurrencyCode&gt;&lt;cac:AccountingSupplierParty&gt;&lt;cac:Party&gt;&lt;cac:PartyName&gt;&lt;cbc:Name&gt;Acme Cloud Ltd&lt;/cbc:Name&gt;&lt;/cac:PartyName&gt;&lt;/cac:Party&gt;&lt;/cac:AccountingSupplierParty&gt;&lt;cac:LegalMonetaryTotal&gt;&lt;cbc:PayableAmount&gt;490.00&lt;/cbc:PayableAmount&gt;&lt;/cac:LegalMonetaryTotal&gt;&lt;cac:InvoiceLine&gt;&lt;cbc:ID&gt;1&lt;/cbc:ID&gt;&lt;cbc:InvoicedQuantity unitCode="EA"&gt;2&lt;/cbc:InvoicedQuantity&gt;&lt;cbc:LineExtensionAmount&gt;490.00&lt;/cbc:LineExtensionAmount&gt;&lt;cac:Item&gt;&lt;cbc:Name&gt;API Enterprise Node&lt;/cbc:Name&gt;&lt;/cac:Item&gt;&lt;/cac:InvoiceLine&gt;&lt;/Invoice&gt;</textarea>
        <button class="btn" onclick="runXml()">Convert XML to JSON</button>
        <pre id="xmlOut">Click "Convert XML to JSON" to test deterministic parsing...</pre><div id="xmlCta" style="display:none;margin-top:10px;padding:10px 12px;background:#16243b;border:1px solid #264066;border-radius:8px;font-size:0.86rem;"></div>
      </div>
    </div>
  </section>

  <section id="pricing">
    <h2>Unified API Plans</h2>
    <p class="sub" style="margin:0 0 20px;text-align:left;">Every plan unlocks all active modules under one Bearer key with Idempotency-Key replay protection, RFC 9457 error contracts, and SHA-256 cryptographic delivery receipts (<a href="/verify">verify receipt</a>).</p>
    <div class="grid">
      <div class="card">
        <h3>Starter</h3>
        <div class="price">$12<span>/month</span></div>
        <ul>
          <li>2,500 monthly API credits</li>
          <li>5 active 24/7 Cron & SSL/DMARC monitors</li>
          <li>Webhook & Telegram instant alerts</li>
          <li>Full UBL/Peppol XML-to-JSON API</li>
        </ul>
        <a href="{CHECKOUT_STARTER}" class="btn" style="display:inline-block;margin-top:10px;">Start Starter</a>
      </div>
      <div class="card" style="border-color:var(--accent);">
        <h3>Pro</h3>
        <div class="price">$29<span>/month</span></div>
        <ul>
          <li>15,000 monthly API credits</li>
          <li>30 active 24/7 Cron & SSL/DMARC monitors</li>
          <li>Priority Webhook, Telegram & Email alerts</li>
          <li>n8n & Make ready-to-import templates</li>
        </ul>
        <a href="{CHECKOUT_PRO}" class="btn" style="display:inline-block;margin-top:10px;">Start Pro</a>
      </div>
      <div class="card">
        <h3>Agency</h3>
        <div class="price">$69<span>/month</span></div>
        <ul>
          <li>75,000 monthly API credits</li>
          <li>150 active client monitors</li>
          <li>Multi-domain DNS/DMARC & cron fleet protection</li>
          <li>Full audit ledger & batch processing</li>
        </ul>
        <a href="{CHECKOUT_AGENCY}" class="btn" style="display:inline-block;margin-top:10px;">Start Agency</a>
      </div>
    </div>
  </section>

  <section style="margin:36px 0;padding:22px;background:#0f172a;border:1px solid #1e293b;border-radius:12px;">
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
      <div>
        <strong style="color:#38bdf8;font-size:1.05rem;">Free Live Security &amp; Zero-Retention Badge</strong>
        <p style="margin:6px 0 0;color:#94a3b8;font-size:0.9rem;">Embed a live TLS/SSL, SPF &amp; DMARC compliance badge in your GitHub README or status page — no API key required.</p>
      </div>
      <img src="https://api.usepipeguard.com/v1/public/audit-badge/usepipeguard.com" alt="PipeGuard Security Grade" height="22">
    </div>
    <div style="margin-top:14px;display:flex;gap:8px;flex-wrap:wrap;">
      <input id="pg-badge-domain" type="text" value="github.com" placeholder="yourdomain.com" style="flex:1;min-width:200px;padding:9px 12px;border-radius:8px;border:1px solid #334155;background:#020617;color:#f8fafc;font-size:0.9rem;">
      <button type="button" onclick="(function(){{var d=(document.getElementById('pg-badge-domain').value||'github.com').trim().replace(/^https?:\/\//,'').split('/')[0];var u='https://api.usepipeguard.com/v1/public/audit-badge/'+encodeURIComponent(d);document.getElementById('pg-badge-out').textContent='![PipeGuard Security]('+u+')';document.getElementById('pg-badge-prev').src=u;}})()" style="padding:9px 16px;border-radius:8px;border:none;background:#0284c7;color:#fff;font-weight:600;cursor:pointer;">Generate Badge</button>
    </div>
    <div style="margin-top:12px;display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
      <img id="pg-badge-prev" src="https://api.usepipeguard.com/v1/public/audit-badge/github.com" alt="Preview" height="20">
      <code id="pg-badge-out" style="background:#020617;padding:6px 10px;border-radius:6px;border:1px solid #1e293b;color:#38bdf8;font-size:0.82rem;word-break:break-all;">![PipeGuard Security](https://api.usepipeguard.com/v1/public/audit-badge/github.com)</code>
    </div>
  </section>
  <footer>
    <div>© 2026 PipeGuard (usepipeguard.com) · Deterministic Infrastructure & Data APIs</div>
    <div>
      <a href="/guides/peppol-ubl-xml-to-json-n8n" style="color:var(--muted);margin-right:14px;">XML Guide</a>
      <a href="/guides/dmarc-spf-ssl-monitoring-agencies" style="color:var(--muted);margin-right:14px;">DMARC/SSL Guide</a>
      <a href="/guides/cron-dead-mans-switch-monitoring" style="color:var(--muted);margin-right:14px;">Cron Guide</a> · <a href="/verify" style="color:var(--muted);margin:0 14px;">Verify Receipt</a> · <a href="https://api.usepipeguard.com/openapi.json" style="color:var(--muted);margin:0 14px;">OpenAPI</a> · <a href="/privacy" style="color:var(--muted);margin:0 14px;">Privacy</a> · <a href="/terms" style="color:var(--muted);margin:0 14px;">Terms</a> · <a href="mailto:support@usepipeguard.com" style="color:var(--muted);margin-left:14px;">Support</a>
    </div>
  </footer>
</div>
<script>
async function runSsl() {{
  const out = document.getElementById('sslOut');
  const cta = document.getElementById('sslCta');
  const dom = document.getElementById('domInput').value.trim() || 'your domain';
  out.textContent = 'Scanning TLS & DNS records...';
  const r = await fetch('/v1/public/ssl-preview', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body: JSON.stringify({{domain: dom}})
  }});
  out.textContent = JSON.stringify(await r.json(), null, 2);
  cta.style.display = 'block';
  cta.innerHTML = 'Want 24/7 expiry & DMARC hijack alerts for <strong>' + dom + '</strong>? <a href="{CHECKOUT_STARTER}" style="color:#38bdf8;font-weight:700;margin-left:6px;">Monitor 24/7 ($12/mo) →</a>';
}}
async function runXml() {{
  const out = document.getElementById('xmlOut');
  const cta = document.getElementById('xmlCta');
  out.textContent = 'Parsing UBL XML...';
  const r = await fetch('/v1/public/xml-preview', {{
    method:'POST', headers:{{'Content-Type':'application/json'}},
    body: JSON.stringify({{xml_content: document.getElementById('xmlInput').value}})
  }});
  out.textContent = JSON.stringify(await r.json(), null, 2);
  cta.style.display = 'block';
  cta.innerHTML = 'Automate this in <strong>n8n / Make</strong> with SHA-256 audit receipts: <a href="{CHECKOUT_STARTER}" style="color:#38bdf8;font-weight:700;margin-left:6px;">Get API Key ($12/mo) →</a> · <a href="/guides/peppol-ubl-xml-to-json-n8n" style="color:#cbd5e1;">n8n JSON</a>';
}}
</script>
</body>
</html>"""

@router.get("/", response_class=HTMLResponse)
def landing_page():
    return LANDING_HTML

@router.get("/guides/{slug}", response_class=HTMLResponse)
def guide_page(slug: str):
    g = SEO_GUIDES.get(slug)
    if not g:
        raise HTTPException(status_code=404, detail="Guide not found")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{g['title']} — PipeGuard</title><meta name="description" content="{g['desc']}">
<style>body{{font-family:system-ui,sans-serif;background:#0b0f17;color:#e6edf7;max-width:780px;margin:40px auto;padding:0 20px;line-height:1.6}}pre{{background:#131a26;padding:16px;border-radius:8px;overflow-x:auto}}a{{color:#38bdf8}}</style>
</head><body><p><a href="/">← Back to PipeGuard</a></p><h1>{g['title']}</h1><p>{g['desc']}</p>
<h3>Quick Integration Example (cURL)</h3><pre>{g['curl']}</pre>
<h3>Ready-to-Import n8n HTTP Node JSON</h3>
<p style="color:#93a4bf;font-size:0.92rem;">Copy and paste directly into your n8n workflow canvas (Ctrl+V / Cmd+V):</p>
<pre id="n8nJson">{{"nodes":[{{"parameters":{{"method":"POST","url":"https://api.usepipeguard.com/v1/xml/parse","sendHeaders":true,"headerParameters":{{"parameters":[{{"name":"Authorization","value":"Bearer YOUR_PIPEGUARD_API_KEY"}}]}},"sendBody":true,"specifyBody":"json","jsonBody":"={{\"xml_content\": $json.xml}}"}},"name":"PipeGuard UBL Parser","type":"n8n-nodes-base.httpRequest","typeVersion":4.2,"position":[420,300]}}],"connections":{{}}}}</pre>
<button onclick="navigator.clipboard.writeText(document.getElementById('n8nJson').textContent);this.textContent='Copied to Clipboard!';" style="background:#38bdf8;color:#06121e;font-weight:700;border:none;padding:10px 16px;border-radius:8px;cursor:pointer;">Copy n8n Node JSON</button>
<p><a href="/#pricing">Get your PipeGuard API key →</a></p></body></html>"""


@router.get("/privacy", response_class=HTMLResponse)
def privacy_page():
    return """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Privacy Policy — PipeGuard</title></head>
<body style="font-family:system-ui,sans-serif;max-width:760px;margin:48px auto;padding:0 20px;line-height:1.6;color:#111">
<h1>Privacy Policy</h1><p><strong>Effective Date:</strong> December 2026</p>
<p>PipeGuard ("we", "our") operates https://usepipeguard.com and https://api.usepipeguard.com. We collect only the minimum data required to provide domain/TLS/DMARC diagnostics, cron heartbeat monitoring, and API billing (account email, API key hashes, configured monitor targets, and usage logs).</p>
<p>Stateless inspection payloads (such as XML parsing or one-off domain scans) are processed in memory and not sold or shared with third parties. Payments are processed securely by Polar.sh.</p>
<p>For data deletion or privacy inquiries, contact: <strong>support@usepipeguard.com</strong></p>
<p><strong>Liability Cap &amp; Compliance:</strong> Aggregate liability is limited to subscription fees paid in the preceding 3 months. Full B2B terms and portability specs: <a href="/legal/tos">B2B ToS</a> | <a href="/legal/dpa">GDPR DPA</a> | <code>GET /v1/export</code>.</p><p><a href="/">← Back to PipeGuard</a></p></body></html>"""

@router.get("/terms", response_class=HTMLResponse)
def terms_page():
    return """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Terms of Service — PipeGuard</title></head>
<body style="font-family:system-ui,sans-serif;max-width:760px;margin:48px auto;padding:0 20px;line-height:1.6;color:#111">
<h1>Terms of Service</h1><p><strong>Effective Date:</strong> December 2026</p>
<p>By using PipeGuard (https://usepipeguard.com and https://api.usepipeguard.com), you agree to use the API and MCP tools solely for lawful monitoring, compliance, and automation workflows within your plan's rate limits.</p>
<p>Services are provided "as is" without warranty. Subscriptions can be canceled anytime via the Polar.sh customer portal. Contact: <strong>support@usepipeguard.com</strong></p>
<p><strong>Liability Cap &amp; Compliance:</strong> Aggregate liability is limited to subscription fees paid in the preceding 3 months. Full B2B terms and portability specs: <a href="/legal/tos">B2B ToS</a> | <a href="/legal/dpa">GDPR DPA</a> | <code>GET /v1/export</code>.</p><p><a href="/">← Back to PipeGuard</a></p></body></html>"""
