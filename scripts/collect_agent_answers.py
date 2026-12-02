#!/usr/bin/env python3
"""Pull {"question_id": ...} JSON lines out of subagent transcripts into an engine .jsonl.

  python3 collect_agent_answers.py --site example.com --engine claude-code --model <id> TRANSCRIPT [...]

Takes the LAST text block in each transcript that contains question_id lines, so tool
output such as search results can't be mistaken for an answer. Prints counts only.
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import parse_questions, run_dir, site_dir  # noqa: E402


def strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from strings(v)


def answers_from(path: Path) -> list[dict]:
    last = None
    for line in path.read_text(errors="replace").splitlines():
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        for s in strings(obj):
            if '"question_id"' in s:
                last = s
    out = []
    for ln in (last or "").splitlines():
        ln = ln.strip()
        if ln.startswith("{") and '"question_id"' in ln:
            try:
                out.append(json.loads(ln))
            except json.JSONDecodeError:
                pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--engine", default="claude-code")
    ap.add_argument("--method", default="subagent+WebSearch")
    ap.add_argument("--model", default="")
    ap.add_argument("transcripts", nargs="+")
    a = ap.parse_args()

    qs = {q["id"]: q for q in parse_questions(site_dir(a.site) / "questions.md")}
    out = run_dir(a.site) / "visibility" / f"{a.engine}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    existing = {}
    if out.exists():
        for ln in out.read_text().splitlines():
            if ln.strip():
                r = json.loads(ln)
                existing[r["question_id"]] = r
    ts = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    for t in a.transcripts:
        got = answers_from(Path(t))
        print(f"{Path(t).name}: {len(got)} answers")
        for g in got:
            qid = g.get("question_id")
            if qid not in qs:
                print(f"  skip unknown id {qid}")
                continue
            existing[qid] = {"id": f"{a.engine}:{qid}:1", "engine": a.engine, "method": a.method,
                             "model": a.model, "question_id": qid, "kind": qs[qid]["kind"],
                             "question": qs[qid]["question"], "sample": 1, "ts": ts,
                             "answer": g.get("answer", ""), "citations": g.get("citations", [])}
    out.write_text("".join(json.dumps(existing[k]) + "\n" for k in sorted(existing)))
    missing = sorted(set(qs) - set(existing))
    print(f"{out}: {len(existing)}/{len(qs)} questions" + (f"; missing {missing}" if missing else ""))


if __name__ == "__main__":
    main()
