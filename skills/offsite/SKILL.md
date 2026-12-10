---
name: offsite
description: Builds a drafts-only off-site queue for a seo-kingdom site from the pages AI assistants actually cite (or, for a new site, its buyer questions). Covers listicle and review authors to email, Reddit threads worth a useful link-free reply, profile pages (G2, Capterra, Crunchbase, GitHub, LinkedIn, X, YouTube, Product Hunt) whose description doesn't match the one-sentence positioning, YouTube comparison-video ideas, and cross-posting articles without competing with the original. Never sends or posts anything. Use when the user says "offsite seo", "outreach queue", "get us into the listicles", "reddit opportunities", or "profile consistency check".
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
- Web search `site:reddit.com <problem phrase>` (the problem the product solves, not its category) for the 5 most-missed buyer questions. If `citations.csv` is empty (a new site), use the buyer questions in `questions.md` instead, and also search `<problem phrase> reddit` to find threads that already rank on Google's first page. Prefer threads that rank or appear in `citations.csv`, and niche subreddits where people ask this exact question over big generic ones.
- Before drafting for a subreddit, read its current sidebar, rules and pinned posts; many allow self-promotion only in a weekly thread or on one day. Note what you found next to the draft.
- For each thread worth answering: the URL, its age, and a **draft reply that gives the full answer without a link**. Disclose the affiliation in the first line ("I work on X"). Name the product, but **don't link it by default**: a useful mention makes interested readers search the name, and links are what get comments removed. Add a link only where the subreddit's rules allow it and the user asks.

## 3. Profile consistency
- For each URL in `site.json.profile_urls`, plus the GitHub README if it exists, fetch the description and compare it with the one sentence in `profile.md`.
- Output a table: profile | current description | matches? | suggested replacement (the exact sentence).
- Every profile should use the same name and link back to the site, and appear in the homepage's Organization `sameAs` (`launch_check.py` checks that). List obvious profiles that don't exist yet (GitHub, LinkedIn, X, YouTube, the category's free listing or review sites) as items for the user to create.

## 4. YouTube
- If comparison queries or questions are missing, suggest 1–2 **real** comparison videos: a title phrased as the buyer's question, a shot list of a genuine side-by-side task, and a description that opens with the one sentence.

## 5. Cross-posting (only if the user publishes articles)
- If the user wants an article from their site on dev.to, Hashnode, Medium or LinkedIn: publish on their own site first and wait until Google has indexed it, keep their version the most complete, and open the copy with a link to the original. dev.to (`canonical_url`), Hashnode (republishing) and Medium (Import a story) can point a canonical at the original; LinkedIn can't. A canonical on someone else's site is only a hint to Google, so for a new domain a shorter, different angle per platform is the safer draft.

## 6. Queue format
Output one markdown checklist grouped by type, highest-impact items first. Each item has: the target URL, why it matters (which questions, how many citations), and the draft text.

## Rules
- Never contact anyone, submit forms, post, or create accounts. Drafts only.
- Don't scrape personal contact data beyond what the page itself publishes.
- Drafts must be truthful. Proof points come only from `profile.md`.
- Every draft gives its whole answer in the post itself, discloses the affiliation, and never asks for upvotes, likes or reposts.
