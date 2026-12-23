# seo-kingdom

A plugin for **Claude Code**, **Codex** and **Antigravity** that runs a weekly SEO and AI-visibility loop across one or more sites. It mines Google Search Console for work, checks whether AI assistants name, cite or recommend you, picks one page to improve each week, and keeps a changelog so you can measure the result.

## For AI agents

If you were asked to "install seo-kingdom" or "set up seo-kingdom for <domain>":

1. **Know your tool.** You are running in Claude Code, Codex or Antigravity. If unsure: `CLAUDECODE=1` in your shell means Claude Code; `ANTIGRAVITY_LS_ADDRESS` set means Antigravity.
2. **Check prerequisites first:** `uv --version`, `python3 --version` (3.10+), and `claude --version`, `codex --version` (Codex CLI 0.169+) or `agy --version` (Antigravity CLI). If anything is missing or too old, tell the user what to install and stop. Don't install system tools yourself.
3. **Install** (skip if the seo-kingdom skills are already available to you):
   - Claude Code: `claude plugin marketplace add moonbox3/seo-kingdom && claude plugin install seo-kingdom@seo-kingdom`
   - Codex: `codex plugin marketplace add moonbox3/seo-kingdom && codex plugin add seo-kingdom@seo-kingdom`
   - Antigravity: `agy plugin install https://github.com/moonbox3/seo-kingdom`
   - From a local checkout: use the checkout's path instead of `moonbox3/seo-kingdom` (for Antigravity, instead of the GitHub URL).
4. **Stop after installing.** Skills load only in a new session. Tell the user to start a new session (in Antigravity, a new conversation) and ask again ("set up seo-kingdom for <domain>"). Don't try to run the skills in this session.
5. **Set up the site:** run the site-setup skill (`/seo-kingdom:site-setup <domain>` in Claude Code; in Codex or Antigravity, the seo-kingdom `site-setup` skill). It tells you every command to run.
6. **Hand over exactly three steps**, stop, and wait for the user on each:
   - creating a Google Cloud OAuth Desktop client and saving its JSON to `~/.config/seo-kingdom/gsc-client-secret.json` (give them the console steps in [GSC setup](skills/opportunities/references/gsc-setup.md); you then check the file and `chmod 600` it);
   - signing in to Google in the browser window that `gsc_pull.py auth` opens (you run the command; it blocks until they finish);
   - pasting API keys into `~/.config/seo-kingdom/.env` (only if they want an API visibility engine; you create the file with commented placeholders and they paste the values).
7. **Never handle secrets.** Don't ask for, read, print or write a password or API key value. Check key presence only.
8. **Paths:** per-site data in `~/.seo-kingdom/sites/<domain>/` (`SEO_KINGDOM_HOME` overrides `~/.seo-kingdom`); credentials in `~/.config/seo-kingdom/` (`SEO_KINGDOM_CONFIG` overrides). Never put credentials in the data folder or a repo.
9. **Codex and Antigravity sandboxes:** the scripts call Google, OpenAI and Anthropic, and `auth` listens on a localhost port for Google's redirect. If the sandbox blocks that, request approval for the command; don't work around it.
10. No Search Console API access? site-setup falls back to CSV exports the user downloads.

## Skills

For what each skill does step by step, and how the tracked questions are used, see [docs/usage.md](docs/usage.md).

Skill names below are the Claude Code commands. In Codex or Antigravity, ask for a skill in plain language (for example "run the seo-kingdom weekly loop for example.com") or pick it from the tool's skill list.

| skill | what it does | cadence |
|---|---|---|
| `/seo-kingdom:site-setup` | profile, one-sentence positioning, 30 buyer questions, GSC hookup, AI-crawler access check | once per site |
| `/seo-kingdom:opportunities` | GSC → CTR gaps, long questions, comparison queries, positions 4–20, decay, cannibalisation, prune, internal links | weekly (called by weekly) |
| `/seo-kingdom:ai-visibility` | buyer questions → OpenAI API + Claude subagents (+ optional browser sweep) → recommended / cited / named / missing | weekly (called by weekly) |
| `/seo-kingdom:weekly` | **the main loop**: measure last change → pick ONE page → draft → approve → ship → changelog | weekly |
| `/seo-kingdom:offsite` | drafts for listicle outreach, Reddit, profile consistency, YouTube (never sends) | every 2–4 weeks |
| `/seo-kingdom:aso` | [iOS listing audit](skills/aso/SKILL.md), localized copy, screenshot review, store metrics, keyword ranks and small [Apple Ads tests](skills/aso/references/apple-ads.md) | optional, weekly |
| `/seo-kingdom:agent-install-test` | can a clean coding agent install your product from your docs? | after doc changes |

