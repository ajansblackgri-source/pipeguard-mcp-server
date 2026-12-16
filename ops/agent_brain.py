import json
import os
import re
import ssl
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
DEVTO_API_KEY = os.environ.get("DEVTO_API_KEY", "").strip()
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
FORCE_ARTICLE = os.environ.get("FORCE_ARTICLE", "false").lower() == "true"

MCP_ENDPOINT = "https://api.usepipeguard.com/mcp"
PR_API_URL = "https://api.github.com/repos/punkpeye/awesome-mcp-servers/pulls/22885"
MCPSERVERS_URL = "https://mcpservers.org/servers/ajansblackgri-source/pipeguard-mcp-server"

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / "ops" / "pipeguard_state.json"
REPORT_FILE = ROOT / "ops" / "pipeguard_ops_report.md"
BLOG_DIR = ROOT / "docs" / "blog"

ARTICLE_TOPICS = [
    {
        "slug": "prevent-llm-tax-hallucinations-peppol-ubl-mcp",
        "title": "How to Prevent LLM Tax Hallucinations on Peppol & UBL 2.1 E-Invoices Using a Zero-Retention MCP Server",
        "focus": "Deterministic VAT line-item reconciliation for Peppol BIS 3.0, XRechnung 3.0, FatturaPA, and UBL 2.1 XML invoices without LLM regex errors."
    },
    {
        "slug": "xxe-protection-zero-retention-ram-only-mcp-architecture",
        "title": "Eliminating XXE Risks and Disk Persistence in B2B AI Agents with a RAM-Only MCP Architecture",
        "focus": "Why parsing supplier XML invoices in SaaS databases creates compliance risk and how 0ms volatile RAM processing (X-PipeGuard-Retention) solves it."
    },
    {
        "slug": "autonomous-payout-guardrails-iso-13616-iban-gs1-gtin",
        "title": "Building Payout Guardrails for AI Finance Agents: ISO 13616 Mod-97 IBAN & GS1/GTIN Validation",
        "focus": "Preventing erroneous wire transfers and supply-chain SKU mismatches before autonomous agents execute payments."
    },
    {
        "slug": "automated-tls-spf-dmarc-domain-audits-n8n-mcp",
        "title": "Automated TLS/SSL, SPF, and DMARC Domain Security Audits for AI Workflows and n8n",
        "focus": "Continuous domain posture verification, certificate expiry monitoring, and deliverability checks via Streamable HTTP MCP."
    },
    {
        "slug": "dead-mans-switch-monitoring-autonomous-cron-agents",
        "title": "Dead-Man's Switch Monitoring for Background AI Agents and Scheduled Cron Pipelines",
        "focus": "Detecting silent agent stalls and missed scheduled executions using lightweight MCP heartbeat pings."
    }
]


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {
        "published_slugs": [],
        "last_health_check": None,
        "last_pr_status": None,
        "last_article_date": None,
        "notes": [
            "Update usepipeguard.com _dmarc TXT record to v=DMARC1; p=quarantine; pct=100",
            "Submit 3rd n8n template (pipeguard-domain-tls-spf-dmarc-audit.json) using open slot"
        ]
    }


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def check_mcp_health() -> dict:
    ctx = ssl.create_default_context()
    results = {"endpoint": MCP_ENDPOINT, "checked_at": datetime.now(timezone.utc).isoformat()}
    try:
        t0 = time.time()
        req = urllib.request.Request(
            MCP_ENDPOINT,
            data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            results["tools_list_status"] = resp.status
            results["latency_ms"] = round((time.time() - t0) * 1000, 1)
            results["retention_header"] = resp.headers.get("X-PipeGuard-Retention", "n/a")
            results["tools_list_ok"] = ("check_domain_ssl_dmarc" in body)

        req2 = urllib.request.Request(
            MCP_ENDPOINT,
            data=json.dumps({
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "check_domain_ssl_dmarc", "arguments": {"domain": "usepipeguard.com"}}
            }).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream"},
            method="POST"
        )
        with urllib.request.urlopen(req2, timeout=25, context=ctx) as resp2:
            body2 = resp2.read().decode("utf-8", errors="replace")
            results["dmarc_pass"] = ("WEAK_DMARC_P_NONE" not in body2)
            results["domain_audit_ok"] = (resp2.status == 200)
    except Exception as exc:
        results["error"] = str(exc)
        results["tools_list_ok"] = False
    return results


def check_github_pr() -> dict:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "PipeGuard-Gemini-Agent"}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    try:
        req = urllib.request.Request(PR_API_URL, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return {
                "pr_number": 22885,
                "state": data.get("state"),
                "merged": data.get("merged", False),
                "mergeable_state": data.get("mergeable_state"),
                "comments": data.get("comments", 0)
            }
    except Exception as exc:
        return {"pr_number": 22885, "error": str(exc)}


def check_mcpservers_listing() -> str:
    try:
        req = urllib.request.Request(MCPSERVERS_URL, headers={"User-Agent": "PipeGuard-Gemini-Agent"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return f"LIVE (HTTP {resp.status})"
    except urllib.error.HTTPError as err:
        return f"PENDING (HTTP {err.code})"
    except Exception as exc:
        return f"CHECK_ERROR ({exc})"


def call_gemini(prompt: str) -> str:
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is missing.")

    if GEMINI_API_KEY.startswith("AQ."):
        url = f"https://aiplatform.googleapis.com/v1/publishers/google/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 4096}
        }
    else:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 4096}
        }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except urllib.error.HTTPError as err:
        detail = ""
        try:
            detail = err.read().decode("utf-8", errors="replace").strip()
        except Exception:
            detail = str(err)
        raise RuntimeError(f"Gemini HTTP {err.code}: {detail}") from err


