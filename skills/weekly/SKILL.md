---
name: weekly
description: The weekly SEO + AI-visibility loop for one site. Refreshes Search Console and AI-visibility data, measures last week's change, picks the ONE page most worth improving this week, drafts the change (title/H1 from real queries, question H2 with a direct answer, honest comparison block, internal links, updated date), waits for approval, applies or hands off the edit, and logs it in the changelog. Use when the user says "run the weekly seo loop", "seo weekly for <domain>", "what should I fix this week", or "next seo change".
---

# seo-kingdom:weekly

**One site, one page, one approved change per week, with a changelog.** Never mass-produce pages.

```bash
P="${CLAUDE_PLUGIN_ROOT}"                    # plugin code (scripts, references). If empty (Codex, or any shell outside a plugin session), use the folder two levels above this SKILL.md
D="${SEO_KINGDOM_HOME:-$HOME/.seo-kingdom}"  # your data
S="$D/sites/<domain>"
```

If the user didn't name a site, list `$D/sites/*/` and ask which one.

## 1. Load context
Read `$S/site.json`, `$S/profile.md`, and the top entry of `$S/changelog.md`.

If `aso.enabled` is true, run [aso](../aso/SKILL.md) in weekly mode before web work. Include a separate App Store section with the report path, latest period, rank movement, impressions, downloads, conversion and next experiment or missing evidence. If the app has an `ads.md`, add Apple Ads spend against its cap, downloads and the proposed ad change. Surface it before the web approval gate. Missing or invalid store inputs never block web work. Keep ASO drafts out of the one-page selection and website changelog. Skip silently for missing or disabled ASO.

## 2. Refresh data (skip any step that already ran in the last 6 days)
- `/seo-kingdom:opportunities` steps 1–2 → `runs/<today>/opportunities.md`. If the newest `$S/runs/<date>/opportunities.md` is 6 days old or less, reuse it instead. Either way, `O` is the file used, and "opportunities table N" below means a table in `$O`:
  ```bash
  O="$S/runs/<date of the opportunities run used>/opportunities.md"   # today's if it ran today
  ```
- `/seo-kingdom:ai-visibility`, the API engines whose keys are set (`openai-api`, `anthropic-api`) plus the `claude-code` engine in Claude Code. If the newest `$S/runs/<date>/visibility/summary.md` is 6 days old or less, reuse that run; otherwise run it today. Then set `V` to the run you're using, and read visibility output only from `$V` for the rest of this loop:
  ```bash
  V="$S/runs/<date of the visibility run used>/visibility"   # today's if it ran today
  ```

## 3. Measure last week's change
For the last changelog entry whose **Result** is still empty: compare its baseline with the current numbers. Write the result into that entry.
- **GSC:** that page's row in `pages_recent.csv` (last 28 days) in the newest `$S/data/gsc/<date>/`. `gsc_pull.py pull` writes it; under the CSV fallback it is the user's "Last 28 days" Pages export saved under that name (see the fallback in `$P/skills/opportunities/references/gsc-setup.md`). If it's missing, ask the user for that export before measuring; don't compare against the 16-month `Pages.csv`, since the baseline is a 28-day number.
- **Visibility:** the listed question IDs in `$V/summary.md`.
- The change needs ~2–4 weeks to show in GSC. If it shipped fewer than 14 days ago, write "too early" plus whatever moved.

