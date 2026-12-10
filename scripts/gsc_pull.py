# /// script
# requires-python = ">=3.10"
# dependencies = ["google-api-python-client>=2.100", "google-auth-oauthlib>=1.2"]
# ///
"""Pull Search Console data for a site (read-only scope).

  uv run gsc_pull.py auth                    # one-time browser OAuth; token -> ~/.config/seo-kingdom/
  uv run gsc_pull.py properties              # list properties this Google account can see
  uv run gsc_pull.py pull --site example.com # 16 months of query/page/query+page + 28d recent/prior windows

Writes $SEO_KINGDOM_HOME/sites/<domain>/data/gsc/<YYYY-MM-DD>/:
  queries, pages, query_page           16 months
  pages_recent, queries_recent,        last 28 days of data
    query_page_recent
  pages_prior, queries_prior           the 28 days before that
  totals.csv                           site totals per window, for web search and, where the API
                                       offers it, Google's generative AI features (AI Overviews and
                                       AI Mode, reported as one number, without a position). Totals
                                       include impressions from queries the per-query files leave out
                                       (anonymised queries and rows past Google's reporting limits).
  ai_pages_recent.csv                  generative-AI clicks/impressions per page, if the API allows it
"""
import argparse
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import CONFIG_DIR, die, load_site, site_dir, today, write_csv  # noqa: E402

SCOPES = ["https://www.googleapis.com/auth/webmasters.readonly"]
SECRET = CONFIG_DIR / "gsc-client-secret.json"
TOKEN = CONFIG_DIR / "gsc-token.json"
FIELDS = ["query", "page", "clicks", "impressions", "ctr", "position"]
# Search Analytics `scope` for Google's generative AI features (AI Overviews + AI Mode, one combined
# number), added to the API in December 2026. Clicks, impressions and CTR only.
AI_SCOPE = "generativeAi"


def creds(interactive=False):
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    c = Credentials.from_authorized_user_file(str(TOKEN), SCOPES) if TOKEN.exists() else None
    if c and c.valid:
        return c
    if c and c.expired and c.refresh_token:
        try:
            c.refresh(Request())
        except RefreshError:
            if not interactive:
                die(f"the Search Console token in {TOKEN} expired or was revoked - re-run: "
                    'uv run "$P/scripts/gsc_pull.py" auth . If the OAuth consent screen is in "Testing", '
                    "Google expires the token after 7 days; publish the app to stop that.")
            c = None  # `auth`: ignore the stale token and sign in again below
    if not (c and c.valid):
        if not interactive:
            missing = "" if SECRET.exists() else f" (first save your OAuth Desktop client JSON at {SECRET}; see skills/opportunities/references/gsc-setup.md)"
            die(f'not signed in to Search Console - run: uv run "$P/scripts/gsc_pull.py" auth{missing}')
        if not SECRET.exists():
            die(f"put your OAuth Desktop client JSON at {SECRET} (see skills/opportunities/references/gsc-setup.md)")
        c = InstalledAppFlow.from_client_secrets_file(str(SECRET), SCOPES).run_local_server(port=0)
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    TOKEN.write_text(c.to_json())
    TOKEN.chmod(0o600)
    return c


def service():
    from googleapiclient.discovery import build
    return build("searchconsole", "v1", credentials=creds(), cache_discovery=False)


def query(svc, prop, start, end, dims, scope=None):
    rows, start_row = [], 0
    while True:
        body = {"startDate": start.isoformat(), "endDate": end.isoformat(), "dimensions": dims,
                "rowLimit": 25000, "startRow": start_row, "type": "web"}
        if scope:
            body["scope"] = scope
        resp = svc.searchanalytics().query(siteUrl=prop, body=body).execute()
        batch = resp.get("rows", [])
        for r in batch:
            d = dict(zip(dims, r.get("keys", [])))
            d.update({k: r.get(k, 0) for k in ("clicks", "impressions", "ctr", "position")})
            rows.append(d)
        if len(batch) < 25000:
            return rows
        start_row += 25000


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("auth")
    sub.add_parser("properties")
    p = sub.add_parser("pull")
    p.add_argument("--site", required=True)
    p.add_argument("--months", type=int, default=16)
    a = ap.parse_args()

    if a.cmd == "auth":
        creds(interactive=True)
        print(f"authorised; token saved to {TOKEN}")
        return
    if a.cmd == "properties":
        for s in service().sites().list().execute().get("siteEntry", []):
            print(f"{s['siteUrl']}\t{s['permissionLevel']}")
        return

    cfg = load_site(a.site)
    prop = cfg.get("gsc_property") or die("site.json has no gsc_property")
    svc = service()
    end = dt.date.today() - dt.timedelta(days=3)  # GSC data lags ~2-3 days
    start = max(end - dt.timedelta(days=int(a.months * 30.4)), end - dt.timedelta(days=486))
    out = site_dir(a.site) / "data" / "gsc" / today()

    recent = (end - dt.timedelta(days=27), end)
    prior = (end - dt.timedelta(days=55), end - dt.timedelta(days=28))
    jobs = {
        "queries": (start, end, ["query"]),
        "pages": (start, end, ["page"]),
        "query_page": (start, end, ["query", "page"]),
        "pages_recent": (*recent, ["page"]),
        "pages_prior": (*prior, ["page"]),
        "queries_recent": (*recent, ["query"]),
        "queries_prior": (*prior, ["query"]),
        "query_page_recent": (*recent, ["query", "page"]),
    }
    for name, (s, e, dims) in jobs.items():
        rows = query(svc, prop, s, e, dims)
        write_csv(out / f"{name}.csv", rows, [f for f in FIELDS if f in dims or f not in ("query", "page")])
        print(f"{name:15s} {len(rows):>7,} rows  {s}..{e}")

    totals = []
    for window, (s, e) in (("recent", recent), ("prior", prior)):
        for scope in ("web", AI_SCOPE):
            try:
                rows = query(svc, prop, s, e, [], scope=None if scope == "web" else scope)
            except Exception as ex:  # older API surface or a property without AI data
                if scope == AI_SCOPE:
                    print(f"generative AI data not available for this property ({type(ex).__name__}); skipped")
                    continue
                raise
            r = rows[0] if rows else {"clicks": 0, "impressions": 0, "ctr": 0}
            totals.append({"window": window, "start": s, "end": e, "scope": scope,
                           **{k: r.get(k, 0) for k in ("clicks", "impressions", "ctr")},
                           # Google reports no average position for generative AI features
                           "position": r.get("position", 0) if scope == "web" else ""})
    write_csv(out / "totals.csv", totals, ["window", "start", "end", "scope", "clicks", "impressions", "ctr", "position"])
    print(f"{'totals':15s} {len(totals):>7,} rows")
    if any(t["scope"] == AI_SCOPE for t in totals):
        try:
            rows = query(svc, prop, *recent, ["page"], scope=AI_SCOPE)
            write_csv(out / "ai_pages_recent.csv", rows, ["page", "clicks", "impressions", "ctr"])
            print(f"{'ai_pages_recent':15s} {len(rows):>7,} rows")
        except Exception as ex:
            print(f"generative AI data per page not available ({type(ex).__name__}); skipped")
    (out / "RANGE.txt").write_text(f"property={prop}\nstart={start}\nend={end}\n"
                                   f"recent={recent[0]}..{recent[1]}\nprior={prior[0]}..{prior[1]}\n")
    print(out)


if __name__ == "__main__":
    main()
