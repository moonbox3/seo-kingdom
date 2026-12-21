---
name: site-setup
description: One-time onboarding of a website into the seo-kingdom loop. Interviews the user to write the site's positioning profile (the one-sentence pitch, who it's for and not for, facts with dates, competitors, honest tradeoffs) and ~30 tracked buyer questions plus branded prompts, connects Search Console, checks that search engines and AI crawlers can reach, read and index the site, and for a new domain runs a launch check (one canonical host, redirects, sitemaps, canonicals, entity markup) with a day-1 checklist. Use when the user says "set up seo-kingdom for <domain>", "set up seo for <domain>", "add a site to seo-kingdom", "onboard <domain>", "launch check", "new domain seo", or when another seo-kingdom skill finds no site folder for the domain.
---

# seo-kingdom:site-setup

Creates `$S/` (by default `~/.seo-kingdom/sites/<domain>/`), which every other seo-kingdom skill reads.

```bash
P="${CLAUDE_PLUGIN_ROOT}"                    # plugin code (scripts, references). If empty (Codex, or any shell outside a plugin session), use the folder two levels above this SKILL.md
D="${SEO_KINGDOM_HOME:-$HOME/.seo-kingdom}"  # your data
S="$D/sites/<domain>"
C="${SEO_KINGDOM_CONFIG:-$HOME/.config/seo-kingdom}"  # credentials (OAuth client + token, .env)
```

You run every command in this skill yourself. Only three things are the user's, because they need the user's own accounts: creating the Google OAuth client (step 3a), signing in to Google (step 3b), and pasting API keys (step 4). For a new domain, the account steps in `references/new-domain.md` part B are theirs too. For each one, tell the user exactly what to do, **stop and wait** for them, then check the result yourself.

## Steps

