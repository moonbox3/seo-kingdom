#!/usr/bin/env python3
"""Can search engines and AI crawlers reach, read and index the important pages?

Checks, per URL:
  * robots.txt allow/deny for each crawler token, split into search crawlers (what gets a
    page into search results and AI answers) and training crawlers (model training only)
  * HTTP status when fetched with a browser UA vs AI search-bot UAs (bot walls / Cloudflare)
  * indexing directives: X-Robots-Tag header and <meta name="robots|googlebot"> noindex
  * the canonical tag: present, absolute, https, no query string, pointing at the page itself
  * raw (non-JS) HTML: visible text size, semantic tags, empty-shell heuristic
  * whether --expect strings (prices, plan limits) appear in the raw HTML
  * visible published/updated date in text
Plus llms.txt presence at the root.

Blocking a training crawler is a legitimate choice and is reported as a note, not a problem.
Blocking a search crawler keeps the site out of that engine's results and answers.

Caveat: real bot walls often verify bot IPs, so a UA spoof only approximates what
OAI-SearchBot or Claude-SearchBot sees. A 403 here is a strong signal; a 200 is a weak one.

Responsible use: this sends requests with AI-crawler user agents. Run it only
against sites you own or are authorised to test.
"""
import argparse
import json
import re
import sys
import urllib.robotparser
from pathlib import Path
from urllib.parse import urljoin, urlparse

sys.path.insert(0, str(Path(__file__).parent))
from _common import load_site, md_table, run_dir  # noqa: E402
from _web import canonical_problems, fetch, noindex_sources, parse  # noqa: E402

# search:   indexes pages for a search engine or an AI answer engine. Blocking one keeps the site out of
#           that engine's results and answers.
# user:     fetches a page when a person asks an assistant about it (and may not obey robots.txt at all).
#           Blocking one stops the assistant from opening the page on request; search indexing is separate.
# training: model training (and, for Google-Extended / Applebot-Extended, use in those companies' AI
#           products). Blocking one doesn't remove pages from Google or Apple search results.
SEARCH_TOKENS = ["Googlebot", "Bingbot", "OAI-SearchBot", "Claude-SearchBot", "PerplexityBot"]
USER_TOKENS = ["ChatGPT-User", "Claude-User", "Perplexity-User"]
TRAINING_TOKENS = ["GPTBot", "ClaudeBot", "Google-Extended", "Applebot-Extended", "CCBot"]
ROBOTS_TOKENS = SEARCH_TOKENS + USER_TOKENS + TRAINING_TOKENS
PURPOSE = {**{t: "search" for t in SEARCH_TOKENS}, **{t: "user fetch" for t in USER_TOKENS},
           **{t: "training" for t in TRAINING_TOKENS}}
# Only AI search bots are spoofed: a wall in front of a training bot is a choice, and spoofed
# Googlebot/Bingbot requests are often refused as fakes, which would be a false alarm.
BOT_UAS = {
    "OAI-SearchBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.3; +https://openai.com/searchbot",
    "Claude-SearchBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Claude-SearchBot/1.0; +https://www.anthropic.com)",
    "PerplexityBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)",
}
# English plus the "updated / published" words of the other common site languages (es, pt, fr, de, it,
# nl, ja, ko, zh). Pages that write only a bare date are caught by TIME_RE instead.
DATE_WORDS = (r"updated|published|last modified|last updated|actualizad[oa]|última actualización|publicado|"
              r"atualizad[oa]|mis à jour|mise à jour|publié|aktualisiert|stand|veröffentlicht|aggiornat[oa]|"
              r"pubblicato|bijgewerkt|更新日|更新|公開日|업데이트|게시일|更新于|发布于")
DATE_RE = re.compile(
    rf"({DATE_WORDS})[^.\n]{{0,40}}?"
    r"(\d{4}-\d{2}-\d{2}|[A-Z][a-z]{2,8}\.? \d{1,2},? \d{4}|\d{1,2} [A-Z][a-z]{2,8} \d{4}|[A-Z][a-z]{2,8}\.? \d{4})",
    re.I,
)
# A visible <time datetime="YYYY-MM-DD"> element counts as a dated page in any language.
TIME_RE = re.compile(r"<time\b[^>]*\bdatetime=[\"']?(\d{4}-\d{2}-\d{2})[^>]*>\s*[^<\s]", re.I)
# Han and kana are written without spaces, so whitespace splitting counts a whole sentence as one word.
# Count roughly one word per two of those characters (Hangul is space-separated and splits normally).
CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")


def word_count(text: str) -> int:
    cjk = len(CJK_RE.findall(text))
    return len(CJK_RE.sub(" ", text).split()) + (cjk + 1) // 2


