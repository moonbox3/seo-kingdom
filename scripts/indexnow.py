#!/usr/bin/env python3
"""IndexNow: tell Bing, Yandex, Seznam, Naver, Yep and the other participating engines that URLs were
added, changed or deleted. Google doesn't take part, so this doesn't replace the sitemap or Search Console.

  python3 indexnow.py key    --site example.com             # make a key, save it in site.json
  python3 indexnow.py check  --site example.com             # is https://<host>/<key>.txt live and correct?
  python3 indexnow.py submit --site example.com --url URL [--url URL ...] [--urls FILE] [--send]

`key` prints the file to deploy: a text file named <key>.txt at the site root containing only the key.
`submit` is a dry run unless --send is given. It checks the hosted key first, keeps only URLs on the
canonical host, removes duplicates, and sends up to 10,000 URLs per request. Responses are logged to
runs/<today>/indexnow.json. Submit only URLs that really were added, changed or deleted.
"""
import argparse
import json
import secrets
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).parent))
from _common import die, load_site, run_dir, site_dir  # noqa: E402
from _web import fetch  # noqa: E402

ENDPOINT = "https://api.indexnow.org/indexnow"
BATCH = 10_000
STATUS = {200: "accepted", 202: "accepted (key validation pending)", 400: "bad request",
          403: "key not valid (file missing or wrong)", 422: "URLs don't belong to the host or key mismatch",
          429: "too many requests"}


def origin(cfg: dict) -> str:
    o = cfg.get("canonical_origin") or (cfg.get("key_urls") or [f"https://{cfg['domain']}/"])[0]
    u = urlparse(o)
    return f"{u.scheme}://{u.netloc}"


def key_url(cfg: dict) -> str:
    return f"{origin(cfg)}/{cfg['indexnow_key']}.txt"


def check(cfg: dict) -> tuple[bool, str]:
    if not cfg.get("indexnow_key"):
        return False, "no indexnow_key in site.json - run: indexnow.py key"
    r = fetch(key_url(cfg))
    if not r.ok:
        return False, f"{key_url(cfg)} answers {r.status}"
    if r.body.strip() != cfg["indexnow_key"]:
        return False, f"{key_url(cfg)} doesn't contain exactly the key"
    return True, f"{key_url(cfg)} is live"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("key", "check", "submit"):
        p = sub.add_parser(name)
        p.add_argument("--site", required=True)
        if name == "submit":
            p.add_argument("--url", action="append", default=[])
            p.add_argument("--urls", help="file with one URL per line")
            p.add_argument("--send", action="store_true", help="actually send (default: dry run)")
    a = ap.parse_args()
    cfg = load_site(a.site)
    path = site_dir(a.site) / "site.json"

    if a.cmd == "key":
        if cfg.get("indexnow_key"):
            print(f"site.json already has a key. Deploy: {key_url(cfg)}  (contents: the key, nothing else)")
            return
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["indexnow_key"] = secrets.token_hex(16)
        path.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
        cfg["indexnow_key"] = raw["indexnow_key"]
        print(f"saved indexnow_key in {path}")
        print(f"deploy a file at {key_url(cfg)} containing exactly: {cfg['indexnow_key']}")
        if cfg.get("repo"):
            print(f"(in the site's repo {cfg['repo']}, that is the static/public folder's {cfg['indexnow_key']}.txt)")
        return

    ok, msg = check(cfg)
    if a.cmd == "check":
        print(("ok: " if ok else "not ready: ") + msg)
        sys.exit(0 if ok else 1)

    urls = list(a.url)
    if a.urls:
        urls += [l.strip() for l in Path(a.urls).read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    host = urlparse(origin(cfg)).netloc
    keep, dropped = [], []
    for u in dict.fromkeys(urls):
        (keep if urlparse(u).netloc == host and u.startswith("https://") else dropped).append(u)
    if dropped:
        print(f"skipping {len(dropped)} URL(s) not on https://{host}: {dropped[:5]}")
    if not keep:
        die("no URLs to submit")
    if not ok:
        die(f"key not ready: {msg}")
    batches = [keep[i:i + BATCH] for i in range(0, len(keep), BATCH)]
    if not a.send:
        print(f"dry run: would POST {len(keep)} URL(s) in {len(batches)} request(s) to {ENDPOINT}")
        for u in keep[:20]:
            print("  ", u)
        print("add --send to submit")
        return

    log = []
    for b in batches:
        body = json.dumps({"host": host, "key": cfg["indexnow_key"], "keyLocation": key_url(cfg),
                           "urlList": b}).encode()
        req = urllib.request.Request(ENDPOINT, data=body, method="POST",
                                     headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                code = r.status
        except urllib.error.HTTPError as e:
            code = e.code
        except Exception as e:
            code = f"ERR {type(e).__name__}"
        log.append({"urls": len(b), "status": code, "meaning": STATUS.get(code, "")})
        print(f"{len(b)} URL(s): HTTP {code} {STATUS.get(code, '')}")
    out = run_dir(a.site) / "indexnow.json"
    prev = json.loads(out.read_text(encoding="utf-8")) if out.exists() else []
    failed = [u for b, r in zip(batches, log) if r["status"] not in (200, 202) for u in b]
    out.write_text(json.dumps(prev + [{"urls": keep, "results": log, "failed_urls": failed}], indent=1), encoding="utf-8")
    print(out)
    if failed:
        die(f"{len(failed)} URL(s) were not accepted; they're listed under failed_urls in {out}. "
            "Fix the cause shown above, then submit them again.")


if __name__ == "__main__":
    main()
