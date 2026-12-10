---
name: opportunities
description: Mines Google Search Console data for a site into ranked SEO work queues. Covers brand vs non-brand trends, searches with many impressions but few clicks, question searches and long 8+ word questions (the kind people type into ChatGPT), comparison and "alternatives" searches, pages stuck at positions 4–20, queries at positions 11–30, decaying pages, cannibalisation, pages to prune, and internal-link suggestions (source / anchor / target / position). Use when the user says "find SEO opportunities", "analyze search console", "what pages should I refresh", "striking distance", "internal linking pass", or "GSC gaps" for a domain set up in seo-kingdom.
---

# seo-kingdom:opportunities

```bash
P="${CLAUDE_PLUGIN_ROOT}"                    # plugin code (scripts, references). If empty (Codex, or any shell outside a plugin session), use the folder two levels above this SKILL.md
D="${SEO_KINGDOM_HOME:-$HOME/.seo-kingdom}"  # your data
S="$D/sites/<domain>"
```

Requires `$S/` (see `/seo-kingdom:site-setup`).

## Steps

1. **Get fresh data.** If the newest folder under `$S/data/gsc/` is more than 6 days old:
   `uv run $P/scripts/gsc_pull.py pull --site <domain>`
   - If it says it isn't authorised or the token expired, follow `$P/skills/opportunities/references/gsc-setup.md`: the user creates the OAuth client if it's missing (part A); you run `auth` and the user signs in to Google in the browser window it opens (part B).
   - Without the API, ask for the UI CSV exports instead (see the fallback in the same file).

2. **Analyse.** Run
   `python3 $P/scripts/opportunities.py --site <domain> --sitemap`
   It writes `$S/runs/<today>/opportunities.md` and `.json`: a trend section (table 0: brand vs non-brand impressions and clicks for the last 28 days vs the 28 before, how many queries moved from positions 11–30 into the top 10, and Google's generative-AI clicks and impressions when the API returns them), a warning when Search Console reports one page under several URLs, then 10 tables: CTR gaps, questions, comparison queries, striking-distance pages, decay, cannibalisation, prune candidates, internal links, page 2–3 queries (positions 11–30), and the share of each child sitemap's URLs seen in search.

3. **Interpret. Don't just repeat the tables.** Open `opportunities.md`, then:
   - For the top 3–5 rows in tables 1–4, fetch `top_page` and check whether it **actually answers** the query. A query with no page that answers it is the real gap.
   - Group queries that share an intent. Three variants of one question count as one opportunity.
   - Tables 6 and 7 suggest merges or deletions. Present them as proposals with a 301 target. Never delete anything. On a new domain (a few months of data or less), skip table 7: pages without impressions there are usually just not crawled yet.
   - Table 9 lists queries Google is already testing the site for. Prefer improving the page that ranks for them over writing a new one.
   - A URL-variant warning means redirects or canonicals disagree; suggest `launch_check.py` (see `/seo-kingdom:site-setup`).
   - In table 10, a child sitemap far below the others points at a template problem. Ask the user to compare with Indexing → Pages filtered to that sitemap (indexed counts aren't in the API).
   - Table 8 gives raw link suggestions. Before showing the table, read each source page and drop any row where the anchor text wouldn't read naturally.

4. **Report** a short ranked list. For each item: page, evidence (impressions, position, CTR), the proposed change, and the expected effect. Recommend **one** item to do this week; that's the job of `/seo-kingdom:weekly`.

## GSC UI regexes (if the user wants to look in the UI themselves)
- Brand: `brand_regex` from `site.json` (e.g. `example|exmaple|example app`). "Matches regex" = brand, "Doesn't match regex" = non-brand. On a new domain this beats Google's built-in branded filter, which needs more volume.
- Questions: `^(who|what|why|how|when|where|which|is|are|can|does|do|should)\b`
- Long questions: `^(?:\S+\s+){7,}\S+$`
- Buying intent: `\b(vs|versus|compare|compared|comparing|comparisons?|alternatives?|competitors?|instead of|replacements?|better than|difference between|switch from|switching from)\b`

Paste any of them into Performance → Search results → Query filter → Custom (regex). Search Console uses RE2 and matches anywhere in the query unless the pattern is anchored with `^`/`$`. Don't rely on case-insensitive matching: write patterns in lowercase (queries are shown in lowercase) or start them with `(?i)`. The scripts always match without regard to case.

## Rules
- Brand queries are left out of the gap tables (they match `brand_regex`, or `brand_names`, in `site.json`).
- Search Console is the source of truth for a new domain; third-party rank trackers lag for weeks. React to 28-day trends, not single days.
- The CTR curve is a rough baseline. Describe a gap as "well below normal", not as an exact number of lost clicks.
- Read-only: this skill never edits the site.