1. **Prerequisites.** Check `uv --version` and `python3 --version` (3.10+). If either is missing or too old, tell the user what to install (`uv`: https://docs.astral.sh/uv/) and stop. Don't install system tools yourself.

2. **Scaffold.** `python3 $P/scripts/new_site.py --site <domain>`. It never overwrites existing files.

3. **Connect Search Console.** Follow `$P/skills/opportunities/references/gsc-setup.md`. First try `uv run "$P/scripts/gsc_pull.py" properties`: if it lists properties, it's already connected; go to step 4. Otherwise ask whether the user wants API access (recommended) or will use CSV exports (the fallback at the end of that file; then skip to step 4).
   a. **OAuth client (user).** If `$C/gsc-client-secret.json` doesn't exist, give the user part A of gsc-setup.md (the Google Cloud console steps) and wait. When they say it's saved, check it exists and run `chmod 600 "$C/gsc-client-secret.json"` yourself. Never print its contents.
   b. **Sign-in (you run it, user signs in).** Tell the user a browser window is opening for Google sign-in and that you never see their password. Then run `uv run "$P/scripts/gsc_pull.py" auth` in the background or with a timeout of at least 10 minutes: it starts a temporary localhost server and blocks until the user finishes signing in. If no window opens, give them the URL it prints (it must be opened on this machine). In a Codex sandbox, ask for network approval for this command.
   c. **Verify.** Run `uv run "$P/scripts/gsc_pull.py" properties` and use its output for `gsc_property` in step 5. If the domain isn't listed, the account can't see it: ask the user to verify the site in Search Console or sign in with the right account. If the site isn't verified yet and the user controls DNS, recommend a **Domain property** (DNS TXT record; covers every subdomain and http/https) over a URL-prefix one.

4. **API keys (optional; user pastes them).** The `openai-api` / `anthropic-api` visibility engines need `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` (paid APIs). In Claude Code they're optional (the `claude-code` engine needs no key); in Codex at least one is needed for `/seo-kingdom:ai-visibility`. Ask which engines the user wants; if none, skip this step.
   - If `$C/.env` doesn't exist, create it with placeholders only, then lock it down:
     ```bash
     mkdir -p "$C"
     [ -f "$C/.env" ] || printf '%s\n' '# seo-kingdom API keys: delete the leading "# " on a line and paste the key after =.' '# OPENAI_API_KEY=' '# ANTHROPIC_API_KEY=' '# SEO_OPENAI_MODEL=gpt-5' '# SEO_OPENAI_REASONING=medium' '# SEO_ANTHROPIC_MODEL=claude-opus-5-5' '# SEO_ANTHROPIC_EFFORT=medium' > "$C/.env"
     chmod 600 "$C/.env"
     ```
   - Tell the user to open `$C/.env` in their editor, delete the leading `# ` on each line they use, paste the key after `=`, save, and tell you when done. Never ask for a key in chat.
   - Check presence only, without echoing anything from the file:
     `{ [ -n "$OPENAI_API_KEY" ] || grep -Eqs '^(export )?OPENAI_API_KEY=.+' "$C/.env"; } && echo "OPENAI_API_KEY set" || echo "OPENAI_API_KEY missing"` (same for `ANTHROPIC_API_KEY`). Never `cat`, `grep` without `-q`, or otherwise print or read key values.

5. **Fill in `site.json`.** Fields: domain, `canonical_origin` (the one origin the site lives on, e.g. `https://example.com` or `https://www.example.com`), `gsc_property` (`sc-domain:<domain>` or the URL-prefix form), brand names and aliases, `brand_regex` (optional: the name plus common misspellings in lowercase, separated by `|`, e.g. `example|exmaple|example app`, with no `|` at either end; it splits brand from non-brand searches and also works in the Search Console UI), competitors, sitemap (the sitemap index if there is one), `key_urls` (home, pricing, top comparison and use-case pages, and at least one URL of every page template, each exactly as the canonical tag writes it), the profile URLs (GitHub, LinkedIn, X, YouTube and listing sites), `owned_urls` (see below), and `repo` (local path to the site's source, if the user has one; then the weekly loop can edit the site directly). Turn `agent_install` on only for products a coding agent would install. Leave `indexnow_key` empty; `indexnow.py key` fills it.
   - `owned_urls`: other URLs that are the user's own, so an AI citing them counts as **cited** (the domain and its subdomains already count). Matched as a substring of the cited URL, e.g. `docs.example.dev`, `github.com/example/example-app`, `apps.apple.com/app/example`, `marketplace.visualstudio.com/items?itemName=example.app`. Ask the user for their docs on another domain, app store pages, GitHub repo and marketplace listings. Keep entries specific: a bare `github.com` would count every GitHub citation as theirs.
   - For a confirmed iOS app, use the specific HTTPS apps.apple.com listing from the site or supplied links. Set `aso.enabled` to true and `aso.listing_url` to that URL unless the user opts out. If multiple apps are linked, confirm which one to track. Leave other sites disabled. The scorer recognizes the configured app ID across storefronts without an extra `owned_urls` entry. Preserve existing settings on reruns.
   - `gsc_property`: pick it from the `properties` output in step 3c. If Search Console isn't connected, ask the user which property form they use.

6. **Write the positioning profile (`profile.md`)** with the user:
   - **One sentence:** "<Name> is a <category> that <job> for <who>." No slogans. Push back on phrases like "reimagine", "supercharge" or "all-in-one".
   - **Who it is for, and who it is NOT for.**
   - **Facts:** prices, plan limits and integrations, each with `(as of YYYY-MM)`. Get these from the user or from their live pricing page. Never guess.
   - **Proof points that only they have:** benchmarks, survey data, time saved, each with a date.
   - **Honest tradeoffs:** when each competitor genuinely wins.

7. **Write `questions.md`**.
   - Draft about 30 buyer questions that never use the brand name. Sources, in order:
     a. If GSC data exists, the long questions (8+ words) and comparison searches it has seen. Run `/seo-kingdom:opportunities` first.
     b. The category plus the use cases in `profile.md` ("best X for a 3-person team with no ops hire").
     c. Comparison and alternatives questions about each competitor.
   - Add 4–8 branded prompts (price, X vs Y, alternatives, fit).
   - Give each question a stable ID (`b01`…, `r01`…). Show the list and let the user edit it before saving.

8. **Launch and access checks**. Only run them against a site the user owns or is authorised to test; the access check requests pages with AI search-crawler user agents (OAI-SearchBot, Claude-SearchBot, PerplexityBot):
   ```bash
   python3 $P/scripts/launch_check.py --site <domain>
   python3 $P/scripts/ai_access_check.py --site <domain> --expect '<price string>'
   ```
   `launch_check` covers the canonical host and redirect hops, robots.txt's `Sitemap:` line, sitemap structure and `lastmod`, canonical vs sitemap vs internal-link agreement, homepage WebSite/Organization markup and the favicon. `ai_access_check` covers robots.txt rules per crawler, bot walls, noindex in headers or meta tags, canonicals, pages that are empty until JavaScript runs, missing semantic tags, prices missing from the raw HTML, and missing "updated" dates.
   Report **Problems** first. A robots.txt block on a *search* crawler (Googlebot, Bingbot, OAI-SearchBot, Claude-SearchBot, PerplexityBot) is serious: that engine won't index the pages. Blocks on *user-triggered fetchers* (ChatGPT-User, Claude-User, Perplexity-User) and *training* crawlers (GPTBot, ClaudeBot, Google-Extended, Applebot-Extended, CCBot) are the owner's choice and don't remove pages from search results, so mention them as notes, saying what each one does. For a deeper technical audit, suggest a dedicated technical SEO tool.

   **New or relaunched domain** (or little Search Console data): also walk the user through `$P/skills/site-setup/references/new-domain.md` part B (Search Console, Bing import, Cloudflare, live URL test, indexing requests, IndexNow, analytics, profiles), and use part C, the order to build pages in, for the first weeks of `/seo-kingdom:weekly`.

9. **Optional llms.txt**. If the user wants one, draft `llms.txt` from `profile.md` and `key_urls`: an H1 with the name, a blockquote with the one sentence, then sections of links with one line each. Tell them the evidence that it helps is thin, but it's cheap. Write it into `repo` if one is set; otherwise print it.

10. Finish with the baseline: suggest running `/seo-kingdom:ai-visibility <domain>` now, so week 1 has numbers to compare against.

## Rules
- `profile.md` is the source of truth. If the user doesn't know a fact, write `[NEEDS FACT]`; never fill one in yourself.
- Don't store API keys or OAuth tokens in the site folder. Credentials live in `~/.config/seo-kingdom/` or in env vars.
- Never ask for, read, print or write a password or API key value. The user signs in to Google and pastes keys themselves; you only check that files exist and keys are present.
