#!/usr/bin/env python3
"""Turn a GSC pull into ranked work queues.

  python3 opportunities.py --site example.com [--data DIR] [--sitemap]

Writes $SEO_KINGDOM_HOME/sites/<d>/runs/<today>/opportunities.{md,json}. Every table is evidence for a person
or agent to judge; nothing here edits a page. Section 0 (brand vs non-brand, page 2-3 movement, AI features)
needs the 28-day files from `gsc_pull.py pull`; under the CSV fallback it is skipped.
"""
import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import (die, intf, latest_subdir, load_site, md_table, pct, pos,  # noqa: E402
                     read_metrics_csv, run_dir, site_dir)
from _web import read_sitemap, sitemap_ns, variant_key  # noqa: E402

LONG_Q = re.compile(r"^(?:\S+\s+){7,}\S+$")  # long questions: 8+ words
# queries phrased as a question, any length (same pattern works in the GSC UI's RE2 regex filter)
QUESTION = re.compile(r"^(who|what|why|how|when|where|which|is|are|can|does|do|should)\b", re.I)
COMMERCIAL = re.compile(  # comparison / buying-intent queries
    r"\b(vs|versus|compare|compared|comparing|comparisons?|alternatives?|competitors?|instead of|"
    r"replacements?|better than|difference between|switch from|switching from)\b", re.I)
# Rough organic CTR by position. Only a baseline for "how far below normal is this"; not a promise.
CTR_CURVE = {1: .28, 2: .15, 3: .10, 4: .07, 5: .05, 6: .04, 7: .03, 8: .025, 9: .02, 10: .018}
STOP = set("a an the and or of for to in on with without is are be can do does how what which who why "
           "best top vs versus my your our i you we it this that from by at as into than not no".split())


def expected_ctr(p: float) -> float:
    p = max(1, round(p))
    return CTR_CURVE.get(p, .01 if p <= 20 else .003)


