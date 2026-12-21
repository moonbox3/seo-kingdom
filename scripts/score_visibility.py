#!/usr/bin/env python3
"""Score AI answers as recommended / cited / named / missing, diff vs last run, log citations.

  python3 score_visibility.py --site example.com [--date YYYY-MM-DD]

Reads every runs/<date>/visibility/*.jsonl (any engine). Optional judgments file
runs/<date>/visibility/judgments.csv  (columns: id,recommended,fact_errors) holds the
agent's call on "recommended" and on wrong facts in branded answers. Rows still waiting
for a judgment are listed in summary.md.
Writes scored.csv + summary.md, and refreshes $SEO_KINGDOM_HOME/sites/<d>/citations.csv for that date.
"""
import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import apple_app_id, die, host_matches, host_of, load_site, md_table, site_dir, today, write_csv  # noqa: E402

RANK = {"missing": 0, "named": 1, "cited": 2, "recommended": 3}
REQUIRED = {"id", "engine", "question_id", "question", "answer", "citations"}


def name_re(names):
    names = [n for n in names if n.strip()]
    if not names:
        return re.compile(r"(?!x)x")
    return re.compile(r"(?<![\w-])(" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + r")(?![\w-])", re.I)


def load_records(vdir: Path) -> list[dict]:
    recs = []
    for f in sorted(vdir.glob("*.jsonl")):
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError as e:
                die(f"{f}:{n}: bad JSON ({e})")
            missing = REQUIRED - r.keys()
            if missing:
                die(f"{f}:{n}: missing fields {sorted(missing)}")
            r.setdefault("kind", "buyer")
            r["citations"] = [c if isinstance(c, dict) else {"url": c, "title": ""} for c in r["citations"]]
            recs.append(r)
    return recs


