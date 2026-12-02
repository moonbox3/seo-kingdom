---
name: opportunities
description: Mines Google Search Console data for a site into ranked SEO work queues. Covers searches with many impressions but few clicks, long 8+ word questions (the kind people type into ChatGPT), comparison and "alternatives" searches, pages stuck at positions 4–20, decaying pages, cannibalisation, pages to prune, and internal-link suggestions (source / anchor / target / position). Use when the user says "find SEO opportunities", "analyze search console", "what pages should I refresh", "striking distance", "internal linking pass", or "GSC gaps" for a domain set up in seo-kingdom.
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
   It writes `$S/runs/<today>/opportunities.md` and `.json` with 8 tables: CTR gaps, long questions, comparison queries, striking-distance pages, decay, cannibalisation, prune candidates, and internal links.

3. **Interpret. Don't just repeat the tables.** Open `opportunities.md`, then:
   - For the top 3–5 rows in tables 1–4, fetch `top_page` and check whether it **actually answers** the query. A query with no page that answers it is the real gap.
   - Group queries that share an intent. Three variants of one question count as one opportunity.
   - Tables 6 and 7 suggest merges or deletions. Present them as proposals with a 301 target. Never delete anything.
   - Table 8 gives raw link suggestions. Before showing the table, read each source page and drop any row where the anchor text wouldn't read naturally.

4. **Report** a short ranked list. For each item: page, evidence (impressions, position, CTR), the proposed change, and the expected effect. Recommend **one** item to do this week; that's the job of `/seo-kingdom:weekly`.

## The two GSC UI regexes (if the user wants to look in the UI themselves)
- Long questions: `^(?:\S+\s+){7,}\S+$`
- Buying intent: `\b(vs|versus|compare|compared|comparing|comparisons?|alternatives?|competitors?|instead of|replacements?|better than|difference between|switch from|switching from)\b`

Paste either into Performance → Search results → Query filter → Custom (regex).

## Rules
- Brand queries are left out of the gap tables (they match `brand_names` in `site.json`).
- The CTR curve is a rough baseline. Describe a gap as "well below normal", not as an exact number of lost clicks.
- Read-only: this skill never edits the site.
