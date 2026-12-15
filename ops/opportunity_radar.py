import datetime
import json
import os
import urllib.error
import urllib.request

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
PIPEGUARD_MCP_URL = "https://api.usepipeguard.com/mcp"
REPORT_PATH = os.path.join("ops", "opportunity_radar_report.md")


def check_pipeguard_health() -> str:
    payload = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/list",
        "params": {}
    }).encode("utf-8")
    req = urllib.request.Request(
        PIPEGUARD_MCP_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": "PipeGuard-OpportunityRadar/1.0"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            body = r.read().decode("utf-8", errors="ignore")
            return f"HTTP {r.status} | Aktif ({len(body)} bayt)"
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code} | Ulasilabilir"
    except Exception as e:
        return f"Hata: {e}"


def fetch_signals(limit: int = 30) -> list[dict]:
    url = "https://hacker-news.firebaseio.com/v0/topstories.json"
    with urllib.request.urlopen(url, timeout=15) as resp:
        ids = json.loads(resp.read().decode("utf-8"))[:limit]

    keywords = (
        "mcp", "agent", "api", "invoice", "xml", "peppol", "security",
        "compliance", "saas", "b2b", "audit", "payment", "x402", "dmarc"
    )
    results = []
    for sid in ids:
        try:
            with urllib.request.urlopen(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json", timeout=8) as r:
                d = json.loads(r.read().decode("utf-8"))
                if not d or not d.get("title"):
                    continue
                title = d["title"]
                score = d.get("score", 0)
                hits = [k for k in keywords if k in title.lower()]
                results.append({
                    "title": title,
                    "score": score,
                    "hits": hits,
                    "url": d.get("url", f"https://news.ycombinator.com/item?id={sid}")
                })
        except Exception:
            continue
    results.sort(key=lambda x: (len(x["hits"]), x["score"]), reverse=True)
    return results[:12]


def generate_brief(signals: list[dict], mcp_status: str) -> str:
    compact = "\n".join(
        f"- [{s['score']}p | {', '.join(s['hits']) or 'genel'}] {s['title']} ({s['url']})"
        for s in signals
    )
    if GITHUB_TOKEN:
        endpoint = "https://models.inference.ai.azure.com/chat/completions"
        prompt = (
            "Sen PipeGuard ve Voynich-Bayes MCP/x402 ekosisteminin kidemli B2B Micro-SaaS stratejistisin. "
            "Asagidaki canli sinyalleri incele ve solo gelistirici tarafindan 48 saat icinde "
            "zero-retention MCP araci veya x402 mikro-odeme API'si olarak yayina alinabilecek "
            "en iyi 3 somut B2B urun firsatini Turkce olarak raporla. "
            "Her firsat icin: 1) Urun Adi & Deger Onerisi, 2) Hedef Musteri & Acil Problem, "
            "3) MCP Input -> Output & x402 Fiyat (USDC), 4) Uygulanabilirlik Skoru (1-10) basliklarini kullan.\n\n"
            f"PipeGuard MCP Durumu: {mcp_status}\n"
            f"Sinyaller:\n{compact}"
        )
        payload = json.dumps({
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.3
        }).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {GITHUB_TOKEN}"
            },
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
                return data["choices"][0]["message"]["content"].strip()
        except Exception as e:
            note = f"> Not: GitHub Models kotasi veya yetkisi atlandi ({e}); deterministik sinyal ozeti olusturuldu.\n\n"
    else:
        note = ""

    lines = [note + "### En Yuksek Skorlu B2B / MCP Sinyalleri"]
    for idx, s in enumerate(signals[:8], 1):
        tags = ", ".join(s["hits"]) if s["hits"] else "genel-trend"
        lines.append(f"{idx}. **[{s['title']}]({s['url']})** — Skor: `{s['score']}` | Etiketler: `{tags}`")
    return "\n".join(lines)


def main() -> None:
    os.makedirs("ops", exist_ok=True)
    now_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    mcp_status = check_pipeguard_health()
    signals = fetch_signals(limit=30)
    brief = generate_brief(signals, mcp_status)

    if not os.path.exists(REPORT_PATH):
        with open(REPORT_PATH, "w", encoding="utf-8") as f:
            f.write("# Otonom Micro-SaaS & MCP Opportunity Radar\n")

    entry = (
        f"\n\n---\n\n## Radar Raporu ({now_utc})\n"
        f"- **PipeGuard MCP Durumu:** {mcp_status}\n\n"
        f"{brief}\n"
    )
    with open(REPORT_PATH, "a", encoding="utf-8") as f:
        f.write(entry)

    print(f"[OK] {REPORT_PATH} guncellendi.")


if __name__ == "__main__":
    main()