def best_by_q(rows):
    best = {}
    for r in rows:
        k = (r["engine"], r["question_id"])
        if k not in best or RANK[r["status"]] > RANK[best[k]]:
            best[k] = r["status"]
    return best


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", required=True)
    ap.add_argument("--date", default=today())
    a = ap.parse_args()

    cfg = load_site(a.site)
    sd = site_dir(a.site)
    vdir = sd / "runs" / a.date / "visibility"
    recs = load_records(vdir) if vdir.is_dir() else []
    if not recs:
        die(f"no *.jsonl results in {vdir}")

    owned = [u.lower() for u in cfg.get("owned_urls", []) if u]
    aso = cfg.get("aso", {})
    app_id = None
    if isinstance(aso, dict) and aso.get("enabled") is True:
        app_id = apple_app_id(aso.get("listing_url", ""))

    def is_own(url: str) -> bool:
        # the site itself, or another property you control (App Store listing, GitHub repo, ...)
        return (host_matches(url, cfg["domain"])
                or (app_id is not None and apple_app_id(url) == app_id)
                or any(o in url.lower() for o in owned))

    brand = name_re(cfg["brand_names"])
    comps = {c: name_re([c]) for c in cfg["competitors"]}
    judg = {}
    jf = vdir / "judgments.csv"
    if jf.exists():
        with jf.open(newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                judg[row["id"]] = row

    scored, pending = [], []
    for r in recs:
        ans = r.get("answer") or ""
        m = brand.search(ans)
        named = bool(m)
        cited = any(is_own(c["url"]) for c in r["citations"])
        consulted = any(is_own(u) for u in r.get("sources", []))
        mentions = {c: rx.search(ans).start() for c, rx in comps.items() if rx.search(ans)}
        first = min(mentions.items(), key=lambda kv: kv[1])[0] if mentions else ""
        if named and (not mentions or m.start() < min(mentions.values())):
            first = "BRAND"
        j = judg.get(r["id"], {})
        rec_flag = (j.get("recommended") or "").strip().lower() in ("y", "yes", "true", "1")
        status = "recommended" if rec_flag else "cited" if cited else "named" if named else "missing"
        if r.get("error"):
            status = "missing"
        if (named or cited) and not j and not r.get("error"):
            pending.append(r["id"])
        scored.append({"id": r["id"], "engine": r["engine"], "method": r.get("method", ""),
                       "model": r.get("model", ""), "question_id": r["question_id"], "kind": r["kind"],
                       "sample": r.get("sample", 1), "status": status, "named": named, "cited": cited,
                       "consulted_own": consulted, "first_mentioned": first,
                       "competitors": ";".join(sorted(mentions)), "n_citations": len(r["citations"]),
                       "fact_errors": j.get("fact_errors", ""), "error": r.get("error", ""),
                       "question": r["question"]})
    fields = list(scored[0].keys())
    write_csv(vdir / "scored.csv", scored, fields)

    # citations log: replace this date's rows, then append
    cit = sd / "citations.csv"
    cfields = ["date", "engine", "question_id", "kind", "url", "domain", "is_own", "title"]
    old = []
    if cit.exists():
        with cit.open(newline="", encoding="utf-8-sig", errors="replace") as f:  # older files may be cp1252
            old = [row for row in csv.DictReader(f) if row.get("date") != a.date]
    new = [{"date": a.date, "engine": r["engine"], "question_id": r["question_id"], "kind": r["kind"],
            "url": c["url"], "domain": host_of(c["url"]), "is_own": is_own(c["url"]),
            "title": c.get("title", "")} for r in recs for c in r["citations"]]
    write_csv(cit, old + new, cfields)

    # previous run for diff
    prev_best, prev_date = {}, None
    for d in sorted((sd / "runs").iterdir(), reverse=True):
        if d.name < a.date and (d / "visibility" / "scored.csv").exists():
            with (d / "visibility" / "scored.csv").open(newline="", encoding="utf-8-sig", errors="replace") as f:
                prev_best = best_by_q(list(csv.DictReader(f)))
            prev_date = d.name
            break

    best = best_by_q(scored)
    engines = sorted({r["engine"] for r in scored})
    buyer_ids = sorted({r["question_id"] for r in scored if r["kind"] == "buyer"})
    qtext = {r["question_id"]: r["question"] for r in scored}

    per_q = Counter((r["engine"], r["question_id"]) for r in scored)  # answers (samples) per question

    summary_rows = []
    for e in engines:
        asked = [q for q in buyer_ids if (e, q) in best]  # only questions this engine actually ran
        c = Counter(best[(e, q)] for q in asked)
        n = sorted({per_q[(e, q)] for q in asked}) or [0]
        summary_rows.append({"engine": e, **{k: c.get(k, 0) for k in RANK}, "total": len(asked),
                             "samples": str(n[0]) if len(n) == 1 else f"{n[0]}-{n[-1]}",
                             "visible": f"{(len(asked) - c.get('missing', 0)) / max(1, len(asked)):.0%}"})
    mixed = len({s["samples"] for s in summary_rows}) > 1

    grid = []
    for q in sorted({r["question_id"] for r in scored}):
        row = {"id": q, "question": qtext[q][:70]}
        for e in engines:
            now = best.get((e, q), "-")
            was = prev_best.get((e, q))
            arrow = "" if now == "-" or not was or was == now else (" ↑" if RANK.get(now, 0) > RANK.get(was, 0) else " ↓")
            row[e] = now + arrow
        grid.append(row)

    changes = [{"engine": e, "id": q, "was": prev_best[(e, q)], "now": best[(e, q)]}
               for (e, q) in best if (e, q) in prev_best and prev_best[(e, q)] != best[(e, q)]]

    third = Counter(host_of(c["url"]) for r in recs if r["kind"] == "buyer" for c in r["citations"]
                    if not is_own(c["url"]))
    missing_q = {q for (e, q), s in best.items() if s == "missing"}
    third_missing = Counter(host_of(c["url"]) for r in recs if r["question_id"] in missing_q
                            for c in r["citations"] if not is_own(c["url"]))
    sov = Counter()
    for r in scored:
        if r["kind"] == "buyer":
            if r["named"]:
                sov["(you)"] += 1
            for c in filter(None, r["competitors"].split(";")):
                sov[c] += 1
    facts = [r for r in scored if r["fact_errors"]]
    errors = [r for r in scored if r["error"]]

    md = [f"# AI visibility — {cfg['domain']} — {a.date}\n",
          f"Engines: {', '.join(engines)}. Previous run: {prev_date or 'none'}.\n",
          "## Buyer questions, best status per engine\n",
          "`samples` = answers per question; each question's best answer counts, so more samples "
          "can only raise the rate.\n",
          md_table(summary_rows, ["engine", "recommended", "cited", "named", "missing", "total", "samples", "visible"]),
          *(["⚠ Engines ran different sample counts; their rates aren't directly comparable.\n"] if mixed else []),
          "## Per question (↑/↓ vs previous run)\n", md_table(grid, ["id", "question", *engines]),
          "## Changes since last run\n", md_table(changes, ["engine", "id", "was", "now"]),
          "## Share of voice (buyer answers that mention each)\n",
          md_table([{"name": k, "answers": v} for k, v in sov.most_common()], ["name", "answers"]),
          "## Third-party domains the AIs cite (all buyer questions)\n",
          md_table([{"domain": d, "citations": n} for d, n in third.most_common(20)], ["domain", "citations"]),
          "## …cited on questions where you're MISSING (off-site targets)\n",
          md_table([{"domain": d, "citations": n} for d, n in third_missing.most_common(15)], ["domain", "citations"]),
          "## Wrong facts flagged\n",
          md_table(facts, ["id", "question", "fact_errors"]) if facts else "_none flagged_\n"]
    if pending:
        md += ["## ⚠ Waiting for a judgment\n",
               f"{len(pending)} answers name or cite you but haven't been judged for `recommended` "
               f"(or, for branded prompts, checked for wrong facts). Add rows to `{jf}` and re-run.\n",
               "\n".join(f"- {i}" for i in pending) + "\n"]
    if errors:
        md += ["## Errors\n", md_table(errors, ["id", "error"])]
    (vdir / "summary.md").write_text("\n".join(md), encoding="utf-8")
    print(vdir / "summary.md")
    for s in summary_rows:
        print(f"  {s['engine']}: rec={s['recommended']} cited={s['cited']} named={s['named']} "
              f"missing={s['missing']} / {s['total']}  samples={s['samples']} visible={s['visible']}")
    if mixed:
        print("  warning: engines ran different sample counts; rates aren't directly comparable")
    if pending:
        print(f"  {len(pending)} answers waiting for a judgment -> {jf}")


if __name__ == "__main__":
    main()
