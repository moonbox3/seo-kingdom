---
name: site-setup
description: One-time onboarding of a website into the seo-kingdom loop. Interviews the user to write the site's positioning profile (the one-sentence pitch, who it's for and not for, facts with dates, competitors, honest tradeoffs) and ~30 tracked buyer questions plus branded prompts, connects Search Console, and checks that AI crawlers can read the site. Use when the user says "set up seo for <domain>", "add a site to seo-kingdom", "onboard <domain>", or when another seo-kingdom skill finds no site folder for the domain.
---

# seo-kingdom:site-setup

Creates `$S/` (by default `~/.seo-kingdom/sites/<domain>/`), which every other seo-kingdom skill reads.

```bash
P="${CLAUDE_PLUGIN_ROOT}"                    # plugin code (scripts, references). If empty (e.g. Codex), use the folder two levels above this SKILL.md
D="${SEO_KINGDOM_HOME:-$HOME/.seo-kingdom}"  # your data
S="$D/sites/<domain>"
```

## Steps

1. **Scaffold.** `python3 $P/scripts/new_site.py --site <domain>`. It never overwrites existing files.

2. **Fill in `site.json`.** Fields: domain, `gsc_property` (`sc-domain:<domain>` or the URL-prefix form), brand names and aliases, competitors, sitemap, `key_urls` (home, pricing, top comparison and use-case pages), the profile URLs, `owned_urls` (see below), and `repo` (local path to the site's source, if the user has one; then the weekly loop can edit the site directly). Turn `agent_install` on only for products a coding agent would install.
   - `owned_urls`: other URLs that are the user's own, so an AI citing them counts as **cited** (the domain and its subdomains already count). Matched as a substring of the cited URL, e.g. `docs.example.dev`, `github.com/example/example-app`, `apps.apple.com/app/example`, `marketplace.visualstudio.com/items?itemName=example.app`. Ask the user for their docs on another domain, app store pages, GitHub repo and marketplace listings. Keep entries specific: a bare `github.com` would count every GitHub citation as theirs.
   - To list the user's GSC properties: `uv run $P/scripts/gsc_pull.py properties`. If auth isn't set up yet, follow `$P/skills/opportunities/references/gsc-setup.md`.

3. **Write the positioning profile (`profile.md`)** with the user:
   - **One sentence:** "<Name> is a <category> that <job> for <who>." No slogans. Push back on phrases like "reimagine", "supercharge" or "all-in-one".
   - **Who it is for, and who it is NOT for.**
   - **Facts:** prices, plan limits and integrations, each with `(as of YYYY-MM)`. Get these from the user or from their live pricing page. Never guess.
   - **Proof points that only they have:** benchmarks, survey data, time saved, each with a date.
   - **Honest tradeoffs:** when each competitor genuinely wins.

4. **Write `questions.md`**.
   - Draft about 30 buyer questions that never use the brand name. Sources, in order:
     a. If GSC data exists, the long questions (8+ words) and comparison searches it has seen. Run `/seo-kingdom:opportunities` first.
     b. The category plus the use cases in `profile.md` ("best X for a 3-person team with no ops hire").
     c. Comparison and alternatives questions about each competitor.
   - Add 4–8 branded prompts (price, X vs Y, alternatives, fit).
   - Give each question a stable ID (`b01`…, `r01`…). Show the list and let the user edit it before saving.

5. **AI access check**. Only run it against a site the user owns or is authorised to test, because it requests pages with AI-crawler user agents (GPTBot, ClaudeBot, PerplexityBot):
   `python3 $P/scripts/ai_access_check.py --site <domain> --expect '<price string>'`.
   Report what it finds about robots.txt blocks, bot walls, pages that are empty until JavaScript runs, missing semantic tags, prices missing from the raw HTML, and missing "updated" dates. For a deeper technical audit, suggest a dedicated technical SEO tool.

6. **Optional llms.txt**. If the user wants one, draft `llms.txt` from `profile.md` and `key_urls`: an H1 with the name, a blockquote with the one sentence, then sections of links with one line each. Tell them the evidence that it helps is thin, but it's cheap. Write it into `repo` if one is set; otherwise print it.

7. Finish with the baseline: suggest running `/seo-kingdom:ai-visibility <domain>` now, so week 1 has numbers to compare against.

## Rules
- `profile.md` is the source of truth. If the user doesn't know a fact, write `[NEEDS FACT]`; never fill one in yourself.
- Don't store API keys or OAuth tokens in the site folder. Credentials live in `~/.config/seo-kingdom/` or in env vars.