def tokens(s: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", s.lower()) if t not in STOP and len(t) > 2}


def find(dirpath: Path, *names: str) -> Path:
    for n in names:
        for p in dirpath.glob("*.csv"):
            if p.name.lower() == n.lower():
                return p
    return dirpath / names[0]


def canon(url: str) -> str:
    """Collapse variants GSC reports separately: http/https, #fragments, /x.html vs /x, /index.html."""
    u = url.split("#", 1)[0].replace("http://", "https://", 1)
    u = re.sub(r"/index\.html?$", "/", u)
    return re.sub(r"\.html?$", "", u)


def merge_pages(rows: list[dict], keys=("page",)) -> list[dict]:
    """Sum clicks/impressions over canonical URL (+ other key cols); impression-weighted position."""
    acc = {}
    for r in rows:
        k = tuple(canon(r[c]) if c == "page" else r[c] for c in keys)
        a = acc.setdefault(k, {"clicks": 0.0, "impressions": 0.0, "pw": 0.0})
        a["clicks"] += r["clicks"]
        a["impressions"] += r["impressions"]
        a["pw"] += r["position"] * r["impressions"]
    out = []
    for k, a in acc.items():
        imp = a["impressions"] or 1
        out.append({**dict(zip(keys, k)), "clicks": a["clicks"], "impressions": a["impressions"],
                    "ctr": a["clicks"] / imp, "position": a["pw"] / imp})
    return out


def sitemap_urls(url: str, depth=0) -> list[tuple[str, str]]:
    """[(page URL, the child sitemap that lists it)], following a sitemap index."""
    root, err = read_sitemap(url)
    if root is None:
        print(f"warn: sitemap {url}: {err}", file=sys.stderr)
        return []
    ns = sitemap_ns(root)
    locs =[e.text.strip() for e in root.iter(f"{ns}loc") if e.text]
    if root.tag.endswith("sitemapindex") and depth < 2:
        return [pair for sm in locs for pair in sitemap_urls(sm, depth + 1)]
    return [(u, url) for u in locs]


def brand_pattern(cfg: dict) -> re.Pattern:
    """site.json `brand_regex` (name plus misspellings, RE2-compatible so it also works in the GSC UI),
    else the escaped `brand_names`. Case-insensitive."""
    if cfg.get("brand_regex"):
        try:
            pat = re.compile(cfg["brand_regex"], re.I)
        except re.error as e:
            die(f"brand_regex in site.json isn't a valid regex ({e}): {cfg['brand_regex']!r}")
        if pat.search(""):
            die(f"brand_regex in site.json matches an empty string, so every query would count as brand "
                f"(a stray '|' at either end?): {cfg['brand_regex']!r}")
        return pat
    return re.compile("|".join(re.escape(b.lower()) for b in cfg["brand_names"]) or r"(?!x)x", re.I)


def split_totals(rows: list[dict], brand: re.Pattern) -> dict:
    b = [r for r in rows if brand.search(r["query"])]
    nb = [r for r in rows if not brand.search(r["query"])]
    s = lambda rs, k: sum(r[k] for r in rs)  # noqa: E731
    return {"brand_impr": s(b, "impressions"), "brand_clicks": s(b, "clicks"),
            "nonbrand_impr": s(nb, "impressions"), "nonbrand_clicks": s(nb, "clicks")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", required=True)
    ap.add_argument("--data", help="GSC folder (default: latest under data/gsc)")
    ap.add_argument("--sitemap", action="store_true", help="also fetch the sitemap to find zero-impression pages")
    ap.add_argument("--min-impr", type=int, default=0, help="impression floor for gap tables (default: auto)")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--keep-variants", action="store_true",
                    help="don't merge /x.html, /x, http/https and #fragment URLs into one page")
    a = ap.parse_args()

    cfg = load_site(a.site)
    data = Path(a.data) if a.data else latest_subdir(site_dir(a.site) / "data" / "gsc")
    if not data or not data.is_dir():
        die("no GSC data - run gsc_pull.py pull or drop UI CSV exports into data/gsc/<date>/")
    queries = read_metrics_csv(find(data, "queries.csv"))
    pages = read_metrics_csv(find(data, "pages.csv"))
    qp = read_metrics_csv(find(data, "query_page.csv"))
    recent = {r["page"]: r for r in read_metrics_csv(find(data, "pages_recent.csv"))}
    prior = {r["page"]: r for r in read_metrics_csv(find(data, "pages_prior.csv"))}
    q_files = {w: find(data, f"queries_{w}.csv") for w in ("recent", "prior")}
    q_recent = read_metrics_csv(q_files["recent"])
    q_prior = read_metrics_csv(q_files["prior"])
    qp_recent = read_metrics_csv(find(data, "query_page_recent.csv"))
    totals = {}
    tpath = find(data, "totals.csv")
    if tpath.exists():
        with tpath.open(newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                totals[(r["window"], r["scope"])] = {k: float(r[k] or 0) for k in ("clicks", "impressions")}
    if not queries and not pages:
        die(f"no queries/pages CSV found in {data}")

    # Google reporting several URL strings for one page means redirects or canonicals disagree. Grouped loosely
    # (also www/apex and trailing slash), though only http/https and .html variants are merged below.
    variants = defaultdict(set)
    for p in pages:
        variants[variant_key(canon(p["page"]))].add(p["page"])
    variants = {k: sorted(v) for k, v in variants.items() if len(v) > 1}
    if not a.keep_variants:
        pages = merge_pages(pages)
        qp = merge_pages(qp, ("query", "page")) if qp else qp
        qp_recent = merge_pages(qp_recent, ("query", "page")) if qp_recent else qp_recent
        recent ={r["page"]: r for r in merge_pages(list(recent.values()))}
        prior = {r["page"]: r for r in merge_pages(list(prior.values()))}

    brand = brand_pattern(cfg)
    nonbrand = [q for q in queries if not brand.search(q["query"].lower())]
    imps = sorted(q["impressions"] for q in nonbrand) or [0]
    floor = a.min_impr or max(50, int(imps[int(len(imps) * .75)]))

    by_query = defaultdict(list)
    by_page = defaultdict(list)
    for r in qp:
        by_query[r["query"]].append(r)
        by_page[r["page"]].append(r)

    def top_page(q):
        rs = by_query.get(q)
        return max(rs, key=lambda r: r["impressions"])["page"] if rs else ""

    # 1 + 3: questions (question word, or 8+ words) with impressions and few clicks
    long_q = [dict(q, top_page=top_page(q["query"])) for q in nonbrand
              if LONG_Q.match(q["query"].strip()) or QUESTION.match(q["query"].strip())]
    long_q.sort(key=lambda r: -r["impressions"])

    # page 2-3: non-brand queries Google is already testing the site for (avg position 11-30, last 28 days),
    # and how many of last window's 11-30 queries reached the top 10. The ranking page comes from the same
    # 28 days (query_page_recent.csv); the 16-month pairs could point at a page that used to rank.
    recent_by_query = defaultdict(list)
    for r in qp_recent:
        recent_by_query[r["query"]].append(r)

    def recent_top_page(q):
        rs = recent_by_query.get(q)
        return max(rs, key=lambda r: r["impressions"])["page"] if rs else ""

    prior_pos = {r["query"]: r["position"] for r in q_prior}
    recent_pos = {r["query"]: r["position"] for r in q_recent}
    page23 = [dict(q, prior_pos=prior_pos.get(q["query"], ""), top_page=recent_top_page(q["query"]))
              for q in q_recent if 11 <= q["position"] <= 30 and not brand.search(q["query"])]
    page23.sort(key=lambda r: -r["impressions"])
    prior23 = [q for q in q_prior if 11 <= q["position"] <= 30 and not brand.search(q["query"])]
    promoted = [q["query"] for q in prior23 if 0 < recent_pos.get(q["query"], 99) <= 10]

    # brand vs non-brand, last 28 days vs the 28 before. Query rows leave out anonymised queries and rows past
    # Google's reporting limits; the site total (totals.csv) minus the listed rows shows how much that is.
    trend = []
    for key, window, rows in (("recent", "last 28 days", q_recent), ("prior", "prior 28 days", q_prior)):
        tot = totals.get((key, "web"))
        ai = totals.get((key, "generativeAi"))
        if not q_files[key].exists() and not tot:
            continue  # neither the query export nor the totals: nothing to say about this window
        t = split_totals(rows, brand)
        if not q_files[key].exists():  # totals only: the brand split is unknown, not zero
            t = {k: "" for k in t}
        trend.append({"window": window, **t,
                      "site_impr": tot["impressions"] if tot else "", "site_clicks": tot["clicks"] if tot else "",
                      "other_impr": max(0, tot["impressions"] - (t["brand_impr"] or 0) - (t["nonbrand_impr"] or 0))
                      if tot and q_files[key].exists() else "",
                      "queries_11_30": sum(1 for q in rows if 11 <= q["position"] <= 30 and not brand.search(q["query"]))
                      if q_files[key].exists() else "",
                      "ai_impr": ai["impressions"] if ai else "", "ai_clicks": ai["clicks"] if ai else ""})

    # 4: buying-intent / comparison queries, flag positions 4-20
    comm = [dict(q, top_page=top_page(q["query"]), zone="4-20" if 4 <= q["position"] <= 20 else "")
            for q in queries if COMMERCIAL.search(q["query"])]
    comm.sort(key=lambda r: (r["zone"] != "4-20", -r["impressions"]))

    # 1: CTR gaps - high impressions, CTR far below the position baseline
    gaps = []
    for q in nonbrand:
        if q["impressions"] >= floor and q["position"] <= 30:
            exp = expected_ctr(q["position"])
            if q["ctr"] < exp * .5:
                gaps.append(dict(q, expected=exp, missed=int(q["impressions"] * (exp - q["ctr"])),
                                 top_page=top_page(q["query"])))
    gaps.sort(key=lambda r: -r["missed"])

    # 5: striking-distance pages (avg pos 4-20) with their top queries -> title/H1 source
    striking = []
    for p in pages:
        if 4 <= p["position"] <= 20 and p["impressions"] >= floor:
            tq = sorted(by_page.get(p["page"], []), key=lambda r: -r["impressions"])[:5]
            striking.append(dict(p, top_queries="; ".join(f"{r['query']} ({int(r['impressions'])}, p{r['position']:.0f})" for r in tq)))
    striking.sort(key=lambda r: -r["impressions"])

    # 30: decaying pages (last 28d vs prior 28d)
    decay = []
    for url, pr in prior.items():
        rc = recent.get(url, {"clicks": 0, "impressions": 0, "position": 0})
        if pr["clicks"] >= 10 and rc["clicks"] < pr["clicks"] * .7:
            decay.append({"page": url, "clicks_prior": pr["clicks"], "clicks_recent": rc["clicks"],
                          "change": (rc["clicks"] - pr["clicks"]) / pr["clicks"],
                          "pos_prior": pr["position"], "pos_recent": rc.get("position", 0)})
    decay.sort(key=lambda r: r["change"])

    # 18: cannibalisation - one query split across several pages
    cannibal = []
    for q, rs in by_query.items():
        tot = sum(r["impressions"] for r in rs)
        big = [r for r in rs if r["impressions"] >= .2 * tot]
        if tot >= max(50, floor // 2) and len(big) >= 2:
            cannibal.append({"query": q, "impressions": tot,
                             "pages": "; ".join(f"{r['page']} (p{r['position']:.0f})" for r in sorted(big, key=lambda r: -r["impressions"]))})
    cannibal.sort(key=lambda r: -r["impressions"])

    # 18: thin / dead pages
    page_imp = {p["page"]: p["impressions"] for p in pages}
    prune = [p for p in pages if p["impressions"] < 20]
    per_sitemap = []
    if a.sitemap and cfg.get("sitemap"):
        # Match exactly first, then loosely (www, trailing slash, http). A loose match counts as seen and is never
        # sent to the prune list: the page is getting impressions under a sibling URL.
        loose = defaultdict(float)
        for p, i in page_imp.items():
            loose[variant_key(p)] += i
        by_sm = defaultdict(lambda: [0, 0])
        for u, sm in sitemap_urls(cfg["sitemap"]):
            key = u if a.keep_variants else canon(u)
            imp = page_imp.get(key, page_imp.get(u))
            if imp is None:
                imp = loose.get(variant_key(key))
            by_sm[sm][0] += 1
            if imp:
                by_sm[sm][1] += 1
            elif imp is None:
                prune.append({"page": u, "clicks": 0, "impressions": 0, "ctr": 0, "position": 0})
        per_sitemap = [{"sitemap": sm, "urls": n, "with_impressions": k, "share": k / n if n else 0}
                       for sm, (n, k) in sorted(by_sm.items())]
    prune.sort(key=lambda r: r["impressions"])

    # 6: internal link suggestions -> target pages at pos 4-15
    links = []
    page_tokens = {p: set().union(*(tokens(r["query"]) for r in rs)) for p, rs in by_page.items()}
    for t in [p for p in pages if 4 <= p["position"] <= 15 and p["impressions"] >= floor][:40]:
        tq = [r for r in by_page.get(t["page"], []) if not brand.search(r["query"].lower())]
        if not tq:
            continue
        anchor = max(tq, key=lambda r: (r["clicks"], r["impressions"]))["query"]
        at = tokens(anchor)
        cands = []
        for src, st in page_tokens.items():
            if src == t["page"]:
                continue
            overlap = len(at & st)
            if overlap >= min(2, len(at)):
                cands.append((overlap, page_imp.get(src, 0), src))
        for overlap, imp, src in sorted(cands, reverse=True)[:5]:
            links.append({"source": src, "anchor": anchor, "target": t["page"], "target_pos": t["position"],
                          "source_impr": imp, "overlap": overlap})

    T = a.top
    out = run_dir(a.site)
    summary = ["## 0. Trend: brand vs non-brand, page 2–3, AI features\n"]
    if trend:
        summary += [
            "Brand = queries matching `brand_regex` (or `brand_names`). Non-brand impressions growing is the honest "
            "sign the site ranks for something other than its name. `other_impr` is the site total minus the "
            "listed queries: impressions outside the returned query rows (anonymised queries and rows past "
            "Google's reporting limits), which can't be split into brand or non-brand. `ai_*` is Google's "
            "generative AI features (AI Overviews + AI Mode combined), if the API returned it.\n",
            md_table(trend, ["window", "site_impr", "brand_impr", "brand_clicks", "nonbrand_impr", "nonbrand_clicks",
                             "other_impr", "queries_11_30", "ai_impr", "ai_clicks"],
                     {k: intf for k in ("site_impr", "brand_impr", "brand_clicks", "nonbrand_impr", "nonbrand_clicks",
                                        "other_impr", "ai_impr", "ai_clicks")}),
            f"Moved from positions 11–30 (prior window) into the top 10: {len(promoted)} of {len(prior23)} non-brand "
            "queries" + (f" ({', '.join(promoted[:10])})" if promoted else "") + ".\n"]
    else:
        summary.append("_No 28-day query files (`queries_recent.csv`, `queries_prior.csv`); re-run `gsc_pull.py pull`._\n")
    if variants:
        ex = "; ".join(" = ".join(v) for v in list(variants.values())[:3])
        summary.append(f"**{len(variants)} URL group(s) look like one page reported under several URLs** (e.g. {ex}). "
                       "If they really are the same page, redirect every variant to one URL in one hop and make the "
                       "canonical, sitemap and internal links use that exact string (`launch_check.py` shows where they "
                       "disagree). If they are different pages (e.g. `/guide.html` and `/guide`), re-run with "
                       "`--keep-variants`. The tables below merge http/https and `.html` variants only.\n")
    md = [f"# Opportunities — {cfg['domain']}\n",
          f"Data: `{data}`. Non-brand impression floor for gap tables: {floor:,}.\n",
          *summary,
          "## 1. CTR gaps (lots of impressions, CTR well below the norm for that position)\n",
          "Look at what Google shows for each query. Rewrite the title and meta description, or add an answer block.\n",
          md_table(gaps[:T], ["query", "impressions", "clicks", "ctr", "expected", "position", "missed", "top_page"],
                   {"impressions": intf, "clicks": intf, "ctr": pct, "expected": pct, "position": pos}),
          "## 2. Questions (start with who/what/why/how/…, or 8+ words, the kind people type into AI chat)\n",
          "Each is a question Google already tested the site on. Add the exact question as an H2 on `top_page`, "
          "with a 2-sentence answer containing one concrete fact; a cluster with no page that fits is a new page.\n",
          md_table(long_q[:T], ["query", "impressions", "clicks", "ctr", "position", "top_page"],
                   {"impressions": intf, "clicks": intf, "ctr": pct, "position": pos}),
          "## 3. Comparison / buying-intent queries\n",
          "Rows marked `4-20` are close to page one: refresh that page or create a dedicated comparison page.\n",
          md_table(comm[:T], ["zone", "query", "impressions", "clicks", "position", "top_page"],
                   {"impressions": intf, "clicks": intf, "position": pos}),
          "## 4. Striking-distance pages (avg position 4–20)\n",
          "Rewrite the title and H1 from the queries the page already gets.\n",
          md_table(striking[:T], ["page", "impressions", "clicks", "position", "top_queries"],
                   {"impressions": intf, "clicks": intf, "position": pos}),
          "## 5. Decaying pages (last 28d vs prior 28d)\n",
          "Refresh pricing, screenshots and examples, and add a visible 'Updated' date.\n",
          md_table(decay[:T], ["page", "clicks_prior", "clicks_recent", "change", "pos_prior", "pos_recent"],
                   {"clicks_prior": intf, "clicks_recent": intf, "change": pct, "pos_prior": pos, "pos_recent": pos}),
          "## 6. Cannibalisation (one query split across pages)\n",
          md_table(cannibal[:T], ["query", "impressions", "pages"], {"impressions": intf}),
          "## 7. Prune / merge candidates (<20 impressions in the window)\n",
          "Merge into a stronger page with a 301 redirect, or delete it. Check backlinks and conversions first.\n",
          md_table(prune[:T], ["page", "impressions", "clicks"], {"impressions": intf, "clicks": intf}),
          "## 8. Internal link suggestions (for pages at position 4–15)\n",
          "Before adding a link, read the source page and confirm the anchor fits naturally there. Use 3–5 links per target.\n",
          md_table(links[:T * 2], ["source", "anchor", "target", "target_pos", "overlap"], {"target_pos": pos}),
          "## 9. Page 2–3 queries (non-brand, avg position 11–30, last 28 days)\n",
          "Google is already testing the site for these. Improve the page that ranks for them before writing "
          "anything new.\n",
          md_table(page23[:T], ["query", "impressions", "clicks", "position", "prior_pos", "top_page"],
                   {"impressions": intf, "clicks": intf, "position": pos,
                    "prior_pos": lambda v: pos(v) if isinstance(v, float) else v}),
          "## 10. Sitemaps: share of listed URLs seen in search\n",
          "A URL with impressions is certainly indexed; one without may or may not be. A child sitemap far below the "
          "others points at a template problem; check Indexing → Pages filtered to that sitemap.\n",
          md_table(per_sitemap, ["sitemap", "urls", "with_impressions", "share"], {"share": pct})
          if per_sitemap else "_Run with `--sitemap` (and `sitemap` set in site.json)._\n"]
    (out / "opportunities.md").write_text("\n".join(md), encoding="utf-8")
    (out / "opportunities.json").write_text(json.dumps({
        "data": str(data), "floor": floor, "trend": trend, "promoted_11_30": promoted,
        "url_variants": variants, "ctr_gaps": gaps[:100], "long_questions": long_q[:100],
        "commercial": comm[:100], "striking": striking[:100], "decay": decay[:100],
        "cannibal": cannibal[:100], "prune": prune[:200], "links": links[:200], "page_2_3": page23[:200],
        "sitemaps": per_sitemap}, indent=1), encoding="utf-8")
    print(out / "opportunities.md")
    print(f"gaps={len(gaps)} questions={len(long_q)} commercial={len(comm)} striking={len(striking)} "
          f"decay={len(decay)} cannibal={len(cannibal)} prune={len(prune)} links={len(links)} "
          f"page_2_3={len(page23)} url_variants={len(variants)}")


if __name__ == "__main__":
    main()