## Prerequisites

- [Claude Code](https://claude.com/claude-code), [Codex](https://developers.openai.com/codex) (CLI 0.169 or later, which supports plugins) or [Antigravity](https://antigravity.google) (with its `agy` CLI, used to install the plugin)
- Python 3.10+
- [`uv`](https://docs.astral.sh/uv/), used to run `gsc_pull.py` and `anthropic_visibility.py` (their dependencies are declared as inline script metadata)
- For Search Console data: a Google Cloud project with the Search Console API enabled (see [GSC setup](skills/opportunities/references/gsc-setup.md))
- For the API visibility engines (optional): `OPENAI_API_KEY` for `openai-api`, `ANTHROPIC_API_KEY` for `anthropic-api`, or both. Each is a paid API. Default models are `gpt-5` and `claude-opus-5-5`; override them with `SEO_OPENAI_MODEL` / `SEO_ANTHROPIC_MODEL`. Reasoning effort: `SEO_OPENAI_REASONING` (e.g. `low` / `medium` / `high`; unset uses the model's default) and `SEO_ANTHROPIC_EFFORT` (`low` / `medium` / `high` / `xhigh` / `max`; default `medium`). Neither key is needed for the `claude-code` engine inside Claude Code. In Codex and Antigravity, the API engines are the only visibility engines, so set at least one key.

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

### Antigravity

Install the plugin with the Antigravity CLI (`agy`; see [Antigravity's getting started](https://antigravity.google/docs/getting-started) if you don't have it):

```bash
agy plugin install https://github.com/moonbox3/seo-kingdom
```

`agy` converts the plugin and installs it to `~/.gemini/config/plugins/seo-kingdom`, where the Antigravity CLI, app and IDE all find it. Check it with `agy plugin list`: seo-kingdom should be enabled with 7 skills.

Update (there is no `agy plugin update`, so reinstall):

```bash
agy plugin uninstall seo-kingdom && agy plugin install https://github.com/moonbox3/seo-kingdom
```

Start a new conversation after installing or updating. If Antigravity's terminal sandbox blocks the scripts' network calls or the localhost sign-in, approve those commands when it asks.

## Quickstart

Install the plugin (see [Install](#install)) and start a new session. Then ask your agent:

> set up seo-kingdom for example.com

You can also ask it to "install seo-kingdom" first; it follows [For AI agents](#for-ai-agents).

The agent runs `/seo-kingdom:site-setup` (in Codex or Antigravity, the `site-setup` skill), which:

- checks `uv` and Python, and creates your site folder
- connects Search Console: runs the sign-in command, then lists your properties to pick the right one
- creates `~/.config/seo-kingdom/.env` with placeholder lines, if you want the API visibility engines
- interviews you about your product, who it's for and not for, competitors and dated facts, then writes `profile.md`, about 30 tracked buyer questions (you edit the list), and `site.json`
- checks that AI crawlers can read your pages
- suggests a baseline run of `/seo-kingdom:ai-visibility <domain>`

You'll be asked to do three things yourself, because they need your own accounts:

1. **Create a Google OAuth client.** In the Google Cloud console, enable the Search Console API and create an OAuth client of type Desktop app, then save its JSON as `~/.config/seo-kingdom/gsc-client-secret.json`. The agent gives you the exact steps (also in [GSC setup](skills/opportunities/references/gsc-setup.md)). Your site must already be a verified property in Search Console. No API access? The skills can work from Search Console's CSV exports instead.
2. **Sign in to Google** in the browser window that opens. The agent never sees your password.
3. **Paste API keys** (optional) into `~/.config/seo-kingdom/.env`: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, or both. Each is a paid API; optionally override the models with `SEO_OPENAI_MODEL` / `SEO_ANTHROPIC_MODEL` (defaults `gpt-5` / `claude-opus-5-5`) and the reasoning effort with `SEO_OPENAI_REASONING` / `SEO_ANTHROPIC_EFFORT`. Exported environment variables take priority over the file. Neither key is needed for the `claude-code` engine inside Claude Code; in Codex or Antigravity, set at least one. Never paste a key into the chat.

Set `repo` in `site.json` to your site's source checkout if you want the weekly loop to edit pages for you. After setup, run **`/seo-kingdom:weekly <domain>` each week** (see below).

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
  data/aso/<app-id>/{snapshots.json, changes.md, ads.md, ads/<date>/*.csv}   runs/<date>/{aso.md, aso-review.md}
  data/gsc/<date>/*.csv   data/bing/   runs/<date>/{opportunities.md, ai-access.md, visibility/…}
```

Set `SEO_KINGDOM_HOME` to use a different data folder. Credentials (GSC OAuth client and token, `.env`) live in `~/.config/seo-kingdom/`, never in the data folder or the repo; set `SEO_KINGDOM_CONFIG` to use a different credentials folder.

<details>
<summary>Running scripts yourself (optional)</summary>

The skills run the scripts for you. To run one by hand, set `P` to the plugin folder. Pick the line that matches how you installed it:

```bash
P="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/seo-kingdom/seo-kingdom/*/ | sort -V | tail -1)"   # Claude Code
```
```bash
P="$(ls -d "${CODEX_HOME:-$HOME/.codex}"/plugins/cache/seo-kingdom/seo-kingdom/*/ | sort -V | tail -1)"    # Codex
```
```bash
P=~/.gemini/config/plugins/seo-kingdom   # Antigravity
```
```bash
P=~/path/to/seo-kingdom   # a clone of this repo
```

Run every script with `uv run`. Two of them (`gsc_pull.py`, `anthropic_visibility.py`) declare their own dependencies, which `uv` installs on first run; the rest need only Python 3.10+. Every script takes `--help`, and all but `gsc_pull.py` take `--site <domain>`.

| script | what it does |
|---|---|
| `new_site.py` | creates the site folder from the templates; never overwrites existing files |
| `gsc_pull.py auth` / `properties` / `pull` | Google sign-in (opens your browser and waits) / list the Search Console properties you can see / pull Search Console data (read-only) |
| `opportunities.py` | turns a Search Console pull into ranked work queues, plus brand vs non-brand and page 2–3 trends |
| `ai_access_check.py` | checks whether search and AI crawlers can reach, read and index your important pages (robots.txt per crawler, bot walls, noindex, canonicals, raw HTML); run it only on sites you own or may test |
| `launch_check.py` | day-1 check for a new domain: one canonical host in one redirect, robots.txt `Sitemap:`, sitemap structure and `lastmod`, canonical = sitemap = internal-link URL, WebSite/Organization markup, favicon |
| `indexnow.py key` / `check` / `submit` | makes and verifies an IndexNow key, then submits changed URLs to Bing and the other IndexNow engines (dry run unless `--send`) |
| `openai_visibility.py` | asks each tracked question through the OpenAI API with web search (needs `OPENAI_API_KEY`) |
| `anthropic_visibility.py` | asks each tracked question through the Claude API with web search (needs `ANTHROPIC_API_KEY`) |
| `collect_agent_answers.py` | turns the Claude Code subagents' answers into `claude-code.jsonl` records |
| `score_visibility.py` | scores answers as recommended / cited / named / missing, compares with the last run, logs citations |

For example:

```bash
uv run "$P/scripts/gsc_pull.py" auth
```
```bash
uv run "$P/scripts/gsc_pull.py" properties
```

</details>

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
```bash
agy plugin install ./seo-kingdom
```

All three tools run an installed copy rather than your checkout, so after editing a skill, bump `version` in both `.claude-plugin/plugin.json` and `.codex-plugin/plugin.json` (Antigravity reads the Claude manifest), run the update command for your tool, and start a new session. Check the result with `agy plugin validate ./seo-kingdom`; its error that this "looks like a Claude Code plugin" is expected, because `agy plugin install` converts it.

## Responsible use

- **API engines:** your tracked questions are sent to OpenAI and/or Anthropic whenever the `openai-api` / `anthropic-api` engines run.
- **AI access check:** `ai_access_check.py` requests pages using AI search-crawler user agents (OAI-SearchBot, Claude-SearchBot, PerplexityBot). Run it only against sites you own or are authorised to test. `launch_check.py` only sends ordinary browser requests.
- **IndexNow:** `indexnow.py submit` sends URLs to the IndexNow API only with `--send`; without it, it prints what it would send.
- **Browser sweep:** the optional sweep drives ChatGPT, Gemini, Perplexity, Google and similar products in a browser. That may conflict with those services' terms. It is off by default, and you are responsible for whether you run it.
- **Off-site:** `offsite` only drafts emails, replies and profile text. It never sends, posts or comments.
- **Agent install test:** `agent-install-test` runs a coding agent that installs and executes third-party packages. Run it in a sandbox or throwaway environment.

## License

[MIT](LICENSE)
