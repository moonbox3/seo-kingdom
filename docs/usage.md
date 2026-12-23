# Using seo-kingdom

This page explains what each skill does, step by step, before you run it: what it needs, what it asks you, what it writes, and what it sends outside your machine. For install and the short quickstart, see the [README](../README.md).

Skills are invoked in Claude Code as `/seo-kingdom:<name> <domain>`. In Codex, ask for the skill in plain language or pick it from the skill list; the steps are the same, except that Codex has no `claude-code` visibility engine (it uses only the API engines) and where a step says "Claude", read "the agent". In the paths below, `$S` is your site folder, `~/.seo-kingdom/sites/<domain>/` (set `SEO_KINGDOM_HOME` to move the `~/.seo-kingdom` part). Credentials live separately in `~/.config/seo-kingdom/`.

## How the pieces fit

```
site-setup (once)
    |
    v
ai-visibility (baseline)
    |
    v
weekly  <-- every week
  |-- aso             (optional iOS audit and store performance report)
  |-- opportunities   (refresh Search Console data and work queues)
  |-- ai-visibility   (refresh AI answers and citations)
  |-- measure last week's change, pick ONE page, draft, wait for approval, apply, log
    |
    v
offsite (every 2-4 weeks): drafts outreach for the pages AIs cite

agent-install-test: standalone, for products a coding agent installs; run after doc changes
```

You can also run `opportunities` and `ai-visibility` on their own at any time.

### Files in your site folder

