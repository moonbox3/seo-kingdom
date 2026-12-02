# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic"]
# ///
"""Ask each tracked question through the Claude API (Messages API) with web search.

  uv run anthropic_visibility.py --site example.com [--samples 2] [--only b01,b02]

The model never sees profile.md, only the question, so the brand gets no help.
Output: $SEO_KINGDOM_HOME/sites/<d>/runs/<date>/visibility/anthropic-api.jsonl (one record per question x sample).
Env: ANTHROPIC_API_KEY (required), SEO_ANTHROPIC_MODEL (default claude-opus-5-5),
     SEO_ANTHROPIC_EFFORT (effort level: low / medium / high / xhigh / max; default medium).
Server-side refusal fallback (fallbacks="default") is on; pass --no-fallback to turn it off.
"""
import argparse
import datetime as dt
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import die, load_site, parse_questions, run_dir, site_dir  # noqa: E402

FALLBACK_BETA = "server-side-fallback-2026-07-01"
MAX_CONTINUATIONS = 5  # pause_turn resumes per question


def _get(obj, name, default=None):
    """Attribute or dict access, so parsing works on SDK models and plain dicts alike."""
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def parse(contents: list) -> tuple[str, list, list, list]:
    """Return (answer, citations, sources, search_errors) from the content blocks of every turn.

    citations: URLs the answer text cites (text block `citations`).
    sources:   URLs the web search returned (consulted, not necessarily cited).
    """
    text, cites, sources, search_errors = [], [], [], []
    for block in contents:
        btype = _get(block, "type")
        if btype == "text":
            text.append(_get(block, "text") or "")
            for c in _get(block, "citations") or []:
                url = _get(c, "url")
                if url:
                    cites.append({"url": url, "title": _get(c, "title") or ""})
        elif btype == "web_search_tool_result":
            content = _get(block, "content")
            if isinstance(content, list):
                for r in content:
                    if _get(r, "type") == "web_search_result" and _get(r, "url"):
                        sources.append(_get(r, "url"))
            else:  # error object, delivered with HTTP 200
                search_errors.append(_get(content, "error_code") or "unknown")
    seen, uniq = set(), []
    for c in cites:
        if c["url"] not in seen:
            seen.add(c["url"])
            uniq.append(c)
    return "".join(text).strip(), uniq, sorted(set(sources)), search_errors


def ask(create, question: str, model: str, max_uses: int | None, fallback: bool, effort: str = "medium"):
    """Run one question, resuming pause_turn. Returns (final_response, all_content_blocks)."""
    tool = {"type": "web_search_20260209", "name": "web_search"}
    if max_uses:
        tool["max_uses"] = max_uses
    kwargs = {"model": model, "max_tokens": 16000, "output_config": {"effort": effort}, "tools": [tool]}
    if fallback:
        kwargs.update(betas=[FALLBACK_BETA], fallbacks="default")
    messages = [{"role": "user", "content": question}]
    blocks = []
    for _ in range(MAX_CONTINUATIONS + 1):
        resp = create(messages=messages, **kwargs)
        blocks.extend(resp.content)
        if resp.stop_reason != "pause_turn":
            return resp, blocks
        messages = [{"role": "user", "content": question}, {"role": "assistant", "content": list(blocks)}]
    return resp, blocks  # still paused after the cap; caller records it


