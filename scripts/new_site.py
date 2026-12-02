#!/usr/bin/env python3
"""Scaffold $SEO_KINGDOM_HOME/sites/<domain>/ (default ~/.seo-kingdom) from templates. Never overwrites existing files."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import SITES, TEMPLATES  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--site", required=True, help="bare domain, e.g. example.com")
a = ap.parse_args()

domain = a.site.lower().removeprefix("https://").removeprefix("http://").removeprefix("www.").strip("/")
d = SITES / domain
for sub in ("data/gsc", "data/bing", "runs"):
    (d / sub).mkdir(parents=True, exist_ok=True)

for name in ("site.json", "profile.md", "questions.md", "changelog.md"):
    dst = d / name
    if dst.exists():
        print(f"kept     {dst}")
        continue
    txt = (TEMPLATES / name).read_text()
    txt = txt.replace("example.com", domain).replace("{{domain}}", domain)
    dst.write_text(txt)
    print(f"created  {dst}")

cit = d / "citations.csv"
if not cit.exists():
    cit.write_text("date,engine,question_id,kind,url,domain,is_own,title\n")
    print(f"created  {cit}")
