---
name: ai-visibility
description: Measures whether AI assistants name, cite, or recommend a site. Runs the site's tracked buyer questions and branded prompts through the OpenAI API with web search, through fresh Claude subagents (in Claude Code), and optionally through a browser sweep of ChatGPT, Gemini, Perplexity and Google AI. Scores each answer as recommended / cited / named / missing, diffs against last run, logs every cited URL, and flags wrong prices or features in branded answers. Use when the user says "check AI visibility", "are we showing up in ChatGPT", "run the buyer questions", "AI citation check", or "LLM visibility" for a seo-kingdom site.
---

# seo-kingdom:ai-visibility

```bash
P="${CLAUDE_PLUGIN_ROOT}"                    # plugin code (scripts, references). If empty (e.g. Codex), use the folder two levels above this SKILL.md
D="${SEO_KINGDOM_HOME:-$HOME/.seo-kingdom}"  # your data
S="$D/sites/<domain>"
R="$S/runs/$(date +%F)/visibility"
```

Requires `$S/questions.md` and `$S/site.json` (see `/seo-kingdom:site-setup`).

## Engines

Every result file is labelled with its engine. Never combine engines into one score.

| engine | how | when |
|---|---|---|
| `openai-api` | `python3 $P/scripts/openai_visibility.py --site <d>` (needs `OPENAI_API_KEY`) | every run |
| `claude-code` | fresh subagents with web search. See `$P/skills/ai-visibility/references/claude-engine.md` | every run, **in Claude Code only** |
| `browser-<product>` | built-in browser or Chrome on the consumer sites. See `$P/skills/ai-visibility/references/browser-sweep.md` | optional, off by default; only when the user asks |

Running inside Codex: use `openai-api` only. Codex sees the conversation context, so it can't act as a clean engine itself.

## Steps

1. **Check the key.** The scripts read `OPENAI_API_KEY` (and `SEO_OPENAI_MODEL`) from the environment or from `~/.config/seo-kingdom/.env`; a real environment variable wins. If `openai_visibility.py` says the key isn't set, ask the user to add it to that file themselves. Never print it, `cat` the .env file, write it anywhere, or ask the user to paste it into chat.
2. **OpenAI.** Run `python3 $P/scripts/openai_visibility.py --site <d> --samples 2`. Use `--samples 1` for a quick check. The model defaults to `$SEO_OPENAI_MODEL` or `gpt-5`; if the user knows the current ChatGPT default model, use that.
3. **Claude** (Claude Code only). Follow `$P/skills/ai-visibility/references/claude-engine.md` to write `$R/claude-code.jsonl`.
4. **Browser sweep** (optional, off by default). Run it only when the user asks for it, and only after they confirm they accept the caveats in that file. Follow `$P/skills/ai-visibility/references/browser-sweep.md`.
5. **First score.** Run `python3 $P/scripts/score_visibility.py --site <d>`. It sets named/cited automatically and lists the answers still waiting for a judgment.
6. **Judge** each answer in that list, following `$P/skills/ai-visibility/references/judging.md`. Write `$R/judgments.csv` (`id,recommended,fact_errors`), then re-run `score_visibility.py`.
7. **Report** from `$R/summary.md`:
   - the visibility rate per engine, and what changed since last run
   - **the missing questions: this is the work queue**
   - the third-party pages that get cited when you're missing. These feed `/seo-kingdom:offsite`
   - any wrong facts, with the source URL the AI used. Follow that claim back to its source: is the error on our own site, or on a third-party page?

## Rules
- The `openai-api` engine sends every tracked question to OpenAI (a paid API). Questions are sent as written; nothing else from the site folder is sent.
- The question text goes to the engines **unchanged**. Never add the brand, `profile.md`, or hints.
- Judge "recommended" strictly: a list position alone doesn't count (see judging.md).
- The results are a trend signal. API and agent answers differ from what consumers see on claude.ai or chatgpt.com, so say so when reporting.
