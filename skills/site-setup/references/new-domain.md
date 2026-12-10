# New or relaunched domain

Use this when the site is new, has moved domain, or Search Console shows little non-brand data (roughly under 500
non-brand impressions in the last 28 days). `$P` is the plugin folder; `$S` the site folder.

## A. Checks the agent runs

```bash
python3 $P/scripts/launch_check.py --site <domain>        # hosts, redirects, robots, sitemaps, canonicals, links, entity markup, favicon
python3 $P/scripts/ai_access_check.py --site <domain>     # crawler access, bot walls, noindex, raw HTML
```

Put one URL per page template in `key_urls` (home, pricing, one blog post, one comparison page, one docs page…),
so a problem in a template shows up once instead of being missed. Fix every **Problem** before launch. Notes are
judgment calls.

What "right" looks like:
- One canonical origin (`canonical_origin` in site.json, apex or www, not both). Every other variant (http, the
  other host, the other trailing slash) reaches it in **one** 301 or 308, then 200.
- `robots.txt` allows everything that should be indexed and has a `Sitemap:` line pointing at the sitemap index.
  Never use robots.txt to hide a page you want out of the index: Google can't see a noindex on a page it can't
  crawl, so a blocked page can still be indexed from links. Use `noindex` on a crawlable page instead.
