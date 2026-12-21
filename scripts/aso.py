#!/usr/bin/env python3
"""Audit local iOS metadata and compare sourced weekly store observations."""
import argparse
import datetime as dt
import json
import re
from collections import defaultdict
from unicodedata import normalize
from urllib.parse import urlparse

from _common import apple_app_id, die, load_site, run_dir, site_dir, today


def audit(metadata):
    lines = []
    for field in ("name", "subtitle", "keywords"):
        value = metadata.get(field)
        if value is None:
            lines.append(f"- {field}: unavailable")
            continue
        if not isinstance(value, str):
            raise ValueError(f"{field} must be text or null")
        if field == "keywords":
            size, limit, unit = len(value.encode("utf-8")), 100, "bytes"
        else:
            size, limit, unit = len(value), 30, "characters"
        flag = " OVER LIMIT" if size > limit else ""
        lines.append(f"- {field}: {size}/{limit} {unit}{flag}")
    keywords = metadata.get("keywords")
    if keywords:
        visible = " ".join(metadata.get(k) or "" for k in ("name", "subtitle"))
        seen = set(re.findall(r"\w+", normalize("NFC", visible).casefold()))
        for item in keywords.split(","):
            word = normalize("NFC", item.strip()).casefold()
            if not word:
                lines.append("- Empty keyword entry")
            elif word in seen:
                lines.append(f"- Review repeated term: {word}")
            seen.add(word)
    return lines


def valid_value(field, label, number):
    if field == "ranks":
        return type(number) is int and number > 0
    if label == "conversion_pct":
        return type(number) in (int, float) and 0 <= number <= 100
    return label in ("impressions", "downloads", "paying_users") and type(number) is int and number >= 0


def report(records, as_of):
    groups = defaultdict(dict)
    for row in records:
        if not isinstance(row, dict):
            raise ValueError("expected an object per snapshot")
        key = (row["storefront"], row["locale"])
        if not all(isinstance(k, str) and k.strip() for k in key):
            raise ValueError("missing storefront or locale")
        end = dt.date.fromisoformat(row["end"])
        if end > as_of or end in groups[key]:
            raise ValueError(f"future or duplicate snapshot: {key} {end}")
        groups[key][end] = row

    lines = ["# App Store review"]
    for (store, locale), history in sorted(groups.items()):
        lines += ["", f"## {store} / {locale}"]
        dates = sorted(history, reverse=True)
        metadata_date = next((d for d in dates if any(
            history[d].get(k) is not None for k in ("name", "subtitle", "keywords")
        )), None)
        if metadata_date:
            lines.append(f"Metadata observed {metadata_date}")
            lines.extend(audit(history[metadata_date]))
        else:
            lines.append("- Metadata unavailable")
        for field in ("metrics", "ranks"):
            end = next((d for d in dates if history[d].get(field)), None)
            if end is None:
                lines.append(f"- {field}: unavailable")
                continue
            current = history[end]
            previous = history.get(end - dt.timedelta(days=7), {})
            values = current[field]
            if (as_of - end).days >= 7:
                lines.append(f"- Stale {field}. Refresh before drawing conclusions.")
            source = current[field + "_source"]
            if not isinstance(source, str) or not source.strip() or not isinstance(values, dict):
                raise ValueError(f"expected {field} object and source")
            lines.append(f"- {field} for week ending {end} ({source})")
            baseline = {}
            if previous.get(field + "_source") == source:
                baseline = previous.get(field) or {}
            for label, value in values.items():
                old = baseline.get(label)
                if not valid_value(field, label, value) or (
                    old is not None and not valid_value(field, label, old)
                ):
                    raise ValueError(f"invalid {field} value for {label}")
                suffix = "%" if label == "conversion_pct" else ""
                before = f"{old}{suffix} → " if old is not None else ""
                note = "" if before else " (no comparable prior week)"
                lines.append(f"  - {label}: {before}{value}{suffix}{note}")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", required=True)
    site = parser.parse_args().site
    config = load_site(site).get("aso", {})
    if not isinstance(config, dict) or config.get("enabled") is not True:
        print("ASO disabled")
        return
    url = config.get("listing_url", "")
    app_id = apple_app_id(url)
    if not app_id or urlparse(url).scheme != "https":
        die("set aso.listing_url to the HTTPS apps.apple.com listing")
    path = site_dir(site) / "data" / "aso" / app_id / "snapshots.json"
    if not path.exists():
        die(f"no snapshots yet: {path} (see the aso skill)")
    try:
        rows = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(rows, list) or not rows:
            raise ValueError("expected a nonempty array of snapshots")
        date = today()
        body = report(rows, dt.date.fromisoformat(date))
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        die(f"{path}: {exc}")
    dest = run_dir(site, date) / "aso.md"
    dest.write_text(f"{body}\nListing: {url}\n", encoding="utf-8")
    print(dest)


if __name__ == "__main__":
    main()