def build_record(rec: dict, resp, blocks: list, model: str) -> dict:
    answer, cites, sources, search_errors = parse(blocks)
    rec["model"] = _get(resp, "model") or model
    rec["stop_reason"] = _get(resp, "stop_reason")
    if any(_get(b, "type") == "fallback" for b in blocks) or any(
            _get(i, "type") == "fallback_message" for i in (_get(_get(resp, "usage"), "iterations") or [])):
        rec["fallback"] = True
    if search_errors:
        rec["search_errors"] = search_errors
    if rec["stop_reason"] == "refusal":
        sd = _get(resp, "stop_details")
        cat = _get(sd, "category") if sd else None
        rec.update(answer="", citations=[], sources=sources, error=f"refusal (category: {cat or 'none'})")
        return rec
    rec["answer"], rec["citations"], rec["sources"] = answer, cites, sources
    if rec["stop_reason"] == "pause_turn":
        rec["error"] = f"still paused after {MAX_CONTINUATIONS} continuations"
    elif not answer and search_errors:
        rec["error"] = "web search failed: " + ", ".join(search_errors)
    return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", required=True)
    ap.add_argument("--samples", type=int, default=1, help="answers vary; 2-3 samples give a steadier rate")
    ap.add_argument("--only", help="comma-separated question ids")
    ap.add_argument("--model", default=os.environ.get("SEO_ANTHROPIC_MODEL", "claude-opus-5-5"))
    ap.add_argument("--effort", default=os.environ.get("SEO_ANTHROPIC_EFFORT") or "medium",
                    help="effort level sent as output_config.effort (low, medium, high, xhigh, max); default medium")
    ap.add_argument("--max-searches", type=int, default=None, help="cap web searches per question (max_uses)")
    ap.add_argument("--no-fallback", action="store_true", help="don't send the server-side refusal fallback")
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
    print(f"{len(qs)} questions x {a.samples} samples = {len(jobs)} calls, model={a.model}, effort={a.effort}")
    if a.dry_run:
        return
    key = os.environ.get("ANTHROPIC_API_KEY") or die("ANTHROPIC_API_KEY is not set")

    import anthropic

    client = anthropic.Anthropic(api_key=key, max_retries=3, timeout=600.0)
    create = client.messages.create if a.no_fallback else client.beta.messages.create
    fatal = []  # auth / permission errors: every call will fail the same way

    def run(job):
        q, s = job
        rec = {"id": f"anthropic-api:{q['id']}:{s}", "engine": "anthropic-api", "method": "api+web_search",
               "model": a.model, "question_id": q["id"], "kind": q["kind"], "question": q["question"],
               "sample": s, "effort": a.effort, "ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
        try:
            if fatal:
                raise RuntimeError(fatal[0])
            resp, blocks = ask(create, q["question"], a.model, a.max_searches, not a.no_fallback, a.effort)
            build_record(rec, resp, blocks, a.model)
        except anthropic.AuthenticationError as e:
            msg = f"authentication failed (401): check ANTHROPIC_API_KEY - {e.message}"
            fatal.append(msg)
            rec.update(answer="", citations=[], sources=[], error=msg)
        except anthropic.PermissionDeniedError as e:
            msg = f"permission denied (403): {e.message}"
            fatal.append(msg)
            rec.update(answer="", citations=[], sources=[], error=msg)
        except anthropic.NotFoundError as e:
            rec.update(answer="", citations=[], sources=[], error=f"not found (404, model {a.model}?): {e.message}")
        except anthropic.BadRequestError as e:
            rec.update(answer="", citations=[], sources=[], error=f"bad request (400): {e.message}")
        except anthropic.RateLimitError as e:
            rec.update(answer="", citations=[], sources=[], error=f"rate limited (429): {e.message}")
        except anthropic.APIStatusError as e:
            rec.update(answer="", citations=[], sources=[], error=f"HTTP {e.status_code}: {e.message}")
        except anthropic.APIConnectionError as e:
            rec.update(answer="", citations=[], sources=[], error=f"connection error: {e}")
        except Exception as e:
            rec.update(answer="", citations=[], sources=[], error=str(e))
        print(f"  {rec['id']}: {'ERROR ' + rec['error'][:80] if rec.get('error') else str(len(rec['citations'])) + ' citations'}")
        return rec

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        recs = list(ex.map(run, jobs))
    out = run_dir(a.site) / "visibility" / "anthropic-api.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(r) + "\n" for r in recs))
    errs = sum(1 for r in recs if r.get("error"))
    print(out, f"({errs} errors)" if errs else "")
    if fatal:
        print(f"error: {fatal[0]}", file=sys.stderr)
    if errs == len(recs):
        sys.exit(2)


if __name__ == "__main__":
    main()
