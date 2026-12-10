#!/usr/bin/env python3
"""Day-1 technical check for a new or relaunched domain: can Google find, crawl and index it
under one host, and does it know what the site is called?

  python3 launch_check.py --site example.com [--url URL ...] [--date YYYY-MM-DD]

Checks:
  1. One canonical host: http/https and www/apex variants reach the canonical origin in ONE
     permanent redirect, then 200. Key URLs answer 200 directly; their trailing-slash twin
     redirects to them in one hop.
  2. robots.txt lists the sitemap on a `Sitemap:` line and doesn't block Googlebot from key URLs.
  3. Sitemaps: a sitemap index with one child per template is easiest to read in Search Console;
     URL counts per child; `lastmod` stamped with the same date on most URLs (a deploy stamp,
     which teaches Google to ignore lastmod); http or off-host URLs; key URLs missing.
  4. Canonical, sitemap URL and internal links are the exact same string for each key URL.
     Internal links that point at a variant (http, other host, other trailing slash) are listed.
     Key URLs that no other inspected page links to are listed (a sample, not a full crawl).
  5. Homepage structured data: WebSite (name, alternateName) and Organization (logo, sameAs
     covering profile_urls in site.json); a crawlable, square favicon (Google: at least 8x8, larger
     than 48x48 recommended).

Writes $SEO_KINGDOM_HOME/sites/<d>/runs/<date>/launch-check.{md,json}. Read-only: it only sends GET
requests with a normal browser user agent. The checks a script can't do (Search Console live test,
Bing import, Cloudflare settings, analytics) are in skills/site-setup/references/new-domain.md.
"""
import argparse
import json
import struct
import sys
import urllib.robotparser
from collections import Counter
from pathlib import Path
from urllib.parse import urljoin, urlparse

sys.path.insert(0, str(Path(__file__).parent))
from _common import host_matches, load_site, md_table, run_dir  # noqa: E402
from _web import (canonical_problems, fetch, noindex_sources, parse, read_sitemap,  # noqa: E402
                  redirect_chain, sitemap_ns, variant_key)

NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
PERMANENT = (301, 308)
ORG_TYPES = {"Organization", "Corporation", "LocalBusiness", "OnlineBusiness", "OnlineStore",
             "NGO", "EducationalOrganization", "SoftwareCompany"}


def origin_of(url: str) -> str:
    u = urlparse(url)
    return f"{u.scheme}://{u.netloc}"


def fmt_chain(hops) -> str:
    return " → ".join(f"{h[1]} {h[0]}" for h in hops)


# ---------- 1. hosts and redirects ----------

def check_hosts(origin: str, key_urls: list[str], problems, notes) -> list[dict]:
    host = urlparse(origin).hostname or ""
    bare = host.removeprefix("www.")
    want = origin + "/"
    rows = []
    for scheme in ("https", "http"):
        for h in (bare, "www." + bare):
            start = f"{scheme}://{h}/"
            hops = redirect_chain(start)
            end = hops[-1]
            redirects = hops[:-1]
            row = {"start": start, "hops": len(redirects), "end": f"{end[1]} {end[0]}", "chain": fmt_chain(hops)}
            rows.append(row)
            if start == want:
                if redirects:
                    problems.append(f"The canonical origin {want} itself redirects: {fmt_chain(hops)}. "
                                    "Set canonical_origin in site.json to where it ends, or fix the redirect.")
                elif end[1] != 200:
                    problems.append(f"{want} answers {end[1]}, not 200.")
                continue
            if isinstance(end[1], str) and end[1].startswith("ERR") and not redirects:
                if h.startswith("www."):
                    notes.append(f"{start} doesn't answer ({end[1]}). Add a DNS record for www that 301s to {want}, "
                                 "since people type it.")
                else:
                    problems.append(f"{start} doesn't answer ({end[1]}).")
                continue
            if end[0] != want or end[1] != 200:
                problems.append(f"{start} doesn't end at {want} with 200: {fmt_chain(hops)}")
            elif len(redirects) > 1:
                problems.append(f"{start} takes {len(redirects)} redirects to reach {want} (want one): {fmt_chain(hops)}")
            elif redirects and redirects[0][1] not in PERMANENT:
                problems.append(f"{start} redirects with {redirects[0][1]} (temporary). Use 301 or 308.")

    for u in key_urls:
        hops = redirect_chain(u)
        if len(hops) > 1:
            problems.append(f"Key URL {u} redirects ({fmt_chain(hops)}). Use the final URL in key_urls, the sitemap, "
                            "canonicals and internal links.")
            continue
        if hops[-1][1] != 200:
            problems.append(f"Key URL {u} answers {hops[-1][1]}.")
            continue
        path = urlparse(u).path
        if path in ("", "/") or "." in path.rsplit("/", 1)[-1]:
            continue
        twin = u[:-1] if u.endswith("/") else u + "/"
        th = redirect_chain(twin)
        rows.append({"start": twin, "hops": len(th) - 1, "end": f"{th[-1][1]} {th[-1][0]}", "chain": fmt_chain(th)})
        end_url, end_status, redirects = th[-1][0], th[-1][1], th[:-1]
        if end_status in (404, 410) and not redirects:
            continue  # the other form simply doesn't exist: fine
        if end_url == u and end_status == 200:
            if len(redirects) > 1:
                problems.append(f"{twin} takes {len(redirects)} redirects to reach {u}: {fmt_chain(th)}")
            elif redirects and redirects[0][1] not in PERMANENT:
                problems.append(f"{twin} redirects to {u} with {redirects[0][1]} (temporary). Use 301 or 308.")
        elif end_status == 200 and not redirects:
            notes.append(f"{twin} and {u} both answer 200. Fine if its canonical points at {u}; a 301 is cleaner.")
        else:
            problems.append(f"{twin} should 301 to {u} (or 404); instead: {fmt_chain(th)}")
    return rows


