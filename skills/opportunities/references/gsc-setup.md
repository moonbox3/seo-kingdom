# Search Console API setup (one time, covers every site)

1. Go to https://console.cloud.google.com/ and create a project (any name, e.g. `seo-kingdom`).
2. **APIs & Services → Library**. Enable **Google Search Console API**.
3. **APIs & Services → OAuth consent screen**. Choose External (or Internal on Workspace), add yourself as a test user, and add the scope `.../auth/webmasters.readonly`.
4. **APIs & Services → Credentials → Create credentials → OAuth client ID**. Application type: **Desktop app**. Download the JSON.
5. Save it as `~/.config/seo-kingdom/gsc-client-secret.json`, then run:
   ```bash
   chmod 600 ~/.config/seo-kingdom/gsc-client-secret.json
   ```
6. Authorise in the browser (you do this step; the agent never handles your Google password). `$P` is the plugin folder: `${CLAUDE_PLUGIN_ROOT}` when run by a skill, the root of your checkout if you cloned the repo, or otherwise the installed copy:
   ```bash
   P="$(ls -d ~/.claude/plugins/cache/seo-kingdom/seo-kingdom/*/ | sort -V | tail -1)"   # Claude Code
   P="$(ls -d ~/.codex/plugins/cache/seo-kingdom/seo-kingdom/*/ | sort -V | tail -1)"    # Codex
   ```
   ```bash
   uv run "$P/scripts/gsc_pull.py" auth
   ```
7. Check that it worked:
   ```bash
   uv run "$P/scripts/gsc_pull.py" properties
   ```

Notes
- The scope is read-only. The API cannot press "Request indexing" in URL Inspection (that's only available in the UI), so the weekly loop asks you to do it.
- If the consent screen stays in "Testing", Google expires the refresh token after 7 days and you re-run `auth`. Publish the app (it can stay unverified for personal use) to avoid that.
- **CSV fallback:** without the API, export from Performance → Search results → Export → CSV, three times, into one folder `~/.seo-kingdom/sites/<domain>/data/gsc/<YYYY-MM-DD>/` (or `$SEO_KINGDOM_HOME/sites/...` if you set it):
  1. Date **Last 16 months**: keep `Queries.csv` and `Pages.csv` as they are.
  2. Date **Last 28 days**: save its `Pages.csv` as `pages_recent.csv`. The weekly loop measures last week's change from this file, and the decay table uses it.
  3. Date **Custom**, the 28 days just before that window: save its `Pages.csv` as `pages_prior.csv` (decay table only).

  These are the same files `gsc_pull.py pull` writes. Without `query_page.csv` you lose the per-page query breakdown and the internal-link suggestions.