## 4. Pick ONE page
**New-domain mode.** If the homepage isn't indexed yet, or `$O` table 0 shows fewer than ~500 non-brand impressions in the last 28 days, the site has too little data for the rules below. Instead:
- First, any **Problem** in the newest `$S/runs/<date>/launch-check.md` (re-run `launch_check.py` if it's older than a month). A noindex, a redirect chain or a missing sitemap outranks any page.
- Then the next missing page from the build order in `$P/skills/site-setup/references/new-domain.md` part C: the ~5 brand pages, then the ~10 buying-intent pages. These are new pages, and that's allowed here. If the user wants to ship the brand pages together, draft them as one change; each page still goes through steps 6–7.
- Switch to the rules below once non-brand impressions pass ~500 a month or the build order is done.

Otherwise, gather candidates in this priority order. The first rule that matches, with strong evidence, wins:
1. **An AI states a wrong fact** about us (`$V/summary.md` → wrong facts). Fix our own page so the correct number can't be missed. If the bad claim comes from a third-party page, add it to the `/seo-kingdom:offsite` queue as well.
2. **The AI cites the wrong page of ours**, e.g. an old blog post when a better comparison page exists (`citations.csv`, or the Bing AI Performance export in `data/bing/`). Fix the cited page or point it at the better one; don't write a new page.
3. **A comparison or buying-intent query at position 4–20** (`$O` table 3).
4. **A question with high impressions and few clicks** that the ranking page doesn't actually answer (tables 1–2).
5. **A striking-distance page** whose title or H1 doesn't match the queries it gets (table 4), or a page holding several page 2–3 queries (table 9): improve the page that ranks before writing anything new.
6. **A decaying page** with stale pricing, screenshots or dates (table 5).
7. **A narrow use-case page that doesn't exist yet**, when several missing buyer questions (`$V/summary.md`) share one specific situation. Outside new-domain mode, this is the only case where a *new* page is allowed.

Show the **top 3 candidates**, each with its evidence and the expected gain. Recommend one and let the user choose.

## 5. Audit the chosen page
- `python3 $P/scripts/ai_access_check.py --site <d> --url <page> --expect '<key fact>'`. The pricing, limits and proof on the page must be in the raw HTML, under real `<nav>/<header>/<main>/<h1>` tags.
- Read the page's current title, H1, H2s, opening 100 words, dates, and its internal links in and out.

## 6. Draft the change
Follow `$P/skills/weekly/references/page-patterns.md`. Produce a **diff-style proposal**:
- the title and H1, rewritten from the page's own top GSC queries
- an H2 with the buyer's exact question, answered in the first two sentences with one concrete fact
- for a comparison page: the first H2 is the buyer's question, followed by an honest ~100-word tradeoff that says when the competitor wins
- a visible "Updated <Month YYYY>" line, plus refreshed prices and screenshots flagged for the user. If the site's sitemap sets `lastmod`, update it for this page only (never restamp every URL)
- an **internal-link table** (source | anchor | target | target position), 3–5 rows from `$O` table 8, each checked by reading the source page; for a new page, at least two real `<a href>` links to it on the day it ships, with anchor text that names it, using the exact canonical URL
- if you suggest `llms.txt` or a markdown version of the page, mark it as optional

**Facts come only from `profile.md` or the user.** Mark anything else `[NEEDS FACT]` and ask for it.

## 7. Approval gate
Show the proposal and **stop**. Apply nothing until the user approves, and treat edits to the proposal as part of that approval.

## 8. Apply
- If `site.json.repo` is set: edit the files there on a new branch `seo/<date>-<slug>`. Don't commit or push unless the user asks.
- Otherwise: output copy-paste-ready blocks (title, meta description, H1, new sections, link insertions).

## 9. After it ships
Remind the user, with the exact URLs:
- in GSC, URL Inspection → **Request indexing** for each changed page (only they can do this; there's no API for it)
- Bing and the other IndexNow engines: if `indexnow_key` is set in site.json, run `python3 $P/scripts/indexnow.py submit --site <d> --url <url1> [--url <url2> ...]` with every changed or new URL (a dry run), show the user, and add `--send` once they agree. Otherwise use Bing Webmaster Tools → URL Submission

## 10. Log it
Add a new entry at the top of `$S/changelog.md` using the template in that file: the page, why it was picked, the change, the **baseline numbers** (the page's 28-day row in `pages_recent.csv`; the watched questions' status in `$V/summary.md`), the question IDs to watch, and shipped/indexing status.

## 11. Close
Give a 5-line summary: last week's result, this week's change, the site-level trend from `$O` table 0 (brand vs non-brand impressions, queries moving from 11–30 into the top 10, generative-AI clicks if reported), what to watch, and whether the `/seo-kingdom:offsite` queue has new high-value targets.
If it hasn't been set up yet, suggest scheduling this skill weekly. The user decides.

## Rules
- One page per week. If the user wants more, do the internal-link pass as a second item, not more pages. The exception is new-domain mode's brand pages (step 4).
- Never invent statistics, customer quotes or prices.
- Never delete or redirect pages without explicit approval of each URL.