# ---------- 2-3. robots and sitemaps ----------

def check_sitemaps(sources: list[str], origin: str, problems, notes):
    """Returns (rows per child sitemap, {loc: child})."""
    rows, locs = [], {}
    queue = [(s, None) for s in sources]
    seen = set()
    while queue:
        url, parent = queue.pop(0)
        if url in seen or len(seen) > 60:
            continue
        seen.add(url)
        root, err = read_sitemap(url)
        if root is None:
            problems.append(f"Sitemap {url}: {err}.")
            continue
        ns = sitemap_ns(root)
        if ns and ns != NS:
            notes.append(f"Sitemap {url} uses namespace {ns.strip('{}')}; the current one is {NS.strip('{}')}.")
        if root.tag.endswith("sitemapindex"):
            children = [e.text.strip() for e in root.iter(f"{ns}loc") if e.text]
            rows.append({"sitemap": url, "kind": "index", "urls": len(children), "with_lastmod": "",
                         "same_lastmod": "", "off_host": ""})
            queue.extend((c, url) for c in children)
            continue
        entries = []
        for u in root.iter(f"{ns}url"):
            loc = u.find(f"{ns}loc")
            lm = u.find(f"{ns}lastmod")
            if loc is not None and loc.text:
                entries.append((loc.text.strip(), (lm.text or "").strip()[:10] if lm is not None else ""))
        for loc, _ in entries:
            locs.setdefault(loc, url)
        dated = [lm for _, lm in entries if lm]
        top = Counter(dated).most_common(1)
        share = top[0][1] / len(dated) if dated else 0
        off = [loc for loc, _ in entries if origin_of(loc) != origin]
        rows.append({"sitemap": url, "kind": "urlset", "urls": len(entries), "with_lastmod": len(dated),
                     "same_lastmod": f"{top[0][0]} on {share:.0%}" if top else "", "off_host": len(off)})
        if len(entries) > 50000:
            problems.append(f"Sitemap {url} has {len(entries):,} URLs; the limit is 50,000 per file.")
        if len(dated) >= 10 and share >= .8:
            problems.append(f"Sitemap {url}: {share:.0%} of URLs share lastmod {top[0][0]}. That looks like a deploy "
                            "stamp. Set lastmod only when a page's content meaningfully changes, or leave it out; "
                            "Google ignores lastmod it can't trust.")
        if off:
            problems.append(f"Sitemap {url} lists {len(off)} URL(s) not on {origin}, e.g. {off[0]}. "
                            "List only canonical URLs.")
    urlsets = [r for r in rows if r["kind"] == "urlset"]
    if len(urlsets) == 1 and urlsets[0]["urls"] > 100:
        notes.append(f"One sitemap with {urlsets[0]['urls']:,} URLs. Splitting it into one sitemap per template "
                     "(pages, posts, comparisons, …) under a sitemap index lets Search Console show indexing per "
                     "template; submit each child sitemap there.")
    return rows, locs