- A sitemap index with one child sitemap per template. `lastmod` set only when a page's content meaningfully
  changes (Google ignores `priority` and `changefreq`, and ignores `lastmod` it can't trust).
- Every indexable page has a self-referencing, absolute https canonical with no parameters. The canonical, the
  sitemap `<loc>` and internal links are the **exact same string**.
- Real `<a href>` links in the HTML. Rule of thumb (judgment, not a Google number): every page you want ranked is
  within three clicks of the homepage and gets at least two internal links, with anchor text that names the
  target, on the day it ships.
- Homepage JSON-LD: `WebSite` with `name` (and `alternateName` if people use another form) and `Organization` with
  `logo` and `sameAs` listing every profile in `profile_urls`. A crawlable, square favicon (Google requires at
  least 8×8 and recommends larger than 48×48).
- No leftover `noindex` from staging, in the HTML or in an `X-Robots-Tag` header.

If launch_check reports problems in the site's own code and `repo` is set, propose the fixes like any other change:
diff first, user approves, then edit on a branch.

## B. Steps the user does (their accounts)

Give the user these as a checklist, then check what you can afterwards.

1. **Search Console: a Domain property.** Add the site as a *Domain* property (Search Console → Add property →
   Domain). It needs a DNS TXT record at the registrar or DNS host, covers every subdomain and both http and
   https, and the record should stay forever. URL-prefix properties still work with seo-kingdom (`gsc_property`
   accepts both); prefer Domain when the user controls DNS.
2. **Submit the sitemap(s).** Sitemaps → submit the index and **each child sitemap**, so Indexing → Pages can be
   filtered per sitemap (per template).
3. **Bing Webmaster Tools.** Sign in and choose *Import from Google Search Console*: it copies the verified site and
   sitemaps in about a minute. Its **AI Performance** report shows which pages Copilot and Bing's AI answers cite,
   with sampled queries. Export it to `$S/data/bing/` from time to time; the weekly loop reads it.
4. **Cloudflare (if used): Security → Bots → AI crawlers.** Look before launch and write down what's set. Allowing
   search crawlers (Googlebot, Bingbot, OAI-SearchBot, Claude-SearchBot, PerplexityBot) is separate from blocking
   training crawlers (GPTBot, ClaudeBot, CCBot): you can block training and still appear in AI search. Google-Extended
   is separate again: it controls use in Google's AI products such as Gemini, not Google Search. Check that a
   "block AI" setting doesn't also catch crawlers that do both search and training, then re-run `ai_access_check.py`.
5. **Look at what Google renders.** For one URL per template: URL Inspection → *Test live URL* → *View tested page*:
   the rendered HTML, screenshot, resources and JavaScript console. If prices, the main answer or internal links
   are missing there, the crawler doesn't see them either. Compare with view-source.
6. **Request indexing**: the homepage first, then the most important pages. There's a daily quota, and asking again
   for the same URL doesn't make it faster. Crawling takes a few days to a few weeks.
7. **IndexNow (optional; Bing, Yandex, Seznam, Naver, Yep and others, not Google).** The agent runs
   `python3 $P/scripts/indexnow.py key --site <domain>`; the user deploys the `<key>.txt` file it prints at the site
   root (or the agent adds it to `repo`); then `indexnow.py check`. After that, the weekly loop submits changed URLs.
8. **Analytics.** GA4 has a built-in **AI Assistant** channel (chatgpt, gemini, claude, perplexity, copilot…
   referrals). It only sees visits that carry a referrer, so it undercounts; first-party analytics on the host
   (Vercel, Cloudflare, Plausible…) is a useful cross-check. Watch it as its own channel, not inside Referral.
9. **Core Web Vitals.** The Search Console report says "No data available" until the site has enough Chrome
   traffic (a 28-day window). Until then use PageSpeed Insights lab data, one URL per template, and fix templates,
   not single pages.
10. **Profiles.** Claim the same name with the same one-sentence description (from `profile.md`) and a link back on
    GitHub, LinkedIn, X, YouTube and the free listing or review sites in the category. Put each URL in
    `profile_urls` and in the Organization `sameAs`.

## C. What to build, in order

The weekly loop's "one page a week" rule is for established sites. A new domain first needs its foundation:

1. **Brand site (about 5 pages):** home, the product, pricing, about, and one page that shows the product working.
   The only search it must win is the brand name. Homepage title = brand + what it is.
2. **About 10 buying-intent pages**, from real research (GSC queries if any, competitors in `profile.md`, the buyer
   questions): "<category> for <who>", "<competitor> alternative", "<you> vs <them>", "<category> pricing". Each
   says what it is, who it's for and what it costs in the first screen, has one call to action, follows
   `$P/skills/weekly/references/page-patterns.md`, and links to the others. Link them from the pages that already
   get brand traffic.
3. **Supporting guides** for each buying-intent page, from opportunities table 2 (questions) and table 9 (page 2–3
   queries), grouped by the page they support. Each guide links up to its buying-intent page with descriptive anchor
   text; that page links back down.
4. **Programmatic pages last**, only with unique data on every page, one template with its own sitemap, and only
   while that sitemap's indexed share holds up (Google's scaled content abuse policy covers mass-produced pages,
   however they're made).

Don't wait for brand impressions before step 2 if the pages are ready and true; do wait for the homepage to be
indexed. Every fact still comes from `profile.md` or the user.

## D. What to watch, weeks 1–8 (a guide, not a Google schedule)

Search Console is the scoreboard for the first two months; third-party rank trackers lag badly on new domains.

- **Week 1: Indexing → Pages, filtered per sitemap.** "Discovered – currently not indexed": Google knows the URL but
  hasn't crawled it (patience, internal links). "Crawled – currently not indexed": it chose not to index it, which
  often points at thin or duplicate pages in that template; look before concluding.
- **Weekly: brand vs non-brand** (opportunities table 0). The UI equivalent: Performance → Query → Custom (regex) →
  `brand_regex`, "Matches" vs "Doesn't match".
- **Weeks 2–4: question queries** (table 2). Each one is an H2 or a page.
- **Weeks 3–6: page 2–3 queries** (table 9). Improve the page that ranks for them before writing anything new.
- **Monthly from week 4: generative AI** (table 0's `ai_*` columns, or Search Console's Generative AI report). Empty
  usually means not enough AI impressions yet.
- **Crawl stats** (Settings → Crawl stats): is Googlebot coming back, and spending its time on key templates rather
  than parameters and 404s?
- React to the 28-day trend, not a single day. New pages get tested, swing, and settle.