| file | what it is for |
|---|---|
| `site.json` | Settings: domain, Search Console property, brand names, competitors, sitemap, key URLs, profile URLs (G2, GitHub, ...), `repo` (path to your site's source, optional), `owned_urls`, `agent_install`, optional `aso` |
| `profile.md` | The facts: your one-sentence positioning, who it's for and not for, prices and limits with as-of dates, proof points, honest tradeoffs. Every draft and every AI answer is checked against it |
| `questions.md` | The tracked questions (buyer questions and branded prompts) that `ai-visibility` asks every run |
| `changelog.md` | One entry per weekly change, newest first, with baseline numbers so the next run can measure the result |
| `citations.csv` | Every URL the AI engines cited, by date, engine and question. Feeds `weekly` and `offsite` |
| `data/gsc/<date>/` | Search Console exports (from the API or the UI CSV export) |
| `data/bing/` | Created empty. `weekly` will look here for a Bing AI Performance export if you put one there |
| `runs/<date>/` | Per-day outputs: `opportunities.md/.json`, `ai-access.md/.json`, `visibility/…`, `offsite-queue.md` |

## The tracked questions, explained

`questions.md` is the core of the AI-visibility measurement. It holds two kinds of questions, each with a stable ID:

```
## Buyer questions
- [b01] best CRM for a 3-person team with no ops hire
...
## Branded prompts
- [r01] What does <brand> cost?
```

**Buyer questions** (`b01`, `b02`, ...) are questions a buyer asks before choosing a tool. They **never contain your brand name**. They measure whether an AI, asked a neutral question, brings you up on its own.

**Branded prompts** (`r01`, `r02`, ...) name you directly: price, "you vs a competitor", alternatives to you, whether you fit a small team. They don't measure discovery. They check whether what the AI *says* about you is correct, compared with `profile.md`.

### How site-setup writes them

In step 4 of `site-setup`, Claude drafts about 30 buyer questions from these sources, in this order:

1. If Search Console data exists: the long questions (8+ words) and comparison searches your site has already been shown for. The skill runs `/seo-kingdom:opportunities` first to get them (tables 2 and 3).
2. Your category plus the use cases in `profile.md`, phrased as a specific situation ("best X for a 3-person team with no ops hire").
3. Comparison and alternatives questions about each competitor in `site.json`.

It then adds 4–8 branded prompts. The template starts you with four: price, you vs a competitor, alternatives, and fit for a small team. Claude shows you the whole list and you edit it before it's saved.

### Why about 30

The skill and template say "about 30" and don't give a reason. What the repo does make clear is the trade-off: the list has to cover your category, your use cases and each competitor, and every question is asked once per sample per engine on every run (2 samples by default, for `claude-code` too), so each extra question adds cost (see [Costs and time](#costs-and-time)).

### How ai-visibility uses them

1. Each engine asks every question **exactly as written**. Nothing is added: no brand, no `profile.md`, no hints. The API engines see only the question text; the Claude Code subagents get only the questions and a neutral instruction.
2. Each answer is scored into one of four levels, best to worst:
   - **recommended**: the answer steers the reader toward you for their situation. It tells them to pick or try you, puts you first in a ranked list with a reason, or endorses you as one of 2–3 options. Being named, mid-list, or under "other options" does not count.
   - **cited**: the answer links to one of your URLs (your domain, its subdomains, or anything in `owned_urls`).
   - **named**: the answer mentions one of your `brand_names`.
   - **missing**: none of the above, or the engine returned an error.
3. **What's automatic and what's judged.** `score_visibility.py` sets *named* and *cited* automatically: named by matching `brand_names` in the answer text, cited by matching the citation URLs. *Recommended* is a judgment. The script lists every answer that names or cites you and hasn't been judged yet; Claude reads each one, following `references/judging.md`, and writes `judgments.csv` (`id,recommended,fact_errors`). The script is then re-run to apply the judgments.
4. **Wrong-fact flagging.** For branded prompts, and for buyer answers that describe your product, Claude compares prices, plan limits, features and integrations with `profile.md` and writes any mismatch into `fact_errors`: the claim, the correct value, and the cited URL it probably came from. These appear under "Wrong facts flagged" in the summary.
5. **Visibility rate.** Per engine, over buyer questions only: the share of questions whose best status (across samples) is anything but missing. Branded prompts are scored but not counted in the rate. Because the best sample counts, more samples can only raise a rate, so every engine runs 2 samples by default and the summary shows each engine's sample count next to its rate; if they differ (e.g. after a quick `--samples 1` run), it warns that the rates aren't directly comparable.
6. **Diff vs last run.** The summary compares each question's best status per engine with the most recent earlier run that has a `scored.csv`, marks it ↑ or ↓, and lists the changes. This only works because IDs are stable.

### How the results feed the other skills

- Every cited URL is written to `citations.csv` (date, engine, question ID, kind, URL, domain, whether it's yours, title).
- **weekly** uses the summary's wrong facts (priority 1 for picking a page), uses `citations.csv` to spot when an AI cites the wrong page of yours (priority 2), treats missing buyer questions as the work queue, and records the question IDs to watch in each changelog entry.
- **offsite** takes the last 4 weeks of third-party URLs from `citations.csv`, ranks them by how many buyer questions cite them, and weights questions where you're missing more heavily. Those pages become its outreach targets. It also searches Reddit for the 5 most-missed buyer questions.

### When and how to revise them

Edit `questions.md` directly whenever your market, use cases or competitors change. The rule from the template: **IDs must stay stable.** If you reword a question, give it a new ID and delete the old line; otherwise week-over-week diffs compare two different questions. Duplicate IDs make the scripts stop with an error.

## site-setup

### When to run
Once per site, before anything else. Ask your agent "set up seo-kingdom for <domain>". Other skills point you here when they find no site folder.

### What you need first
- The domain, and ideally that it's a verified property in Search Console.
- `uv` and Python 3.10+. Claude checks them and tells you if something is missing; it doesn't install them.
- Optional: Search Console API access. Claude runs the commands; you create the Google OAuth client and sign in to Google (see [GSC setup](../skills/opportunities/references/gsc-setup.md)). Without it, Search Console CSV exports work instead.
- Optional: API keys for the `openai-api` / `anthropic-api` engines, which you paste into `~/.config/seo-kingdom/.env` yourself.
- Time for an interview. You'll be asked for your positioning, audience, competitors, and dated facts such as prices.

### What happens, step by step
1. **Check prerequisites** (Claude). `uv --version` and `python3 --version`. If either is missing or too old, Claude tells you what to install and stops.
2. **Scaffold** (script). `new_site.py` creates `$S/` with `data/gsc`, `data/bing`, `runs`, and copies `site.json`, `profile.md`, `questions.md`, `changelog.md` from the templates, plus an empty `citations.csv`. It never overwrites existing files.
3. **Connect Search Console** (Claude runs it; two steps are yours). If `gsc_pull.py properties` already works, this is skipped. Otherwise you choose API access or the CSV fallback. For the API:
   - **You** create a Google Cloud project and an OAuth client of type Desktop app, following the console steps Claude gives you, and save the JSON as `~/.config/seo-kingdom/gsc-client-secret.json`. Claude waits, checks the file exists, and runs `chmod 600` on it.
   - Claude runs `gsc_pull.py auth`, which opens Google sign-in in your browser and waits on a temporary localhost port until **you** finish signing in. Claude never sees your password. The token is saved to `~/.config/seo-kingdom/gsc-token.json`.
   - Claude runs `gsc_pull.py properties` to confirm it worked and to pick the property for `site.json`.
4. **API keys** (optional; you paste them). If you want the API visibility engines, Claude creates `~/.config/seo-kingdom/.env` with commented placeholder lines (if it doesn't exist) and sets it to `chmod 600`. You paste your keys into it in your editor. Claude then checks only whether each key is present; it never asks for a key in chat, prints one, or reads the values.
5. **Fill in `site.json`** (Claude, with you). Domain, Search Console property, brand names and aliases, competitors, sitemap, key URLs (home, pricing, top comparison and use-case pages), profile URLs, `owned_urls`, and `repo` if you want `weekly` to edit your site's source directly. `owned_urls` lists your other properties so an AI citing them counts as **cited**: docs on another domain, app store pages, your GitHub repo, marketplace listings (e.g. `github.com/example/example-app`, `apps.apple.com/app/example`). Claude asks you for them; each entry is matched as part of the cited URL, so keep them specific (a bare `github.com` would count every GitHub citation as yours). `agent_install` is turned on only for products a coding agent would install. The Search Console property comes from the `properties` output in step 3.
6. **Write `profile.md`** (interview; waits for you). Claude works out with you:
   - one sentence: "<Name> is a <category> that <job> for <who>." It pushes back on slogans like "reimagine" or "all-in-one".
   - who it is for, and who it is not for
   - facts: prices, plan limits, integrations, each with `(as of YYYY-MM)`, from you or your live pricing page
   - proof points only you have (benchmarks, survey data, time saved), each dated
   - honest tradeoffs: when each competitor genuinely wins
   Anything you don't know is written as `[NEEDS FACT]`. Claude never fills facts in itself.
7. **Write `questions.md`** (Claude drafts; waits for you to edit). See [the tracked questions](#the-tracked-questions-explained). If GSC data is available, this step runs `/seo-kingdom:opportunities` first.
8. **Launch and access checks** (scripts). Only against a site you own or are authorised to test. `launch_check.py` checks that every http/www variant reaches one canonical origin in one redirect, that robots.txt lists the sitemap, the sitemap's structure and `lastmod` dates, that each key URL's canonical, sitemap entry and internal links are the same string, the homepage's WebSite and Organization markup, and the favicon. `ai_access_check.py --expect '<price string>'` checks robots.txt rules per crawler (search crawlers, user-triggered fetchers and training crawlers; only blocking a search crawler counts as a problem), bot walls, noindex in headers or meta tags, canonicals, pages that are empty until JavaScript runs, missing semantic tags, the expected price missing from raw HTML, and missing "updated" dates. Claude reports the problems and may suggest a dedicated technical SEO tool for a deeper audit. For a new or relaunched domain, Claude also walks you through the day-1 checklist in `skills/site-setup/references/new-domain.md`: a Domain property in Search Console, importing into Bing Webmaster Tools, Cloudflare's AI crawler setting, the live URL test, requesting indexing, IndexNow and analytics.
9. **Optional `llms.txt`** (Claude; only if you want one). Drafted from `profile.md` and `key_urls`. The skill tells you the evidence it helps is thin. Written into `repo` if set, otherwise printed.
10. **Suggests a baseline**: run `/seo-kingdom:ai-visibility <domain>` now.

### What it writes
- `$S/site.json`, `$S/profile.md`, `$S/questions.md`, `$S/changelog.md`, `$S/citations.csv`, `$S/data/gsc/`, `$S/data/bing/`, `$S/runs/`
- `$S/runs/<date>/ai-access.md` and `ai-access.json`, `launch-check.md` and `launch-check.json`
- `llms.txt` in your `repo`, only if you asked for it
- outside the site folder, in `~/.config/seo-kingdom/`: `gsc-token.json` (written by `auth`) and a placeholder `.env` (only if you wanted API keys and it didn't exist)
- if step 7 ran opportunities: `$S/data/gsc/<date>/*.csv` and `$S/runs/<date>/opportunities.md/.json`

### What it sends outside your machine
- Search Console API calls (read-only scope), if connected, including the Google sign-in and token exchange during `auth`.
- `ai_access_check.py` fetches `robots.txt`, `llms.txt` and each key URL from your site: once with a normal browser user agent and once each as OAI-SearchBot, Claude-SearchBot and PerplexityBot. A UA spoof only approximates what the real crawlers see, so a 403 is a strong signal and a 200 a weak one.
- `launch_check.py` fetches your site's root on http/https and www/apex one redirect at a time, the key URLs and their trailing-slash variants, robots.txt, the sitemaps and the favicon, all with a normal browser user agent.
- Claude may fetch your live pricing page to confirm facts.

### What it never does
- Never invents facts for `profile.md`.
- Never stores API keys or OAuth tokens in the site folder.
- Never asks for, reads, or prints your Google password or API key values.
- Never overwrites existing site files during scaffolding.

## opportunities

### When to run
Weekly (`weekly` calls its first two steps), or on its own when you want to see your Search Console work queues.

### What you need first
- The site folder.
- Search Console data: either API access (set up once during site-setup) or UI CSV exports placed in `$S/data/gsc/<YYYY-MM-DD>/`.

### What happens, step by step
1. **Get fresh data** (script). If the newest folder in `data/gsc/` is more than 6 days old, `gsc_pull.py pull` downloads 16 months of queries, pages, and query+page pairs, plus the last 28 days and the 28 days before that per page and per query, the site totals for both windows, and (where the API offers it) Google's generative-AI clicks and impressions (AI Overviews and AI Mode, one combined number). If it isn't authorised, Claude follows the setup guide: you create the OAuth client if needed, Claude runs `auth`, and **you** sign in to Google in the browser window it opens. Without the API, Claude asks you for the CSV exports: `Queries.csv` and `Pages.csv` for the last 16 months, the last 28 days' `Pages.csv` and `Queries.csv` saved as `pages_recent.csv` and `queries_recent.csv`, and the 28 days before that saved as `pages_prior.csv` and `queries_prior.csv` (the same file names the API pull writes).
2. **Analyse** (script). `opportunities.py --sitemap` starts with a trend section (0): brand vs non-brand impressions and clicks for the last 28 days vs the 28 before (brand = `brand_regex` in site.json, or `brand_names`), how many queries moved from positions 11–30 into the top 10, and generative-AI numbers if pulled. It warns when Search Console reports one page under several URLs. Then 10 tables:
   1. CTR gaps: many impressions, CTR well below normal for the position
   2. questions (starting with who/what/why/how/…, or 8+ words)
   3. comparison and buying-intent queries, flagged when at positions 4–20
   4. striking-distance pages (average position 4–20) with their top queries
   5. decaying pages (last 28 days vs prior 28 days)
   6. cannibalisation: one query split across several pages
   7. prune or merge candidates (under 20 impressions, plus sitemap URLs with none)
   8. internal link suggestions toward pages at positions 4–15
   9. page 2–3 queries: non-brand, average position 11–30 in the last 28 days
   10. per child sitemap, the share of listed URLs that got impressions
   Brand queries are left out of the gap tables.
3. **Interpret** (Claude's judgment). For the top 3–5 rows of tables 1–4, Claude fetches the ranking page and checks whether it actually answers the query. It groups queries with the same intent into one opportunity, presents tables 6–7 as merge or delete proposals with a 301 target, and reads each source page in table 8, dropping links whose anchor wouldn't read naturally.
4. **Report**. A short ranked list (page, evidence, proposed change, expected effect) with **one** recommendation for this week.

The skill also gives you the regexes (brand, questions, long questions, buying intent) to paste into the Search Console UI query filter if you want to look yourself.

### What it writes
- `$S/data/gsc/<date>/queries.csv`, `pages.csv`, `query_page.csv`, `pages_recent.csv`, `pages_prior.csv`, `queries_recent.csv`, `queries_prior.csv`, `query_page_recent.csv`, `totals.csv`, `ai_pages_recent.csv` (if available), `RANGE.txt` (API pull; under the CSV fallback you place `Queries.csv`, `Pages.csv` and the four 28-day files there yourself)
- `$S/runs/<date>/opportunities.md` and `opportunities.json`

### What it sends outside your machine
- Search Console API requests (read-only scope).
- With `--sitemap`: fetches your sitemap (user agent `seo-kingdom`).
- Claude fetches the top-ranking pages and link source pages it checks.

### What it never does
- Never edits the site. It is read-only.
- Never deletes anything; prune and merge rows are proposals.
- Doesn't state an exact number of lost clicks. The CTR curve is a rough baseline, so gaps are described as "well below normal".

## ai-visibility

### When to run
Once right after `site-setup` for a baseline, then weekly (`weekly` calls it). Also any time you want to check AI answers.

### What you need first
- `$S/questions.md` and `$S/site.json`.
- For the API engines: `OPENAI_API_KEY` and/or `ANTHROPIC_API_KEY`, in your environment or in `~/.config/seo-kingdom/.env`. An environment variable wins over the file. Neither is needed for the `claude-code` engine.

### The engines

| engine | how it asks | needs | runs |
|---|---|---|---|
| `openai-api` | OpenAI Responses API with the web search tool (`openai_visibility.py`). Model `$SEO_OPENAI_MODEL` or `gpt-5`; reasoning effort `$SEO_OPENAI_REASONING` or `--reasoning` (unset: the model's default) | `OPENAI_API_KEY` | every run, if the key is set |
| `anthropic-api` | Claude Messages API with the web search tool (`anthropic_visibility.py`). Model `$SEO_ANTHROPIC_MODEL` or `claude-opus-5-5`; effort `$SEO_ANTHROPIC_EFFORT` or `--effort` (default `medium`) | `ANTHROPIC_API_KEY` | every run, if the key is set |
| `claude-code` | fresh Claude Code subagents with web search, about 6 questions each, told nothing about the brand; 2 samples (a new subagent per batch and sample) | Claude Code (no key) | every run, Claude Code only |
| `browser-<product>` | a browser on chatgpt.com, gemini.google.com, perplexity.ai, google.com (AI Overview / AI Mode), claude.ai, copilot.microsoft.com | the built-in browser or Claude in Chrome | optional, off by default, only when you ask |

Every result file is labelled with its engine, and **engines are never combined into one score**. Each has its own row in the summary.

**Why both `anthropic-api` and `claude-code`?** They measure different things: one is the Claude API with its web search tool, the other is Claude Code subagents. So they are separate engines and one doesn't replace the other. Inside Codex, only the two API engines are used, because Codex sees the conversation context and can't act as a clean engine.

The browser sweep is the closest to what a buyer actually sees, but it is slow (the skill suggests monthly, or on the highest-stakes questions) and automated use of these products may conflict with their terms of service. It runs only if you ask for it and confirm you accept that.

### What happens, step by step
1. **Check which keys are set** (Claude). Presence only; Claude never prints a key, reads the `.env` file aloud, or asks you to paste a key into chat. If neither key is set, `claude-code` still runs in Claude Code; in Codex you're asked to add a key yourself.
2. **OpenAI** (script). `openai_visibility.py --samples 2` (`--samples 1` for a quick check). If you know the current ChatGPT default model, Claude uses that.
3. **Claude API** (script). `anthropic_visibility.py --samples 2`. `--max-searches N` caps web searches per question. A refusal or failed search is recorded on that question's row; the run continues.
4. **Claude Code** (subagents plus script). Every question is asked twice (sample 1 and 2), like the API engines' `--samples 2`. For each sample Claude starts a new subagent per batch, in parallel, with only a neutral prompt and the batch, and saves each reply verbatim to `visibility/claude-code-raw/`. `collect_agent_answers.py --sample <n>` then turns the replies into `claude-code.jsonl` records with the same fields as the API engines (Claude never writes that file by hand). A malformed or incomplete batch is retried once with a new subagent; questions still missing are recorded as errors with `--fill-missing`. Claude doesn't answer the questions itself, because it knows the brand.
5. **Browser sweep** (optional; waits for your explicit request and confirmation). New or temporary chat, logged out where possible, question typed exactly, answer and source links read from the page. A sign-in page means you sign in yourself. A CAPTCHA ends that product's sweep, recorded as `error: "captcha"`. Cookie banners: "reject non-essential".
6. **First score** (script). `score_visibility.py` sets named and cited, and lists answers waiting for a judgment.
7. **Judge** (Claude's judgment). Claude writes `judgments.csv` (recommended yes/no, wrong facts) and re-runs the scorer.
8. **Report** (Claude, from `summary.md`): visibility rate and sample count per engine (flagging different sample counts) and what changed; the missing questions (the work queue); third-party pages cited when you're missing (for `offsite`); any wrong facts with the source URL, traced back to whether the error is on your site or a third-party page. The skill says to tell you that these results are a trend signal: API and agent answers differ from what consumers see on claude.ai or chatgpt.com.

### What it writes
In `$S/runs/<date>/visibility/`:
- `openai-api.jsonl`, `anthropic-api.jsonl`, `claude-code.jsonl`, `browser-<product>.jsonl` (one record per question × sample: answer, citations, sources consulted, model, errors)
- `claude-code-raw/`: the subagents' raw replies that `claude-code.jsonl` is built from
- `judgments.csv`
- `scored.csv` (one row per answer: status, named, cited, competitors mentioned, which was mentioned first, fact errors)
- `summary.md`: per-engine counts, sample count and visibility rate (with a warning when engines ran different sample counts), per-question grid with ↑/↓, changes since last run, share of voice (how many buyer answers mention you and each competitor), top third-party domains cited, domains cited on questions where you're missing, wrong facts, answers still waiting for judgment, errors

Also `$S/citations.csv`: rows for that date are replaced, older dates kept.

### What it sends outside your machine
- `openai-api`: each question, as written, to `api.openai.com` (paid).
- `anthropic-api`: each question, as written, to the Anthropic API (paid, including per web search).
- `claude-code`: the questions go to Claude through your Claude Code session; the subagents run web searches.
- Browser sweep: the questions are typed into the consumer products listed above.
- Nothing else from your site folder is sent: not `profile.md`, not your brand, not your competitors.

### What it never does
- Never changes the question text or adds hints.
- Never combines engines into one score.
- Never runs the browser sweep unless you ask and accept the caveats; never types passwords or solves CAPTCHAs.
- Never prints, writes or asks for your API keys.
- Never counts a list position alone as "recommended".

## weekly

### When to run
Once a week. This is the main loop. If you don't name a site, it lists your sites and asks which one.

### What you need first
- A set-up site folder with a filled `profile.md` and `questions.md`.
- Search Console data access (API or CSV), and for the visibility step, the keys you want (or just Claude Code).
- Optional: `repo` in `site.json` if you want the edit made in your site's source.

### What happens, step by step
1. **Load context** (Claude). Reads `site.json`, `profile.md`, and the top changelog entry.
2. **Refresh data** (calls other skills; skips any that ran in the last 6 days). `opportunities` steps 1–2, then `ai-visibility` with the API engines whose keys are set plus `claude-code`. If a visibility run from the last 6 days exists, the newest one is reused instead of running again; every later step reads that run's `runs/<date>/visibility/summary.md` (today's only if it ran today).
3. **Measure last week's change** (Claude). For the latest changelog entry with an empty **Result**, compares its baseline with the current numbers: the page's row in `pages_recent.csv` (last 28 days) for Search Console, and the listed question IDs in the visibility summary chosen in step 2. Under the CSV fallback, `pages_recent.csv` is your "Last 28 days" Pages export; if it's missing, Claude asks you for it rather than comparing against the 16-month `Pages.csv`. If it shipped fewer than 14 days ago, it writes "too early" plus whatever moved, since changes take about 2–4 weeks to show in Search Console.
4. **Pick ONE page** (Claude's judgment; waits for you). Candidates are ranked by this priority, first strong match wins:
   1. an AI states a wrong fact about you (fix your own page; if the claim comes from a third-party page, also queue it for `offsite`)
   2. an AI cites the wrong page of yours (`citations.csv`, or a Bing AI Performance export in `data/bing/`); fix or redirect attention to the better page, no new page
   3. a comparison or buying-intent query at position 4–20 (opportunities table 3)
   4. a long question with high impressions and few clicks that the ranking page doesn't answer (tables 1–2)
   5. a striking-distance page whose title or H1 doesn't match its queries (table 4)
   6. a decaying page with stale prices, screenshots or dates (table 5)
   7. a narrow use-case page that doesn't exist yet, when several missing buyer questions share one situation. The only case where a new page is allowed.
   You see the top 3 with evidence and expected gain, and a recommendation. You choose.
5. **Audit the chosen page** (script plus Claude). `ai_access_check.py` on that URL with a key fact as `--expect`, then Claude reads the title, H1, H2s, first 100 words, dates and internal links.
6. **Draft the change** (Claude, following `references/page-patterns.md`). A diff-style proposal: title and H1 rewritten from the page's own top queries; an H2 with the buyer's exact question answered in the first two sentences with one concrete fact; for a comparison page, an honest ~100-word tradeoff that says when the competitor wins; a visible "Updated <Month YYYY>" line with prices and screenshots flagged for you; 3–5 internal links from table 8, each checked against the source page; `llms.txt` or a markdown version only as optional. Facts come only from `profile.md` or you; anything else is `[NEEDS FACT]`.
7. **Approval gate** (waits for you). Nothing is applied until you approve. Your edits to the proposal count as part of the approval.
8. **Apply**. With `repo` set: edits the files on a new branch `seo/<date>-<slug>`. Without: copy-paste blocks (title, meta description, H1, new sections, link insertions).
9. **After it ships** (you). Reminds you, with exact URLs, to request indexing in Search Console URL Inspection (no API exists for this) and to submit to Bing via IndexNow or Bing Webmaster Tools.
10. **Log it** (Claude). New entry at the top of `changelog.md`: page, why it was picked, the change, baseline numbers, question IDs to watch, shipped and indexing status.
11. **Close**. A 5-line summary: last week's result, this week's change, what to watch, and whether `offsite` has new high-value targets. If you haven't scheduled the loop, it suggests doing so; you decide.

### What it writes
- Everything `opportunities` and `ai-visibility` write for that date
- `$S/runs/<date>/ai-access.md/.json` for the audited page
- `$S/changelog.md` (new entry, plus last week's Result)
- With `repo`: file edits on branch `seo/<date>-<slug>` in your repo

### What it sends outside your machine
Everything `opportunities` and `ai-visibility` send, plus the AI access check on the chosen page and Claude's fetches of the pages it reads.

### What it never does
- Never applies a change without your approval.
- Never commits or pushes unless you ask.
- Never changes more than one page a week (extra work becomes an internal-link pass, not more pages).
- Never invents statistics, customer quotes or prices.
- Never deletes or redirects a page without your explicit approval of each URL.
- Can't request indexing for you.

## offsite

### When to run
Every 2–4 weeks, after `ai-visibility` has built up some `citations.csv` history.

### What you need first
`$S/citations.csv` (from `ai-visibility`), `$S/profile.md`, `$S/site.json` (for `profile_urls`), and the latest `visibility/summary.md`.

### What happens, step by step
1. **Cited third-party pages** (Claude). Takes the last 4 weeks of non-own URLs from `citations.csv` and ranks them by how many buyer questions cite them, weighting questions where you're missing more. For the top ~10, fetches the page and notes whether you're mentioned, which competitors are, the page type, and when it was last updated. For each listicle or review that leaves you out, finds the author and a contact route **only as stated on that page or the author's own site**, and drafts a short email: your one sentence from `profile.md`, one dated proof point, why a reader of their article is missing your tool, and an offer of a screenshot or trial.
2. **Reddit** (Claude). Web searches `site:reddit.com <problem phrase>` for the 5 most-missed buyer questions, preferring threads that rank on Google or appear in `citations.csv`. For each worthwhile thread: URL, age, and a draft reply that's useful without a link and discloses your affiliation. Links are left out unless the subreddit allows them.
3. **Profile consistency** (Claude). Fetches each `profile_urls` page and your GitHub README, and compares the description with your one sentence. Outputs a table: profile, current description, matches?, suggested replacement.
4. **YouTube** (Claude). If comparison queries or questions are missing, suggests 1–2 real comparison videos: title phrased as the buyer's question, a shot list of a genuine side-by-side task, and a description that opens with your one sentence.
5. **Queue** (Claude). One markdown checklist grouped by type, highest impact first, each item with target URL, why it matters, and the draft text.

### What it writes
`$S/runs/<date>/offsite-queue.md`

### What it sends outside your machine
Web fetches of the cited pages and your profile pages, and web searches for Reddit threads.

### What it never does
- Never sends email, posts, comments, submits forms, or creates accounts. You send everything yourself.
- Never collects contact details beyond what the page itself publishes.
- Never uses proof points that aren't in `profile.md`.

## aso

Ask for "audit the iOS App Store listing for example.com". For an existing site, add this top-level member to `site.json` with the real listing URL.

```json
"aso": {"enabled": true, "listing_url": "https://apps.apple.com/us/app/example/id123456789"}
```

Setup enables this for a confirmed iOS listing. Missing or disabled settings skip the workflow. The configured app ID also identifies owned AI citations across storefronts. Each site tracks one app.

The [ASO skill](../skills/aso/SKILL.md) can start with the public listing. Supply App Store Connect exports and keyword tracker observations for weekly comparisons. The agent normalizes them into `data/aso/<numeric-id>/snapshots.json` using the skill's example. There is no automatic Apple sign-in or live rank feed. Run `python3 scripts/aso.py --site example.com` from the plugin root to regenerate `runs/<today>/aso.md`. The skill adds a separate `aso-review.md` with localized drafts and one experiment. Confirmed releases and follow-ups go into `data/aso/<numeric-id>/changes.md`. Nothing is submitted to Apple.

**Apple Ads (optional).** Ask to "plan an Apple Ads test for example.com". The [checklist](../skills/aso/references/apple-ads.md) covers setup, a hard spending cap and the weekly review. The plan and log live in `data/aso/<numeric-id>/ads.md`, and you save each week's keyword report in `data/aso/<numeric-id>/ads/<date>/`. The agent proposes one ad change a week and never signs in to Apple Ads, launches a campaign or raises spending. You make every change yourself.

## agent-install-test

### When to run
For products a coding agent installs (SDKs, CLIs, APIs, libraries), after you change your docs. Independent of the weekly loop.

### What you need first
- In `site.json`: `agent_install.enabled: true`, a `docs_url`, and a `task` (default: "Install the product and run its hello-world example").
- A sandbox or throwaway environment (container, VM, disposable machine). The test installs third-party packages and runs their code. Claude tells you this before starting.

### What happens, step by step
1. **Clean run** (subagent). Claude makes an empty temp folder in the scratchpad (never inside your repos) and starts a fresh subagent with only the task, the docs URL, and instructions: use only the public docs and package registries, don't use credentials found on the machine, stop and report at any sign-in or API-key step, and keep a numbered log of every command, page read, and doc problem. It ends with SUCCESS or BLOCKED. In Codex, the same prompt runs through `codex exec`.
2. **Triage** (Claude). Turns the log into a fix table: doc page, what it says, what actually happens, fix. Focus: wrong package or import names, outdated snippets, missing prerequisites, unclear auth steps, broken links.
3. **Propose fixes** (waits for you). If your docs are in `repo`, Claude drafts the edits on a branch after you approve. Otherwise it outputs replacement text.
4. **Re-test**. After the fixes ship, step 1 runs again with a new subagent. Before and after go into `changelog.md` under an `agent-install` entry.

### What it writes
- A temp folder in the scratchpad, deleted afterwards
- Doc edits on a branch in `repo` (after approval)
- An `agent-install` entry in `$S/changelog.md`

### What it sends outside your machine
The subagent reads your public docs and installs packages from public registries.

### What it never does
- Never gives the subagent real credentials; auth steps are recorded, not completed.
- Never runs inside your repos.
- Never edits your docs without your approval.

## Costs and time

- **openai-api and anthropic-api are paid APIs.** Calls per run = questions × samples. With about 34 questions (30 buyer + 4 branded) at the default `--samples 2`, that's about 68 calls per engine per run. Use `--samples 1` or `--only b01,b02` for a cheaper check, and `--dry-run` to print the call count without calling.
- **Anthropic web search is billed per search**, on top of tokens. `--max-searches N` caps searches per question.
- **claude-code** needs no API key; it uses your Claude Code session (about one subagent per 6 questions per sample, so about 12 subagents for 34 questions).
- **Browser sweep** is slow. The skill suggests running it monthly or on the highest-stakes questions.
- **site-setup** includes an interview for the profile and a review of the question list, so plan time for that.
- **Search Console changes take time.** `weekly` expects about 2–4 weeks before a change shows, and writes "too early" under 14 days.

## Troubleshooting

- **"no site folder at …"**: run `/seo-kingdom:site-setup <domain>` first. Check `SEO_KINGDOM_HOME` if you moved your data.
- **"OPENAI_API_KEY is not set" / "ANTHROPIC_API_KEY is not set"**: that engine is skipped. Paste the key into `~/.config/seo-kingdom/.env` yourself (your agent can create the file with placeholders and `chmod 600` it) or export it. In Claude Code, `claude-code` still runs without either key.
- **anthropic-api "authentication failed (401)" or "permission denied (403)"**: the script stops calling after the first one and records the error on every row. Check the key. A 404 usually means the model name in `SEO_ANTHROPIC_MODEL` or `--model` is wrong.
- **Engine errors show as "missing"**: an answer with an error is scored missing and listed under Errors in `summary.md`. Check that section before reading a drop as real.
- **"not authorised - run: uv run gsc_pull.py auth"**: ask your agent to connect Search Console. It runs `auth`, which opens Google sign-in in your browser; you sign in.
- **"the Search Console token … expired or was revoked"** (often after a week): if your OAuth consent screen is in "Testing", Google expires the refresh token after 7 days. Ask your agent to re-run `uv run "$P/scripts/gsc_pull.py" auth` (it ignores the stale token and opens Google sign-in for you), and publish the app (it can stay unverified for personal use) to stop the 7-day expiry.
- **No API access to Search Console**: export Performance → Search results → Export → CSV into `$S/data/gsc/<YYYY-MM-DD>/`: `Queries.csv` and `Pages.csv` for the last 16 months, the last 28 days' `Pages.csv` saved as `pages_recent.csv` (`weekly` measures last week's change from it), and the 28 days before that saved as `pages_prior.csv`. See the fallback in the [GSC setup](../skills/opportunities/references/gsc-setup.md). Without a query-by-page file you lose the per-page query breakdown and the internal-link suggestions.
- **"Engines ran different sample counts"** in `summary.md`: one engine ran fewer samples (e.g. `--samples 1`, or a `claude-code` sample left out), so its rate tends to be lower. Re-run it with 2 samples before comparing rates.
- **"no GSC data"** from opportunities: neither a pull nor CSV exports exist yet; see the two items above.
- **"duplicate question ids"**: two lines in `questions.md` share an ID. Give one a new ID.
- **"no questions found"**: questions must be lines like `- [b01] question` under `## Buyer questions` or `## Branded prompts`.
- **Answers waiting for a judgment** in `summary.md`: step 7 of `ai-visibility` wasn't finished. Add rows to `judgments.csv` and re-run `score_visibility.py`.
- **Browser sweep hits a sign-in page or CAPTCHA**: sign in yourself; a CAPTCHA ends that product's sweep and is recorded as an error.
