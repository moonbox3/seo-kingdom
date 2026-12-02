---
name: agent-install-test
description: Tests whether a coding agent with no prior context can install and use a product from its public docs alone, logs every place it trips (outdated examples, wrong package names, confusing auth steps), proposes doc fixes, and re-tests after they ship. Use for products that coding agents install (SDKs, CLIs, APIs, libraries) when the user says "agent install test", "can claude set up our product", "test our docs with an agent", or "agent-readiness check".
---

# seo-kingdom:agent-install-test

```bash
P="${CLAUDE_PLUGIN_ROOT}"                    # plugin code (scripts, references). If empty (Codex, or any shell outside a plugin session), use the folder two levels above this SKILL.md
D="${SEO_KINGDOM_HOME:-$HOME/.seo-kingdom}"  # your data
S="$D/sites/<domain>"
```

Requires `$S/site.json` with `agent_install` with `enabled: true`, a `docs_url`, and a `task`.

## 1. Clean run
- Make an empty temp folder in the scratchpad (never inside the user's repos).
- **Claude Code:** start a `general-purpose` subagent. Its prompt contains only the following text, filled in, and nothing about the product's internals or this repo:
  ```
  In <temp dir>, accomplish this task using only the public documentation starting at <docs_url>
  (and pages it links to) plus normal package registries: <task>.
  Do not use any credentials found on this machine. If a step needs an account, API key or
  sign-in, stop there and report exactly what the docs told you to do.
  Keep a numbered log of every command you ran, every doc page you read, and every point where
  the docs were wrong, outdated, ambiguous or missing (quote the doc text and the actual error).
  End with: SUCCESS or BLOCKED, the step you got stuck on, and the log.
  ```
- **Codex:** run the same prompt through `codex exec` in the temp folder, so the run starts from a clean session.

## 2. Triage the log into a fix list
| # | doc page | what the doc says | what actually happens | fix |
Focus on wrong package or import names, outdated snippets, missing install prerequisites, unclear auth steps, and broken links.

## 3. Propose fixes
If the docs live in `site.json.repo`, draft the edits on a branch after the user approves. Otherwise output the replacement text.

## 4. Re-test
Once the fixes ship, run step 1 again with a **new** subagent. Record before and after in `$S/changelog.md` under an `agent-install` entry.

## Rules
- This runs a coding agent that installs third-party packages and executes their code. Run it only in a sandbox or throwaway environment (container, VM, or disposable machine), and tell the user so before starting.
- Never give the subagent real credentials. Auth steps are recorded, not completed.
- Delete the temp folder afterwards.
