#!/usr/bin/env python3
"""Ask each tracked question through the OpenAI Responses API with web search.

  OPENAI_API_KEY=... python3 openai_visibility.py --site example.com [--samples 2] [--only b01,b02]

The model never sees profile.md, only the question, so the brand gets no help.
Output: $SEO_KINGDOM_HOME/sites/<d>/runs/<date>/visibility/openai-api.jsonl (one record per question x sample).
Env: OPENAI_API_KEY (required), SEO_OPENAI_MODEL (default gpt-5; set it to the current ChatGPT model),
     SEO_OPENAI_REASONING (reasoning effort, e.g. low / medium / high; unset = the model's default).
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import die, load_site, parse_questions, run_dir, site_dir  # noqa: E402

API = "https://api.openai.com/v1/responses"


def call(body: dict, key: str, tries=4) -> dict:
    data = json.dumps(body).encode()
    for i in range(tries):
        req = urllib.request.Request(API, data=data, method="POST", headers={
            "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:500]
            if e.code in (429, 500, 502, 503, 504) and i < tries - 1:
                time.sleep(2 ** i * 3)
                continue
            raise RuntimeError(f"HTTP {e.code}: {msg}") from None
        except (urllib.error.URLError, TimeoutError) as e:
            if i < tries - 1:
                time.sleep(2 ** i * 3)
                continue
            raise RuntimeError(str(e)) from None


def parse(resp: dict) -> tuple[str, list, list]:
    text, cites, sources = [], [], []
    for item in resp.get("output", []):
        if item.get("type") == "message":
            for c in item.get("content", []):
                if c.get("type") == "output_text":
                    text.append(c.get("text", ""))
                    for an in c.get("annotations", []):
                        if an.get("type") == "url_citation" and an.get("url"):
                            cites.append({"url": an["url"], "title": an.get("title", "")})
        elif item.get("type") == "web_search_call":
            for s in (item.get("action") or {}).get("sources", []) or []:
                if s.get("url"):
                    sources.append(s["url"])
    seen, uniq = set(), []
    for c in cites:
        if c["url"] not in seen:
            seen.add(c["url"])
            uniq.append(c)
    return "\n".join(text).strip(), uniq, sorted(set(sources))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", required=True)
    ap.add_argument("--samples", type=int, default=1, help="answers vary; 2-3 samples give a steadier rate")
    ap.add_argument("--only", help="comma-separated question ids")
    ap.add_argument("--model", default=os.environ.get("SEO_OPENAI_MODEL", "gpt-5"))
    ap.add_argument("--reasoning", default=os.environ.get("SEO_OPENAI_REASONING") or None,
                    help="reasoning effort sent as reasoning.effort (e.g. low, medium, high); default: the model's own")
    ap.add_argument("--force-search", action="store_true", help="require a web search on every question")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    load_site(a.site)
    qs = parse_questions(site_dir(a.site) / "questions.md")
    if a.only:
        keep = set(a.only.split(","))
        qs = [q for q in qs if q["id"] in keep]
    if not qs:
        die("no questions found (format: '- [b01] question' under '## Buyer questions')")
    jobs = [(q, s) for q in qs for s in range(1, a.samples + 1)]
    print(f"{len(qs)} questions x {a.samples} samples = {len(jobs)} calls, model={a.model}, reasoning={a.reasoning or 'model default'}")
    if a.dry_run:
        return
    key = os.environ.get("OPENAI_API_KEY") or die("OPENAI_API_KEY is not set")

    include_sources = True

    def run(job):
        nonlocal include_sources
        q, s = job
        body = {"model": a.model, "input": q["question"], "tools": [{"type": "web_search"}]}
        if a.reasoning:
            body["reasoning"] = {"effort": a.reasoning}
        if a.force_search:
            body["tool_choice"] = "required"
        if include_sources:
            body["include"] = ["web_search_call.action.sources"]
        rec = {"id": f"openai-api:{q['id']}:{s}", "engine": "openai-api", "method": "api+web_search",
               "model": a.model, "question_id": q["id"], "kind": q["kind"], "question": q["question"],
               "sample": s, "reasoning": a.reasoning or "default", "ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
        try:
            try:
                resp = call(body, key)
            except RuntimeError as e:
                if "include" in body and "include" in str(e):
                    include_sources = False
                    body.pop("include")
                    resp = call(body, key)
                else:
                    raise
            rec["answer"], rec["citations"], rec["sources"] = parse(resp)
            rec["model"] = resp.get("model", a.model)
        except Exception as e:
            rec.update(answer="", citations=[], sources=[], error=str(e))
        print(f"  {rec['id']}: {'ERROR ' + rec['error'][:80] if rec.get('error') else str(len(rec['citations'])) + ' citations'}")
        return rec

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        recs = list(ex.map(run, jobs))
    out = run_dir(a.site) / "visibility" / "openai-api.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(r) + "\n" for r in recs))
    errs = sum(1 for r in recs if r.get("error"))
    print(out, f"({errs} errors)" if errs else "")
    if errs == len(recs):
        sys.exit(2)


if __name__ == "__main__":
    main()