def robots_rows(rp, urls):
    rows = []
    for tok in ROBOTS_TOKENS:
        blocked = [u for u in urls if not rp.can_fetch(tok, u)]
        rows.append({"agent": tok, "purpose": PURPOSE[tok],
                     "status": "BLOCKED" if blocked else "allowed", "blocked_urls": ", ".join(blocked)})
    return rows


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

    rp = urllib.robotparser.RobotFileParser()
    robots = fetch(urljoin(root, "/robots.txt"))
    rp.parse(robots.body.splitlines() if robots.ok else [])
    rrows = robots_rows(rp, urls)

    llms = fetch(urljoin(root, "/llms.txt"))
    has_llms = llms.ok and not llms.body.lstrip().lower().startswith("<!doctype")

    page_rows, problems, notes = [], [], []
    for u in urls:
        resp = fetch(u)
        bot_status = {name: fetch(u, ua).status for name, ua in BOT_UAS.items()}
        p = parse(resp.body, resp.url or u)
        text = " ".join(p.text)
        words = word_count(text)
        sem = [t for t in ("nav", "header", "main", "article", "footer", "h1", "button") if p.tags.get(t)]
        missing_sem = [t for t in ("nav", "header", "main", "h1") if not p.tags.get(t)]
        # JS-app signature: little text plus a framework mount point or a pile of scripts
        shell = words < 150 and (p.spa_root or p.tags.get("script", 0) >= 3)
        date_m = DATE_RE.search(text) or TIME_RE.search(resp.body)
        missing_expect = [e for e in a.expect if e not in resp.body]
        noindex = noindex_sources(resp, p) if resp.ok else []
        canon = canonical_problems(resp.url or u, p) if resp.ok else []
        row = {
            "url": u, "status": resp.status, **bot_status,
            "noindex": "; ".join(noindex), "canonical": "; ".join(canon) or "ok",
            "raw_words": words, "semantic": ",".join(sem), "empty_shell": "YES" if shell else "",
            "visible_date": (date_m.group(0) if date_m.re is DATE_RE else f"<time> {date_m.group(1)}")[:50] if date_m else "",
            "missing_expected": ", ".join(missing_expect),
        }
        page_rows.append(row)
        if resp.url and resp.url != u:
            notes.append(f"{u} redirects to {resp.url}. List the final URL in key_urls, the sitemap and internal links.")
        if noindex:
            problems.append(f"{u}: NOINDEX from {' and '.join(noindex)}. Search engines will drop this page. "
                            "Remove it unless the page is meant to stay out of search.")
        if canon:
            problems.append(f"{u}: canonical: {'; '.join(canon)}.")
        if any(str(s) != str(resp.status) for s in bot_status.values()):
            problems.append(f"{u}: AI search bots get {bot_status} while a browser gets {resp.status}. Possible bot wall "
                            "(check Cloudflare or the host's bot settings).")
        if not resp.ok:
            problems.append(f"{u}: a browser gets HTTP {resp.status}, so the page itself couldn't be checked.")
            continue
        if shell:
            problems.append(f"{u}: raw HTML has only {words} words. Probably rendered by JavaScript (an empty shell).")
        if missing_sem:
            problems.append(f"{u}: no <{'>, <'.join(missing_sem)}> in raw HTML.")
        if missing_expect:
            problems.append(f"{u}: expected text not in raw HTML: {missing_expect}.")
        if not date_m:
            problems.append(f"{u}: no visible 'updated/published <date>' text or <time datetime> element.")

    for r in rrows:
        if r["status"] != "BLOCKED":
            continue
        if r["purpose"] == "search":
            problems.insert(0, f"robots.txt blocks search crawler {r['agent']} on: {r['blocked_urls']}. "
                               "That engine won't index these pages, so they can't appear in its results or answers.")
        elif r["purpose"] == "user fetch":
            notes.append(f"robots.txt blocks {r['agent']} on: {r['blocked_urls']}. The assistant may not open these "
                         "pages when a user asks about them; its search index is controlled separately.")
        else:
            notes.append(f"robots.txt blocks {r['agent']} (training / AI-product use). Fine if deliberate; it doesn't "
                         "remove pages from search results.")
    if isinstance(robots.status, int) and 400 <= robots.status < 500:
        notes.append(f"robots.txt returned {robots.status}; crawlers treat that as 'everything allowed'.")
    elif not robots.ok:
        problems.insert(0, f"robots.txt returned {robots.status}. Google treats a server error or an unreachable "
                           "robots.txt as 'crawl nothing' and stops crawling the site until it's fixed. The table "
                           "below assumes everything is allowed.")
    if not has_llms:
        notes.append("No /llms.txt (optional: the evidence that it helps is weak, but it is cheap to add).")

    out = run_dir(a.site, a.date) / "ai-access.md"
    md = [f"# AI access check — {cfg['domain']}\n",
          f"robots.txt: HTTP {robots.status}. llms.txt: {'present' if has_llms else 'missing'}.\n",
          "## Problems\n", *(f"- {f}" for f in problems or ["No problems found."]), "",
          "## Notes\n", *(f"- {f}" for f in notes or ["None."]), "",
          "## robots.txt by agent\n", md_table(rrows, ["agent", "purpose", "status", "blocked_urls"]),
          "## Pages (raw HTML, no JS)\n",
          md_table(page_rows, ["url", "status", *BOT_UAS, "noindex", "canonical", "raw_words", "semantic",
                               "empty_shell", "visible_date", "missing_expected"])]
    out.write_text("\n".join(md), encoding="utf-8")
    (out.with_suffix(".json")).write_text(json.dumps(
        {"robots": rrows, "pages": page_rows, "llms_txt": has_llms, "problems": problems, "notes": notes,
         "findings": problems}, indent=2), encoding="utf-8")
    print(out)
    for f in problems:
        print(" -", f)
    for f in notes:
        print(" · note:", f)


if __name__ == "__main__":
    main()
