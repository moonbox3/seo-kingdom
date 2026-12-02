---
name: offsite
description: Builds a drafts-only off-site queue for a seo-kingdom site from the pages AI assistants actually cite. Covers listicle and review authors to email, Reddit threads worth a useful reply, profile pages (G2, Capterra, Crunchbase, GitHub, LinkedIn, Product Hunt) whose description doesn't match the one-sentence positioning, and YouTube comparison-video ideas. Never sends or posts anything. Use when the user says "offsite seo", "outreach queue", "get us into the listicles", "reddit opportunities", or "profile consistency check".
---

# seo-kingdom:offsite

```bash
P="${CLAUDE_PLUGIN_ROOT}"                    # plugin code (scripts, references). If empty (Codex, or any shell outside a plugin session), use the folder two levels above this SKILL.md
D="${SEO_KINGDOM_HOME:-$HOME/.seo-kingdom}"  # your data
S="$D/sites/<domain>"
```

Inputs: `$S/citations.csv` (from `/seo-kingdom:ai-visibility`), `$S/profile.md`, and `$S/site.json`.
Output: `$S/runs/<today>/offsite-queue.md`. **Drafts only. You never send emails, post, or comment.** The user does that themselves.

## 1. Cited third-party pages
- From `citations.csv`, take the last 4 weeks of non-own URLs. Rank them by how many buyer questions cite them, giving extra weight to questions where we're **missing** (see the latest `visibility/summary.md`).
- For the top ~10 pages: fetch the page, and note whether we're mentioned, which competitors are, the page type (listicle / review / comparison / docs / forum), and when it was last updated.
- For each listicle or review that leaves us out:
  - find the author and a contact route **as stated on that page or the author's own site**. Don't go digging beyond that.
  - draft a short email with: the exact one-sentence blurb from `profile.md`; one fresh proof point with its date; one sentence on which reader of *their* article is missing our tool and why; and an offer of a screenshot or trial. Make it easy to say yes to.

## 2. Reddit
- Web search `site:reddit.com <problem phrase>` for the 5 most-missed buyer questions. Prefer threads that rank on Google or appear in `citations.csv`.
- For each thread worth answering: the URL, its age, and a **draft reply that's useful even without a link**. Disclose the affiliation ("I work on X"). Leave links out unless the subreddit allows them; suggest putting the URL in the Reddit profile instead.

## 3. Profile consistency
- For each URL in `site.json.profile_urls`, plus the GitHub README if it exists, fetch the description and compare it with the one sentence in `profile.md`.
- Output a table: profile | current description | matches? | suggested replacement (the exact sentence).

## 4. YouTube
- If comparison queries or questions are missing, suggest 1–2 **real** comparison videos: a title phrased as the buyer's question, a shot list of a genuine side-by-side task, and a description that opens with the one sentence.

## 5. Queue format
Output one markdown checklist grouped by type, highest-impact items first. Each item has: the target URL, why it matters (which questions, how many citations), and the draft text.

## Rules
- Never contact anyone, submit forms, post, or create accounts. Drafts only.
- Don't scrape personal contact data beyond what the page itself publishes.
- Drafts must be truthful. Proof points come only from `profile.md`.
