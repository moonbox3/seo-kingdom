#!/usr/bin/env python3
"""Turn subagent answers ({"question_id": ...} JSON lines) into engine records in claude-code.jsonl.

  python3 collect_agent_answers.py --site example.com --sample 1 --model <id> REPLY [...]
  python3 collect_agent_answers.py --site example.com --sample 1 --model <id> --fill-missing "<why>"

Each REPLY is a file holding one subagent's reply verbatim (its JSON lines), or a subagent
transcript .jsonl; from a transcript it takes the LAST text block that contains question_id
lines, so tool output such as search results can't be mistaken for an answer.
Records match the API engines' schema (id, engine, method, model, question_id, kind, question,
sample, ts, answer, citations, sources, error) and merge into
runs/<today>/visibility/<engine>.jsonl, one per question x sample; a re-collected answer replaces
the old one. --fill-missing writes an error record for every tracked question that still has no
answer for that sample. Prints counts only.
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import die, parse_questions, run_dir, site_dir  # noqa: E402


def strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from strings(v)


def answer_lines(text: str) -> list[dict]:
    out = []
    for ln in text.splitlines():
        ln = ln.strip()
        if ln.startswith("{") and '"question_id"' in ln:
            try:
                obj = json.loads(ln)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict) and "question_id" in obj:
                out.append(obj)
    return out


def answers_from(path: Path) -> list[dict]:
    text = path.read_text(errors="replace")
    direct = answer_lines(text)  # a reply saved verbatim
    if direct:
        return direct
    last = None  # otherwise a transcript: the last text block with answer lines
    for line in text.splitlines():
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        for s in strings(obj):
            if '"question_id"' in s:
                last = s
    return answer_lines(last or "")


def urls(cites) -> list[dict]:
    out = []
    for c in cites if isinstance(cites, list) else []:
        url = c.get("url", "") if isinstance(c, dict) else str(c)
        if url.strip():
            out.append({"url": url.strip(), "title": c.get("title", "") if isinstance(c, dict) else ""})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", required=True)
    ap.add_argument("--sample", type=int, required=True, help="which sample these replies are (1, 2, ...)")
    ap.add_argument("--engine", default="claude-code")
    ap.add_argument("--method", default="subagent+WebSearch")
    ap.add_argument("--model", default="")
    ap.add_argument("--fill-missing", metavar="WHY",
                    help="write an error record for each question with no answer for this sample")
    ap.add_argument("replies", nargs="*")
    a = ap.parse_args()
    if not a.replies and not a.fill_missing:
        die("give reply files, or --fill-missing")

    qs = {q["id"]: q for q in parse_questions(site_dir(a.site) / "questions.md")}
    out = run_dir(a.site) / "visibility" / f"{a.engine}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    existing = {}
    if out.exists():
        for ln in out.read_text().splitlines():
            if ln.strip():
                r = json.loads(ln)
                existing[(r["question_id"], r.get("sample", 1))] = r
    ts = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

    def record(qid, **fields):
        return {"id": f"{a.engine}:{qid}:{a.sample}", "engine": a.engine, "method": a.method,
                "model": a.model, "question_id": qid, "kind": qs[qid]["kind"],
                "question": qs[qid]["question"], "sample": a.sample, "ts": ts, **fields}

    for t in a.replies:
        got = answers_from(Path(t))
        print(f"{Path(t).name}: {len(got)} answers")
        for g in got:
            qid = g.get("question_id")
            if qid not in qs:
                print(f"  skip unknown id {qid}")
                continue
            answer = str(g.get("answer") or "").strip()
            rec = record(qid, answer=answer, citations=urls(g.get("citations")), sources=[])
            if not answer:
                rec["error"] = "empty answer"
            existing[(qid, a.sample)] = rec
    missing = sorted(q for q in qs if (q, a.sample) not in existing)
    if a.fill_missing:
        for qid in missing:
            existing[(qid, a.sample)] = record(qid, answer="", citations=[], sources=[], error=a.fill_missing)
        print(f"  {len(missing)} error records written")
        missing = []

    out.write_text("".join(json.dumps(existing[k]) + "\n" for k in sorted(existing, key=lambda k: (k[1], k[0]))))
    have = sum(1 for (_, s) in existing if s == a.sample)
    print(f"{out}: sample {a.sample}: {have}/{len(qs)} questions" + (f"; missing {missing}" if missing else ""))


if __name__ == "__main__":
    main()
