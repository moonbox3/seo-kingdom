# seo-kingdom

A plugin for **Claude Code** and **Codex** that runs a weekly SEO and AI-visibility loop across one or more sites. It mines Google Search Console for work, checks whether AI assistants name, cite or recommend you, picks one page to improve each week, and keeps a changelog so you can measure the result.

## Skills

For what each skill does step by step, and how the tracked questions are used, see [docs/usage.md](docs/usage.md).

Skill names below are the Claude Code commands. In Codex, ask for a skill in plain language (for example "run the seo-kingdom weekly loop for example.com") or pick it from Codex's skill list.

| skill | what it does | cadence |
|---|---|---|
| `/seo-kingdom:site-setup` | profile, one-sentence positioning, 30 buyer questions, GSC hookup, AI-crawler access check | once per site |
| `/seo-kingdom:opportunities` | GSC → CTR gaps, long questions, comparison queries, positions 4–20, decay, cannibalisation, prune, internal links | weekly (called by weekly) |
| `/seo-kingdom:ai-visibility` | buyer questions → OpenAI API + Claude subagents (+ optional browser sweep) → recommended / cited / named / missing | weekly (called by weekly) |
| `/seo-kingdom:weekly` | **the main loop**: measure last change → pick ONE page → draft → approve → ship → changelog | weekly |
| `/seo-kingdom:offsite` | drafts for listicle outreach, Reddit, profile consistency, YouTube (never sends) | every 2–4 weeks |
| `/seo-kingdom:agent-install-test` | can a clean coding agent install your product from your docs? | after doc changes |

## Prerequisites

