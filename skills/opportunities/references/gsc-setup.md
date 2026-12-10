# Search Console API setup (one time, covers every site)

Who does what: the **agent** runs every command here. The **human** does only part A (Google Cloud console) and the Google sign-in in part B, because both need their Google account. The agent never sees the Google password, and never asks for it.

Paths: `$P` is the plugin folder (`${CLAUDE_PLUGIN_ROOT}` in Claude Code; in Codex, two levels above the calling SKILL.md; running a command yourself, see "Running scripts yourself" in the README). `C="${SEO_KINGDOM_CONFIG:-$HOME/.config/seo-kingdom}"` is the credentials folder.

The site must already be a verified property in Search Console. No API access, or the user would rather not set it up? Use the CSV fallback at the end.

## A. Create the OAuth client (human)

Agent: first check whether this is already done: `test -f "$C/gsc-client-secret.json" && echo present`. If it is, go to B. Otherwise give the user steps 1–5 below as written, then stop and wait until they say the file is saved.

1. Go to https://console.cloud.google.com/ and create a project (any name, e.g. `seo-kingdom`).
2. **APIs & Services → Library**. Enable **Google Search Console API**.
3. **APIs & Services → OAuth consent screen** (newer consoles call it **Google Auth Platform**, with Branding / Audience / Data access pages). Choose External (or Internal on Workspace), add yourself as a test user, and add the scope `.../auth/webmasters.readonly`.
4. **APIs & Services → Credentials → Create credentials → OAuth client ID** (or **Google Auth Platform → Clients → Create client**). Application type: **Desktop app**. Download the JSON.
5. Save it as `~/.config/seo-kingdom/gsc-client-secret.json` (create the folder if needed; use `$SEO_KINGDOM_CONFIG/gsc-client-secret.json` if you set that variable).

Agent, once the user says it's saved:
```bash
test -f "$C/gsc-client-secret.json" && chmod 600 "$C/gsc-client-secret.json" && echo ok
```
If the file isn't there, say the exact path you looked in and ask the user to move it there. Don't print the file's contents; it holds the client secret.

## B. Sign in (agent runs it, human signs in)

Tell the user first: "A browser window is opening for Google sign-in. Sign in with the account that owns the Search Console property and allow read-only access. I never see your password." Then run:
```bash
uv run "$P/scripts/gsc_pull.py" auth
```
How it works: `auth` runs Google's installed-app OAuth flow (`InstalledAppFlow.run_local_server(port=0)`). It starts a temporary web server on `localhost` on a random free port, opens the consent page in the default browser, prints the same URL ("Please visit this URL to authorize this application: …"), and **blocks until the browser redirects back** to that localhost port. There is no built-in timeout. When the sign-in completes it saves a refresh token to `$C/gsc-token.json` (mode 600) and prints `authorised; token saved to …`. Any stale token is ignored and replaced.

- Run it in the background, or with a timeout of 10 minutes or more, so it doesn't get killed while the user signs in.
- If no browser window appears, give the user the printed URL. It must be opened on this same machine, because the redirect goes to `localhost`.
- Codex sandbox: the command needs network access (Google) and a local port. If the sandbox blocks it, ask for approval for this command.
- If it fails with `put your OAuth Desktop client JSON at …`, part A isn't done.

## C. Verify (agent)

```bash
uv run "$P/scripts/gsc_pull.py" properties
```
It lists each property and permission level. Use it to pick `gsc_property` for `site.json` (`sc-domain:<domain>` or the URL-prefix form). If the site isn't listed, the signed-in account can't see it: ask the user to verify the site in Search Console or sign in with the right account (re-run B).

## Notes
- The scope is read-only. The API cannot press "Request indexing" in URL Inspection (that's only available in the UI), so the weekly loop asks the user to do it.
- If the consent screen stays in "Testing", Google expires the refresh token after 7 days and `pull` fails with "the Search Console token … expired or was revoked". Re-run B. Publishing the app (it can stay unverified for personal use) stops the 7-day expiry.
- **CSV fallback:** without the API, the user exports from Performance → Search results → Export → CSV, three times, into one folder `~/.seo-kingdom/sites/<domain>/data/gsc/<YYYY-MM-DD>/` (or `$SEO_KINGDOM_HOME/sites/...` if set):
  1. Date **Last 16 months**: keep `Queries.csv` and `Pages.csv` as they are.
  2. Date **Last 28 days**: save its `Pages.csv` as `pages_recent.csv` and its `Queries.csv` as `queries_recent.csv`. The weekly loop measures last week's change from `pages_recent.csv`, and the decay, trend and page 2–3 tables use them.
  3. Date **Custom**, the 28 days just before that window: save its `Pages.csv` as `pages_prior.csv` and its `Queries.csv` as `queries_prior.csv`.

  These are the same files `gsc_pull.py pull` writes. Without `query_page.csv` you lose the per-page query breakdown and the internal-link suggestions; without `query_page_recent.csv` the page 2–3 table can't name the page that ranks now; without `totals.csv` the trend table can't show site totals or generative-AI numbers (read those off the Performance and Generative AI reports instead).
- **Generative AI data:** `gsc_pull.py pull` asks the API for Google's generative AI features (AI Overviews and AI Mode, one combined number) and writes them to `totals.csv` and `ai_pages_recent.csv`. If the property or API version doesn't offer it, the pull says so and carries on; the Search Console UI's Generative AI report has the same numbers.
