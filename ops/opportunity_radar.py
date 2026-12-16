import datetime
import json
import os
import urllib.error
import urllib.parse
import urllib.request

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
PIPEGUARD_MCP_URL = "https://api.usepipeguard.com/mcp"
REPORT_PATH = os.path.join("ops", "opportunity_radar_report.md")

KEYWORDS = (
    "mcp", "agent", "api", "invoice", "xml", "peppol", "security",
    "compliance", "saas", "b2b", "audit", "payment", "x402", "dmarc"
)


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
            "User-Agent": "PipeGuard-OpportunityRadar/2.0"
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


def fetch_hn_signals(limit: int = 20) -> list[dict]:
    items = []
    try:
        url = "https://hacker-news.firebaseio.com/v0/topstories.json"
        with urllib.request.urlopen(url, timeout=12) as resp:
            ids = json.loads(resp.read().decode("utf-8"))[:limit]
        for sid in ids:
            try:
                with urllib.request.urlopen(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json", timeout=6) as r:
                    d = json.loads(r.read().decode("utf-8"))
                    if not d or not d.get("title"):
                        continue
                    title = d["title"]
                    score = d.get("score", 0)
                    rel = sum(1 for k in KEYWORDS if k in title.lower())
                    items.append({
                        "source": "HackerNews",
                        "title": title,
                        "metric": f"{score}p",
                        "relevance": rel,
                        "url": d.get("url", f"https://news.ycombinator.com/item?id={sid}")
                    })
            except Exception:
                continue
    except Exception:
        pass
    return items


def fetch_github_trending(days: int = 7, limit: int = 10) -> list[dict]:
    items = []
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)).strftime("%Y-%m-%d")
    q = urllib.parse.quote(f"(mcp OR x402 OR agent-tool OR invoice-api OR compliance) created:>{since}")
    url = f"https://api.github.com/search/repositories?q={q}&sort=stars&order=desc&per_page={limit}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "PipeGuard-OpportunityRadar/2.0"
    }
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            data = json.loads(r.read().decode("utf-8"))
            for repo in data.get("items", []):
                name = repo.get("full_name", "")
                desc = repo.get("description") or "Aciklama yok"
                stars = repo.get("stargazers_count", 0)
                text = f"{name}: {desc}"
                rel = sum(1 for k in KEYWORDS if k in text.lower()) + 1
                items.append({
                    "source": "GitHub-Trending",
                    "title": text[:160],
                    "metric": f"{stars}★",
                    "relevance": rel,
                    "url": repo.get("html_url", "")
                })
    except Exception:
        pass
    return items


def fetch_reddit_signals(limit_per_sub: int = 6) -> list[dict]:
    items = []
    for sub in ("microsaas", "SaaS", "mcp"):
        url = f"https://www.reddit.com/r/{sub}/hot.json?limit={limit_per_sub}"
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; PipeGuardRadar/2.0; +https://usepipeguard.com)"}
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                data = json.loads(r.read().decode("utf-8"))
                for child in data.get("data", {}).get("children", []):
                    post = child.get("data", {})
                    if post.get("stickied"):
                        continue
                    title = post.get("title", "").strip()
                    ups = post.get("ups", 0)
                    comments = post.get("num_comments", 0)
                    if not title:
                        continue
                    rel = sum(1 for k in KEYWORDS if k in title.lower()) + 1
                    items.append({
                        "source": f"Reddit/r/{sub}",
                        "title": title[:160],
                        "metric": f"{ups}↑/{comments}c",
                        "relevance": rel,
                        "url": f"https://www.reddit.com{post.get('permalink', '')}"
                    })
        except Exception:
            continue
    return items


def gather_all_signals() -> list[dict]:
    hn = fetch_hn_signals(limit=20)
    gh = fetch_github_trending(days=7, limit=10)
    rd = fetch_reddit_signals(limit_per_sub=6)
    combined = gh[:5] + rd[:6] + sorted(hn, key=lambda x: x["relevance"], reverse=True)[:5]
    return combined[:15]


def generate_brief(signals: list[dict], mcp_status: str) -> str:
    compact = "\n".join(
        f"- [{s['source']} | {s['metric']}] {s['title']} ({s['url']})"
        for s in signals
    )
    if GITHUB_TOKEN:
        endpoint = "https://models.inference.ai.azure.com/chat/completions"
        prompt = (
            "Sen PipeGuard ve Voynich-Bayes MCP/x402 ekosisteminin kidemli B2B Micro-SaaS stratejistisin. "
            "Asagidaki Hacker News, GitHub Trending ve Reddit sinyallerini incele. Haber basliklarini kopyalamadan, "
            "48 saat icinde zero-retention MCP araci veya x402 mikro-odeme API'si olarak yayina alinabilecek "
            "en iyi 3 somut B2B urun firsatini Turkce olarak raporla. "
            "Her firsat icin: 1) Urun Adi & Deger Onerisi, 2) Hedef B2B Musteri & Acil Problem, "
            "3) MCP Input -> Output & x402 Fiyat (USDC), 4) Uygulanabilirlik Skoru (1-10) basliklarini kullan.\n\n"
            f"PipeGuard MCP Durumu: {mcp_status}\n"
            f"Sinyaller:\n{compact}"
        )
        payload = json.dumps({
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.35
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
            note = "> Not: GitHub Models kotasi veya yetkisi atlandi (API/DNS erisimi yok); coklu kaynak ozeti olusturuldu.\n\n"
    else:
        note = ""

    lines = [note + "### Coklu Kaynak B2B / MCP Sinyalleri (HN + GitHub + Reddit)"]
    for idx, s in enumerate(signals, 1):
        lines.append(f"{idx}. `[{s['source']} | {s['metric']}]` **[{s['title']}]({s['url']})**")
    return "\n".join(lines)



def send_telegram_summary(title: str, body: str) -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("[BILGI] TELEGRAM_BOT_TOKEN veya TELEGRAM_CHAT_ID tanimli degil; bildirim atlandi.")
        return
    text = f"*{title}*\n\n{body[:3600]}"
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": True
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            if r.status == 200:
                print("[OK] Telegram bildirimi basariyla gonderildi.")
    except Exception as e:
        print(f"[UYARI] Telegram bildirimi gonderilemedi: {e}")

def main() -> None:
    os.makedirs("ops", exist_ok=True)
    now_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    mcp_status = check_pipeguard_health()
    signals = gather_all_signals()
    brief = generate_brief(signals, mcp_status)

    if not os.path.exists(REPORT_PATH):
        with open(REPORT_PATH, "w", encoding="utf-8") as f:
            f.write("# Otonom Micro-SaaS & MCP Opportunity Radar\n")

    entry = (
        f"\n\n---\n\n## Radar Raporu ({now_utc}) | Kaynaklar: HN + GitHub + Reddit\n"
        f"- **PipeGuard MCP Durumu:** {mcp_status}\n\n"
        f"{brief}\n"
    )
    with open(REPORT_PATH, "a", encoding="utf-8") as f:
        f.write(entry)

    print(f"[OK] {REPORT_PATH} guncellendi.")
    send_telegram_summary(f'PipeGuard Cloud Radar ({now_utc})', brief)


if __name__ == "__main__":
    main()