- [Claude Code](https://claude.com/claude-code) or [Codex](https://developers.openai.com/codex) (CLI 0.169 or later, which supports plugins)
- Python 3.10+
- [`uv`](https://docs.astral.sh/uv/), used to run `gsc_pull.py` and `anthropic_visibility.py` (their dependencies are declared as inline script metadata)
- For Search Console data: a Google Cloud project with the Search Console API enabled (see [GSC setup](skills/opportunities/references/gsc-setup.md))
- For the API visibility engines (optional): `OPENAI_API_KEY` for `openai-api`, `ANTHROPIC_API_KEY` for `anthropic-api`, or both. Each is a paid API. Default models are `gpt-5` and `claude-opus-5-5`; override them with `SEO_OPENAI_MODEL` / `SEO_ANTHROPIC_MODEL`. Neither key is needed for the `claude-code` engine inside Claude Code. In Codex, the API engines are the only visibility engines, so set at least one key.

## Install

### Claude Code

```bash
claude plugin marketplace add moonbox3/seo-kingdom
```
```bash
claude plugin install seo-kingdom@seo-kingdom
```

Update:

```bash
claude plugin marketplace update seo-kingdom && claude plugin update seo-kingdom@seo-kingdom
```

Start a new session after installing or updating.

### Codex

```bash
codex plugin marketplace add moonbox3/seo-kingdom
```
```bash
codex plugin add seo-kingdom@seo-kingdom
```

Update:

```bash
codex plugin marketplace upgrade seo-kingdom && codex plugin add seo-kingdom@seo-kingdom
```

Start a new Codex session after installing or updating. The scripts call Search Console, OpenAI and Anthropic, so they need network access: if Codex's sandbox blocks it, approve those commands when Codex asks.

## Quickstart

Steps 1–2 run in your terminal, once. Steps 3–5 are typed into a Claude Code or Codex session.

1. **Search Console** (recommended). Create an OAuth client by following [GSC setup](skills/opportunities/references/gsc-setup.md), then sign in yourself. The command opens Google's sign-in in your browser; the agent never handles your Google password:

   Claude Code:

   ```bash
   uv run "$(ls -d ~/.claude/plugins/cache/seo-kingdom/seo-kingdom/*/ | sort -V | tail -1)scripts/gsc_pull.py" auth
   ```

   Codex:

   ```bash
   uv run "$(ls -d ~/.codex/plugins/cache/seo-kingdom/seo-kingdom/*/ | sort -V | tail -1)scripts/gsc_pull.py" auth
   ```

   Your site must already be a verified property in Search Console. No API access? The skills can work from the CSV exports instead (see the fallback in the setup guide).

2. **API keys** (optional, for the API visibility engines). Depending on which engines you want, put `OPENAI_API_KEY=...`, `ANTHROPIC_API_KEY=...`, or both in `~/.config/seo-kingdom/.env` (each is a paid API; optionally override the models with `SEO_OPENAI_MODEL=...` / `SEO_ANTHROPIC_MODEL=...`, defaults `gpt-5` / `claude-opus-5-5`), then `chmod 600 ~/.config/seo-kingdom/.env`. Exported environment variables take priority over the file. Neither key is required to use the `claude-code` engine inside Claude Code.

3. **`/seo-kingdom:site-setup <domain>`**: an interview. The agent asks about your product, who it's for and not for, competitors and dated facts, then writes `profile.md`, about 30 tracked buyer questions, and `site.json`, connects Search Console, and checks that AI crawlers can read your pages. Set `repo` in `site.json` to your site's source checkout if you want the weekly loop to edit pages for you.

4. **`/seo-kingdom:ai-visibility <domain>`**: records a baseline of whether AI assistants recommend, cite, name or miss you.

5. **Each week: `/seo-kingdom:weekly <domain>`.** See below.

## A typical week

`/seo-kingdom:weekly <domain>` refreshes Search Console and AI-visibility data, checks how last week's change did, and picks **one** page to improve. It shows you the proposed change (title, H1, a question heading with a direct answer, comparison block, internal links) and **stops until you approve**.

- If `site.json` has a `repo`, it edits the files there on a new `seo/<date>-<slug>` branch. It doesn't commit or push unless you ask.
- Otherwise it gives you the change to apply yourself.
- After you deploy, request indexing for the page in Search Console's URL Inspection. The API can't do it, so this step is yours.
- Every change is logged in `changelog.md`, so next week's run can measure it.

Every 2–4 weeks, `/seo-kingdom:offsite <domain>` drafts outreach for the pages AI assistants cite. You review and send them yourself.

## Where data lives

Code runs from the installed plugin folder. Your per-site data lives outside it:

```
~/.seo-kingdom/sites/<domain>/
  site.json  profile.md  questions.md  changelog.md  citations.csv
  data/gsc/<date>/*.csv   data/bing/   runs/<date>/{opportunities.md, ai-access.md, visibility/…}
```

Set `SEO_KINGDOM_HOME` to use a different data folder. Credentials (GSC OAuth client and token, `.env`) live in `~/.config/seo-kingdom/`, never in the data folder or the repo; set `SEO_KINGDOM_CONFIG` to use a different credentials folder.

### Running scripts yourself

The skills run the scripts for you. To run one by hand (the Search Console sign-in, for example), set `P` to the installed plugin folder for your tool, or to your checkout if you cloned the repo:

```bash
P="$(ls -d ~/.claude/plugins/cache/seo-kingdom/seo-kingdom/*/ | sort -V | tail -1)"   # Claude Code
```
```bash
P="$(ls -d ~/.codex/plugins/cache/seo-kingdom/seo-kingdom/*/ | sort -V | tail -1)"    # Codex
```

Then run, for example, `uv run "$P/scripts/gsc_pull.py" properties`.

## Local development

```bash
git clone https://github.com/moonbox3/seo-kingdom
```

Install from your checkout instead of GitHub:

```bash
claude plugin marketplace add ./seo-kingdom && claude plugin install seo-kingdom@seo-kingdom
```
```bash
codex plugin marketplace add ./seo-kingdom && codex plugin add seo-kingdom@seo-kingdom
```

Both tools may run an installed plugin from a cached copy rather than your checkout, so after editing a skill, bump `version` in both `.claude-plugin/plugin.json` and `.codex-plugin/plugin.json`, run the update command for your tool, and start a new session.

## Responsible use

- **API engines:** your tracked questions are sent to OpenAI and/or Anthropic whenever the `openai-api` / `anthropic-api` engines run.
- **AI access check:** `ai_access_check.py` requests pages using AI-crawler user agents (GPTBot, ClaudeBot, PerplexityBot, …). Run it only against sites you own or are authorised to test.
- **Browser sweep:** the optional sweep drives ChatGPT, Gemini, Perplexity, Google and similar products in a browser. That may conflict with those services' terms. It is off by default, and you are responsible for whether you run it.
- **Off-site:** `offsite` only drafts emails, replies and profile text. It never sends, posts or comments.
- **Agent install test:** `agent-install-test` runs a coding agent that installs and executes third-party packages. Run it in a sandbox or throwaway environment.

## License

[MIT](LICENSE)