# ---------- 5. entity markup and favicon ----------

def jsonld_nodes(blobs: list[str]) -> list[dict]:
    out = []

    def walk(x):
        if isinstance(x, list):
            for i in x:
                walk(i)
        elif isinstance(x, dict):
            if "@type" in x:
                out.append(x)
            for k in ("@graph", "publisher", "author", "provider", "brand"):
                if k in x:
                    walk(x[k])

    for b in blobs:
        try:
            walk(json.loads(b))
        except json.JSONDecodeError:
            out.append({"@type": "_invalid", "raw": b[:80]})
    return out


def types_of(node) -> set:
    t = node.get("@type", [])
    return set(t if isinstance(t, list) else [t])


def image_size(raw: bytes, ctype: str):
    """(width, height) for PNG/ICO/GIF/SVG-ish payloads, else None."""
    if raw[:8] == b"\x89PNG\r\n\x1a\n" and len(raw) >= 24:
        return struct.unpack(">II", raw[16:24])
    if raw[:4] == b"\x00\x00\x01\x00" and len(raw) >= 6:
        n = struct.unpack("<H", raw[4:6])[0]
        sizes = []
        for i in range(min(n, 64)):
            off = 6 + i * 16
            if len(raw) < off + 2:
                break
            sizes.append((raw[off] or 256, raw[off + 1] or 256))
        # prefer the largest square entry; else the largest entry
        square = [s for s in sizes if s[0] == s[1]]
        return max(square or sizes, key=lambda s: s[0] * s[1]) if sizes else None
    if raw[:6] in (b"GIF87a", b"GIF89a") and len(raw) >= 10:
        return struct.unpack("<HH", raw[6:10])
    if "image/svg" in ctype or b"<svg" in raw[:1024].lower():
        return ("svg", "svg")
    return None


