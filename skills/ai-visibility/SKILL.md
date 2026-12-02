---
name: ai-visibility
description: Measures whether AI assistants name, cite, or recommend a site. Runs the site's tracked buyer questions and branded prompts through the OpenAI API and the Claude API with web search (whichever keys are set), through fresh Claude subagents (in Claude Code), and optionally through a browser sweep of ChatGPT, Gemini, Perplexity and Google AI. Scores each answer as recommended / cited / named / missing, diffs against last run, logs every cited URL, and flags wrong prices or features in branded answers. Use when the user says "check AI visibility", "are we showing up in ChatGPT", "run the buyer questions", "AI citation check", or "LLM visibility" for a seo-kingdom site.
---

# seo-kingdom:ai-visibility

```bash
P="${CLAUDE_PLUGIN_ROOT}"                    # plugin code (scripts, references). If empty (Codex, or any shell outside a plugin session), use the folder two levels above this SKILL.md
D="${SEO_KINGDOM_HOME:-$HOME/.seo-kingdom}"  # your data
S="$D/sites/<domain>"
R="$S/runs/$(date +%F)/visibility"
```

Requires `$S/questions.md` and `$S/site.json` (see `/seo-kingdom:site-setup`).

## Engines

Every result file is labelled with its engine. Never combine engines into one score.

| engine | how | when |
|---|---|---|
| `openai-api` | `python3 $P/scripts/openai_visibility.py --site <d>` (needs `OPENAI_API_KEY`) | every run, if the key is set |
| `anthropic-api` | `uv run $P/scripts/anthropic_visibility.py --site <d>` (needs `ANTHROPIC_API_KEY`) | every run, if the key is set |
| `claude-code` | fresh subagents with web search. See `$P/skills/ai-visibility/references/claude-engine.md` | every run, **in Claude Code only** |
| `browser-<product>` | built-in browser or Chrome on the consumer sites. See `$P/skills/ai-visibility/references/browser-sweep.md` | optional, off by default; only when the user asks |

`anthropic-api` does not replace `claude-code`: one measures the Claude API with its web search tool, the other measures Claude Code subagents, so they are separate engines.

Running inside Codex: use `anthropic-api` and `openai-api` only. Codex sees the conversation context, so it can't act as a clean engine itself.

## Steps

1. **Check which keys are set.** The scripts read `OPENAI_API_KEY` / `SEO_OPENAI_MODEL` and `ANTHROPIC_API_KEY` / `SEO_ANTHROPIC_MODEL` from the environment or from `~/.config/seo-kingdom/.env`; a real environment variable wins. Check presence only, e.g. `{ [ -n "$ANTHROPIC_API_KEY" ] || grep -Eqs '^(export )?ANTHROPIC_API_KEY=.+' "${SEO_KINGDOM_CONFIG:-$HOME/.config/seo-kingdom}/.env"; } && echo set` (same for `OPENAI_API_KEY`); a script whose key is missing exits with `... is not set`. Run each API engine whose key is set. If neither is set: in Claude Code, the `claude-code` engine still runs; in Codex, ask the user to add one or both keys to that file themselves (if the file doesn't exist, create it with placeholders as in step 4 of `$P/skills/site-setup/SKILL.md`). Never print a key, `cat` the .env file, write a key anywhere, or ask the user to paste one into chat.
2. **OpenAI** (if `OPENAI_API_KEY` is set). Run `python3 $P/scripts/openai_visibility.py --site <d> --samples 2`. Use `--samples 1` for a quick check. The model defaults to `$SEO_OPENAI_MODEL` or `gpt-5`; if the user knows the current ChatGPT default model, use that. Reasoning effort comes from `$SEO_OPENAI_REASONING` or `--reasoning <level>`; unset, the model's own default applies.
3. **Claude API** (if `ANTHROPIC_API_KEY` is set). Run `uv run $P/scripts/anthropic_visibility.py --site <d> --samples 2`. `--only`, `--model`, `--workers` and `--dry-run` work as for OpenAI; `--max-searches N` caps web searches per question. The model defaults to `$SEO_ANTHROPIC_MODEL` or `claude-opus-5-5`; effort comes from `$SEO_ANTHROPIC_EFFORT` or `--effort <level>` (default `medium`). A refusal or failed search is recorded on the row, not fatal.
4. **Claude Code** (Claude Code only). Follow `$P/skills/ai-visibility/references/claude-engine.md`: 2 samples per question, a fresh subagent per batch and sample, collected into `$R/claude-code.jsonl` by `collect_agent_answers.py`.
5. **Browser sweep** (optional, off by default). Run it only when the user asks for it, and only after they confirm they accept the caveats in that file. Follow `$P/skills/ai-visibility/references/browser-sweep.md`.
6. **First score.** Run `python3 $P/scripts/score_visibility.py --site <d>`. It sets named/cited automatically and lists the answers still waiting for a judgment.
7. **Judge** each answer in that list, following `$P/skills/ai-visibility/references/judging.md`. Write `$R/judgments.csv` (`id,recommended,fact_errors`), then re-run `score_visibility.py`.
8. **Report** from `$R/summary.md`:
   - the visibility rate per engine, with its sample count, and what changed since last run. If the engines ran different sample counts (e.g. a quick `--samples 1`), say their rates aren't directly comparable
   - **the missing questions: this is the work queue**
   - the third-party pages that get cited when you're missing. These feed `/seo-kingdom:offsite`
   - any wrong facts, with the source URL the AI used. Follow that claim back to its source: is the error on our own site, or on a third-party page?

## Rules
- The `openai-api` and `anthropic-api` engines send every tracked question to OpenAI / Anthropic (paid APIs). Questions are sent as written; nothing else from the site folder is sent.
- The question text goes to the engines **unchanged**. Never add the brand, `profile.md`, or hints.
- Judge "recommended" strictly: a list position alone doesn't count (see judging.md).
- The results are a trend signal. API and agent answers differ from what consumers see on claude.ai or chatgpt.com, so say so when reporting.
