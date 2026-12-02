#!/usr/bin/env python3
"""Can AI crawlers reach and read the important pages?

Checks, per URL:
  * robots.txt allow/deny for each AI user-agent token
  * HTTP status when fetched with a browser UA vs an AI-bot UA (bot walls / Cloudflare)
  * raw (non-JS) HTML: visible text size, semantic tags, empty-shell heuristic
  * whether --expect strings (prices, plan limits) appear in the raw HTML
  * visible published/updated date in text
Plus llms.txt presence at the root.

Caveat: real bot walls often verify bot IPs, so a UA spoof only approximates what
GPTBot or ClaudeBot sees. A 403 here is a strong signal; a 200 is a weak one.

Responsible use: this sends requests with AI-crawler user agents. Run it only
against sites you own or are authorised to test.
"""
import argparse
import json
import re
import sys
import urllib.error
import urllib.request
import urllib.robotparser
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

sys.path.insert(0, str(Path(__file__).parent))
from _common import load_site, md_table, run_dir  # noqa: E402

ROBOTS_TOKENS = [
    "GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User",
    "PerplexityBot", "Perplexity-User", "Google-Extended", "Googlebot", "Bingbot",
    "Applebot-Extended", "CCBot",
]
BROWSER_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"
BOT_UAS = {
    "GPTBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.2; +https://openai.com/gptbot",
    "ClaudeBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)",
    "PerplexityBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)",
}
DATE_RE = re.compile(
    r"(updated|published|last modified|last updated)[^.\n]{0,40}?"
    r"(\d{4}-\d{2}-\d{2}|[A-Z][a-z]{2,8}\.? \d{1,2},? \d{4}|\d{1,2} [A-Z][a-z]{2,8} \d{4}|[A-Z][a-z]{2,8}\.? \d{4})",
    re.I,
)


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = 0
        self.text = []
        self.tags = {}
        self.spa_root = False

    def handle_starttag(self, tag, attrs):
        self.tags[tag] = self.tags.get(tag, 0) + 1
        if tag == "div" and (dict(attrs).get("id") or "") in ("root", "app", "__next", "__nuxt", "svelte", "q-app"):
            self.spa_root = True
        if tag in ("script", "style", "noscript", "template", "svg"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "template", "svg") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.text.append(data.strip())


def fetch(url, ua, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "text/html,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(3_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:  # network, TLS, timeout
        return f"ERR {type(e).__name__}", ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", required=True)
    ap.add_argument("--url", action="append", help="URL(s) to check; default = key_urls in site.json")
    ap.add_argument("--expect", action="append", default=[], help="string that must be in raw HTML (e.g. '$49')")
    ap.add_argument("--date", help="run date folder (default today)")
    a = ap.parse_args()

    cfg = load_site(a.site)
    urls = a.url or cfg.get("key_urls") or [f"https://{cfg['domain']}/"]
    root = f"{urlparse(urls[0]).scheme}://{urlparse(urls[0]).netloc}"

    # robots
    rp = urllib.robotparser.RobotFileParser()
    status, robots_txt = fetch(urljoin(root, "/robots.txt"), BROWSER_UA)
    rp.parse(robots_txt.splitlines() if status == 200 else [])
    robots_rows = []
    for tok in ROBOTS_TOKENS:
        blocked = [u for u in urls if not rp.can_fetch(tok, u)]
        robots_rows.append({"agent": tok, "status": "BLOCKED" if blocked else "allowed",
                            "blocked_urls": ", ".join(blocked)})

    llms_status, llms_body = fetch(urljoin(root, "/llms.txt"), BROWSER_UA)
    has_llms = llms_status == 200 and not llms_body.lstrip().lower().startswith("<!doctype")

    page_rows, findings = [], []
    for u in urls:
        st, html = fetch(u, BROWSER_UA)
        bot_status = {name: fetch(u, ua)[0] for name, ua in BOT_UAS.items()}
        p = TextExtractor()
        p.feed(html)
        text = " ".join(p.text)
        words = len(text.split())
        sem = [t for t in ("nav", "header", "main", "article", "footer", "h1", "button") if p.tags.get(t)]
        missing_sem = [t for t in ("nav", "header", "main", "h1") if not p.tags.get(t)]
        # JS-app signature: little text plus a framework mount point or a pile of scripts
        shell = words < 150 and (p.spa_root or p.tags.get("script", 0) >= 3)
        date_m = DATE_RE.search(text)
        missing_expect = [e for e in a.expect if e not in html]
        row = {
            "url": u, "status": st, **{f"{k}": v for k, v in bot_status.items()},
            "raw_words": words, "semantic": ",".join(sem), "empty_shell": "YES" if shell else "",
            "visible_date": date_m.group(0)[:50] if date_m else "",
            "missing_expected": ", ".join(missing_expect),
        }
        page_rows.append(row)
        if any(str(s) != str(st) for s in bot_status.values()):
            findings.append(f"{u}: bot UAs get {bot_status} while a browser gets {st}. Possible bot wall.")
        if shell:
            findings.append(f"{u}: raw HTML has only {words} words. Probably rendered by JavaScript (an empty shell).")
        if missing_sem:
            findings.append(f"{u}: no <{'>, <'.join(missing_sem)}> in raw HTML.")
        if missing_expect:
            findings.append(f"{u}: expected text not in raw HTML: {missing_expect}.")
        if not date_m:
            findings.append(f"{u}: no visible 'updated/published <date>' text.")
    for r in robots_rows:
        if r["status"] == "BLOCKED":
            findings.insert(0, f"robots.txt blocks {r['agent']} on: {r['blocked_urls']}")
    if not has_llms:
        findings.append("No /llms.txt (optional: the evidence that it helps is weak, but it is cheap to add).")

    out = run_dir(a.site, a.date) / "ai-access.md"
    md = [f"# AI access check — {cfg['domain']}\n",
          f"robots.txt: HTTP {status}. llms.txt: {'present' if has_llms else 'missing'}.\n",
          "## Findings\n", *(f"- {f}" for f in findings or ["No problems found."]), "",
          "## robots.txt by agent\n", md_table(robots_rows, ["agent", "status", "blocked_urls"]),
          "## Pages (raw HTML, no JS)\n",
          md_table(page_rows, ["url", "status", *BOT_UAS, "raw_words", "semantic", "empty_shell",
                               "visible_date", "missing_expected"])]
    out.write_text("\n".join(md))
    (out.with_suffix(".json")).write_text(json.dumps(
        {"robots": robots_rows, "pages": page_rows, "llms_txt": has_llms, "findings": findings}, indent=2))
    print(out)
    for f in findings:
        print(" -", f)


if __name__ == "__main__":
    main()