def check_entity(home_url: str, page, profile_urls: dict, problems, notes) -> dict:
    nodes = jsonld_nodes(page.jsonld)
    if any(n.get("@type") == "_invalid" for n in nodes):
        problems.append("Homepage has a JSON-LD block that isn't valid JSON.")
    site = next((n for n in nodes if "WebSite" in types_of(n)), None)
    org = next((n for n in nodes if types_of(n) & ORG_TYPES), None)
    summary = {"website": bool(site), "organization": bool(org)}
    if not site:
        problems.append("Homepage has no WebSite structured data. Google uses its `name` (and `alternateName`) as the "
                        "main input for the site name shown in results.")
    else:
        summary["name"] = site.get("name", "")
        summary["alternateName"] = site.get("alternateName", "")
        if not site.get("name"):
            problems.append("WebSite structured data has no `name`.")
        if not site.get("alternateName"):
            notes.append("WebSite structured data has no `alternateName` (an abbreviation or other common form of "
                         "the name). Optional.")
    if not org:
        problems.append("Homepage has no Organization structured data (logo plus sameAs links to every profile "
                        "you own). It ties the brand name to the domain.")
    else:
        same = org.get("sameAs", [])
        same = same if isinstance(same, list) else [same]
        # entries may be strings or node references like {"@id": "..."} / {"url": "..."}
        same = [s if isinstance(s, str) else (s.get("@id") or s.get("url") or "") if isinstance(s, dict) else ""
                for s in same]
        same = [s for s in same if s]
        summary["sameAs"] = same
        if not org.get("logo"):
            problems.append("Organization structured data has no `logo`.")
        have = {s.rstrip("/").lower() for s in same}
        missing = [f"{k}: {v}" for k, v in profile_urls.items() if v and v.rstrip("/").lower() not in have]
        if missing:
            problems.append(f"Organization `sameAs` is missing profiles listed in site.json: {'; '.join(missing)}.")
        if not same and not any(profile_urls.values()):
            notes.append("No profiles to check: fill profile_urls in site.json (GitHub, LinkedIn, X, YouTube, …) "
                         "and list the same URLs in Organization `sameAs`.")

    # Google: the favicon must be square and at least 8x8; larger than 48x48 is recommended.
    icons = [i["href"] for i in page.icons if "apple-touch-icon" not in i["rel"]] or [urljoin(home_url, "/favicon.ico")]
    best_square, any_ok, detail = 0, False, []
    for href in icons[:5]:
        if href.startswith("data:"):
            detail.append("inline data: URI (Google needs a favicon file at a crawlable URL)")
            continue
        r = fetch(href)
        if not r.ok:
            detail.append(f"{href}: HTTP {r.status}")
            continue
        any_ok = True
        size = image_size(r.raw, r.headers.get("content-type", ""))
        if size and size[0] == "svg":
            best_square = max(best_square, 10_000)
            detail.append(f"{href}: SVG")
        elif size:
            detail.append(f"{href}: {size[0]}x{size[1]}")
            if size[0] == size[1]:
                best_square = max(best_square, size[0])
        else:
            detail.append(f"{href}: unknown format ({r.headers.get('content-type', '')})")
    summary["favicon"] = detail
    if not any_ok:
        problems.append(f"No crawlable favicon found ({'; '.join(detail)}). Add one in <head> with <link rel=\"icon\">.")
    elif best_square == 0 and all("unknown format" not in d for d in detail if "HTTP" not in d):
        problems.append(f"No square favicon ({'; '.join(detail)}). Google requires a square icon.")
    elif 0 < best_square < 8:
        problems.append(f"Largest square favicon is {best_square}px; Google requires at least 8x8.")
    elif 0 < best_square <= 48:
        notes.append(f"Largest square favicon is {best_square}px ({'; '.join(detail)}). Google recommends larger than "
                     "48x48 so it stays sharp in results.")
    return summary


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", required=True)
    ap.add_argument("--url", action="append", help="URL(s) to check, one per template; default = key_urls in site.json")
    ap.add_argument("--date", help="run date folder (default today)")
    a = ap.parse_args()

    cfg = load_site(a.site)
    key_urls = a.url or cfg.get("key_urls") or [f"https://{cfg['domain']}/"]
    origin = (cfg.get("canonical_origin") or origin_of(key_urls[0])).rstrip("/")
    home = origin + "/"
    if home not in key_urls:
        key_urls = [home, *key_urls]
    problems, notes = [], []

    host_rows = check_hosts(origin, key_urls, problems, notes)

    robots = fetch(urljoin(home, "/robots.txt"))
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(robots.body.splitlines() if robots.ok else [])
    declared = rp.site_maps() or []
    if isinstance(robots.status, int) and 400 <= robots.status < 500:
        problems.append(f"robots.txt answers {robots.status} (crawlers treat that as 'everything allowed', but there's "
                        "no Sitemap: line). Serve one that allows crawling and lists the sitemap.")
    elif not robots.ok:
        problems.append(f"robots.txt answers {robots.status}. Google treats a server error or an unreachable robots.txt "
                        "as 'crawl nothing'. Fix it first.")
    elif not declared:
        problems.append("robots.txt has no `Sitemap:` line. Add one pointing at the sitemap index.")
    blocked = [u for u in key_urls if not rp.can_fetch("Googlebot", u)]
    if blocked:
        problems.append(f"robots.txt blocks Googlebot from key URLs: {', '.join(blocked)}. "
                        "(To keep a page out of the index, allow crawling and use noindex instead.)")

    sources = declared or ([cfg["sitemap"]] if cfg.get("sitemap") else [])
    if cfg.get("sitemap") and declared and cfg["sitemap"] not in declared:
        notes.append(f"site.json sitemap {cfg['sitemap']} isn't the one robots.txt declares ({', '.join(declared)}).")
    if not sources:
        problems.append("No sitemap found (none in robots.txt or site.json).")
    sm_rows, locs = check_sitemaps(sources, origin, problems, notes) if sources else ([], {})
    loc_by_variant = {}
    for loc in locs:
        loc_by_variant.setdefault(variant_key(loc), loc)

    page_rows, link_variants, linked_from = [], Counter(), {u: set() for u in key_urls}
    entity = {}
    for u in key_urls:
        r = fetch(u)
        p = parse(r.body, r.url or u) if r.ok else None
        canon = canonical_problems(u, p) if p else [f"HTTP {r.status}"]
        noindex = noindex_sources(r, p) if p else []
        in_sm = "yes" if u in locs else (f"as {loc_by_variant[variant_key(u)]}" if variant_key(u) in loc_by_variant
                                         else "no")
        page_rows.append({"url": u, "status": r.status, "canonical": "; ".join(canon) or "ok",
                          "in_sitemap": in_sm, "noindex": "; ".join(noindex)})
        if noindex:
            problems.append(f"{u}: NOINDEX from {' and '.join(noindex)}. A leftover from staging? "
                            "Search engines will drop this page.")
        if canon and p:
            problems.append(f"{u}: canonical: {'; '.join(canon)}.")
        if locs and in_sm == "no":
            problems.append(f"{u} isn't in the sitemap.")
        elif in_sm.startswith("as "):
            problems.append(f"{u} is in the sitemap as a different string ({in_sm[3:]}). Canonical, sitemap and "
                            "internal links should be the exact same URL.")
        if not p:
            continue
        for link in set(p.links):
            if not host_matches(link, cfg["domain"]):
                continue
            if link in linked_from and link != u:
                linked_from[link].add(u)
            want = loc_by_variant.get(variant_key(link))
            if want and want != link:
                link_variants[(link, want)] += 1
                if want in linked_from and want != u:
                    linked_from[want].add(u)
        if u == home:
            try:
                entity = check_entity(home, p, cfg.get("profile_urls") or {}, problems, notes)
            except Exception as e:  # unusual markup shouldn't sink the rest of the report
                problems.append(f"Couldn't check the homepage's structured data ({type(e).__name__}: {e}). "
                                "Validate it with Google's Rich Results Test.")
            if not p.links:
                problems.append("The homepage has no <a href> links in its raw HTML. Google follows real links, "
                                "not onclick handlers or JavaScript navigation.")

    link_rows = [{"link": k[0], "should_be": k[1], "pages": n} for k, n in link_variants.most_common()]
    if link_rows:
        problems.append(f"{len(link_rows)} internal link target(s) use a different URL string than the sitemap "
                        "(see the table). Link to the exact canonical URL.")
    orphans = [u for u, src in linked_from.items() if u != home and not src]
    if orphans and len(key_urls) > 2:
        notes.append(f"No other inspected page links to: {', '.join(orphans)}. Each page you want ranked should have "
                     "at least two internal links with descriptive anchor text, within three clicks of the homepage. "
                     "(Only the key URLs were inspected, so this is a hint, not a crawl.)")

    out = run_dir(a.site, a.date) / "launch-check.md"
    md = [f"# Launch check — {cfg['domain']}\n",
          f"Canonical origin: `{origin}`. Key URLs: {len(key_urls)}. Sitemaps: {', '.join(sources) or 'none'}.\n",
          "## Problems\n", *(f"- {x}" for x in problems or ["No problems found."]), "",
          "## Notes\n", *(f"- {x}" for x in notes or ["None."]), "",
          "## Hosts and redirects\n", md_table(host_rows, ["start", "hops", "end", "chain"]),
          "## Key URLs\n", md_table(page_rows, ["url", "status", "canonical", "in_sitemap", "noindex"]),
          "## Sitemaps\n", md_table(sm_rows, ["sitemap", "kind", "urls", "with_lastmod", "same_lastmod", "off_host"]),
          "## Internal links to a URL variant\n", md_table(link_rows[:50], ["link", "should_be", "pages"]),
          "## Homepage entity\n", "```json", json.dumps(entity, indent=1), "```", "",
          "## Still to check by hand\n",
          "See `skills/site-setup/references/new-domain.md`: the Search Console live test of each template, "
          "Bing import, Cloudflare's AI crawler setting, analytics, and requesting indexing of the homepage.\n"]
    out.write_text("\n".join(md), encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps(
        {"origin": origin, "problems": problems, "notes": notes, "hosts": host_rows, "pages": page_rows,
         "sitemaps": sm_rows, "link_variants": link_rows, "entity": entity}, indent=1), encoding="utf-8")
    print(out)
    for x in problems:
        print(" -", x)
    for x in notes:
        print(" · note:", x)


if __name__ == "__main__":
    main()
