"""Shared helpers for seo-kingdom scripts (stdlib only)."""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

# Code (scripts, templates) lives in the plugin folder; per-site data lives in a separate data dir.
CODE_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = CODE_ROOT / "templates"
DATA_HOME = Path(os.environ.get("SEO_KINGDOM_HOME") or Path.home() / ".seo-kingdom").expanduser()
SITES = DATA_HOME / "sites"
CONFIG_DIR = Path(os.environ.get("SEO_KINGDOM_CONFIG", Path.home() / ".config" / "seo-kingdom")).expanduser()


def _load_env_file(path: Path) -> None:
    """KEY=value lines; real environment variables win. Values are never printed."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.removeprefix("export ").split("=", 1)
        k, v = k.strip(), v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
            v = v[1:-1]
        if k and k not in os.environ:
            os.environ[k] = v


_load_env_file(CONFIG_DIR / ".env")


def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


def today() -> str:
    return dt.date.today().isoformat()


def site_dir(domain: str) -> Path:
    d = SITES / domain
    if not d.is_dir():
        die(f"no site folder at {d} - run new_site.py --site {domain} first")
    return d


def load_site(domain: str) -> dict:
    p = site_dir(domain) / "site.json"
    if not p.exists():
        die(f"missing {p}")
    cfg = json.loads(p.read_text(encoding="utf-8"))
    cfg.setdefault("domain", domain)
    cfg.setdefault("brand_names", [])
    cfg.setdefault("competitors", [])
    return cfg


def run_dir(domain: str, date: str | None = None) -> Path:
    d = site_dir(domain) / "runs" / (date or today())
    d.mkdir(parents=True, exist_ok=True)
    return d


def latest_subdir(parent: Path) -> Path | None:
    if not parent.is_dir():
        return None
    dirs = sorted(p for p in parent.iterdir() if p.is_dir() and re.match(r"\d{4}-\d{2}-\d{2}$", p.name))
    return dirs[-1] if dirs else None


def host_of(url: str) -> str:
    h = urlparse(url if "://" in url else "https://" + url).hostname or ""
    return h.lower().removeprefix("www.")


def apple_app_id(url: str) -> str | None:
    """Match the same Apple listing across storefronts and renamed slugs."""
    if not isinstance(url, str):
        return None
    try:
        parsed = urlparse(url)
    except ValueError:
        return None
    if parsed.hostname == "apps.apple.com":
        match = re.fullmatch(r"/(?:[a-zA-Z]{2}/)?app/(?:[^/]+/)?id([0-9]+)/?", parsed.path)
        if match:
            return match[1]
    return None


def host_matches(url: str, domain: str) -> bool:
    h, d = host_of(url), host_of(domain)
    return bool(h) and (h == d or h.endswith("." + d))


# ---------- CSV ----------

_ALIASES = {
    "top queries": "query", "queries": "query", "query": "query",
    "top pages": "page", "pages": "page", "page": "page", "url": "page",
    "clicks": "clicks", "impressions": "impressions", "ctr": "ctr",
    "position": "position", "avg. position": "position", "average position": "position",
}


def _num(v: str) -> float:
    v = (v or "").strip().replace(",", "")
    if v.endswith("%"):
        return float(v[:-1] or 0) / 100.0
    try:
        return float(v)
    except ValueError:
        return 0.0


def read_metrics_csv(path: Path) -> list[dict]:
    """Read a GSC CSV from the API puller or the Search Console UI export; normalise columns."""
    if not path.exists():
        return []
    rows = []
    with path.open(newline="", encoding="utf-8-sig") as f:
        for raw in csv.DictReader(f):
            r = {}
            for k, v in raw.items():
                key = _ALIASES.get((k or "").strip().lower())
                if key:
                    r[key] = v
            for k in ("clicks", "impressions", "ctr", "position"):
                r[k] = _num(r.get(k, "0"))
            if r["impressions"] and not r["ctr"]:
                r["ctr"] = r["clicks"] / r["impressions"]
            rows.append(r)
    return rows


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


# ---------- questions ----------

_Q_LINE = re.compile(r"^\s*[-*]\s*\[([A-Za-z0-9_-]+)\]\s*(.+?)\s*$")


def parse_questions(path: Path) -> list[dict]:
    """Lines like `- [b01] question` under `## Buyer questions` / `## Branded prompts`."""
    qs, kind = [], "buyer"
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            low = line.lower()
            kind = "branded" if "brand" in low else "buyer" if "buyer" in low else kind
            continue
        m = _Q_LINE.match(line)
        if m:
            qs.append({"id": m.group(1), "question": m.group(2), "kind": kind})
    ids = [q["id"] for q in qs]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        die(f"duplicate question ids in {path}: {sorted(dupes)}")
    return qs


def md_table(rows: list[dict], cols: list[str], fmt: dict | None = None) -> str:
    if not rows:
        return "_none_\n"
    fmt = fmt or {}
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        cells = []
        for c in cols:
            v = r.get(c, "")
            v = fmt[c](v) if c in fmt and v != "" else v
            cells.append(str(v).replace("|", "\\|"))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out) + "\n"


pct = lambda v: f"{v * 100:.1f}%"  # noqa: E731
pos = lambda v: f"{v:.1f}"  # noqa: E731
intf = lambda v: f"{int(v):,}"  # noqa: E731