def maybe_generate_article(state: dict) -> str:
    now = datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d")
    is_publish_day = now.weekday() in (0, 2, 4)

    if not FORCE_ARTICLE:
        if not is_publish_day or state.get("last_article_date") == today_str:
            return "No article scheduled for this run."

    published = set(state.get("published_slugs", []))
    next_topic = next((t for t in ARTICLE_TOPICS if t["slug"] not in published), None)
    if not next_topic:
        return "All queued SEO topics have been published."

    if not GEMINI_API_KEY:
        return "SKIPPED_ARTICLE (GEMINI_API_KEY missing; health & ops report still recorded)"

    prompt = f"""Write a deep, practical, production-grade technical engineering article in English for software engineers building AI agents and MCP workflows.

Title: {next_topic['title']}
Technical Focus: {next_topic['focus']}

Requirements:
- Introduce PipeGuard (@voynich-x402/pipeguard-mcp-server), a deterministic zero-retention (RAM-only, 0ms disk persistence, X-PipeGuard-Retention header) MCP server.
- Include realistic XML / JSON-RPC 2.0 examples and a working curl command calling https://api.usepipeguard.com/mcp (free sandbox, no API key needed).
- Include Claude Desktop / Cursor mcp.json configuration snippet.
- Include links to https://usepipeguard.com and https://github.com/ajansblackgri-source/pipeguard-mcp-server.
- Tone: authoritative, concrete, engineer-to-engineer, zero marketing fluff.
- Output pure Markdown without surrounding code fences."""

    try:
        article_md = call_gemini(prompt)
    except Exception as exc:
        return f"SKIPPED_ARTICLE_DUE_TO_GEMINI_ERROR: {exc}"

    article_md = re.sub(r"^```markdown\s*|\s*```$", "", article_md.strip())

    BLOG_DIR.mkdir(parents=True, exist_ok=True)
    out_path = BLOG_DIR / f"{today_str}-{next_topic['slug']}.md"
    full_doc = f"# {next_topic['title']}\n\n*Published: {today_str} | Author: PipeGuard Engineering*\n\n{article_md}\n"
    out_path.write_text(full_doc, encoding="utf-8")

    index_lines = ["# PipeGuard Technical Blog & MCP Guides\n"]
    for md_file in sorted(BLOG_DIR.glob("202*.md"), reverse=True):
        first_line = md_file.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()
        index_lines.append(f"- [{first_line}](./{md_file.name})")
    (BLOG_DIR / "INDEX.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")

    state.setdefault("published_slugs", []).append(next_topic["slug"])
    state["last_article_date"] = today_str
    return f"Generated `{out_path.relative_to(ROOT)}`"


def build_fallback_brief(health: dict, pr_status: dict, directory_status: str, article_result: str, notes: list) -> str:
    lines = [
        f"- MCP health (`{MCP_ENDPOINT}`): `tools_list_ok={health.get('tools_list_ok')}`, `latency_ms={health.get('latency_ms')}`, `dmarc_pass={health.get('dmarc_pass')}`.",
        f"- PR #22885 status: `state={pr_status.get('state', 'n/a')}`, `merged={pr_status.get('merged', 'n/a')}`.",
        f"- Directory & content engine: `mcpservers.org={directory_status}`, `article={article_result}`."
    ]
    if notes:
        lines.append(f"- Pending items: {'; '.join(notes)}.")
    return "\n".join(lines)


def main() -> None:
    state = load_state()
    health = check_mcp_health()
    pr_status = check_github_pr()
    directory_status = check_mcpservers_listing()
    article_result = maybe_generate_article(state)

    state["last_health_check"] = health
    state["last_pr_status"] = pr_status
    save_state(state)

    summary_prompt = (
        f"Summarize this PipeGuard autonomous ops check in 4 concise bullet points for the founder:\n"
        f"Health: {json.dumps(health)}\n"
        f"PR #22885: {json.dumps(pr_status)}\n"
        f"mcpservers.org: {directory_status}\n"
        f"Content Engine: {article_result}\n"
        f"Pending manual notes: {json.dumps(state.get('notes', []))}"
    )
    try:
        ai_brief = call_gemini(summary_prompt)
    except Exception as exc:
        ai_brief = (
            f"*Gemini fallback summary ({exc}):*\n"
            + build_fallback_brief(health, pr_status, directory_status, article_result, state.get("notes", []))
        )

    report = f"""# PipeGuard Autonomous Ops Report
- **Timestamp (UTC):** {datetime.now(timezone.utc).isoformat()}
- **MCP Endpoint:** `{MCP_ENDPOINT}` | `tools_list_ok={health.get('tools_list_ok')}` | `latency_ms={health.get('latency_ms')}` | `dmarc_pass={health.get('dmarc_pass')}`
- **GitHub PR #22885:** `{pr_status}`
- **mcpservers.org:** `{directory_status}`
- **Content Engine:** {article_result}

## Executive Brief
{ai_brief}
"""
    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    REPORT_FILE.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()