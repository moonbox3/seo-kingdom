"""Offline regression tests for scripts/score_visibility.py."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "score_visibility.py"


def _rec(rid, engine, qid, question, answer, citations=None):
    return {
        "id": rid,
        "engine": engine,
        "question_id": qid,
        "kind": "buyer",
        "question": question,
        "answer": answer,
        "citations": citations or [],
    }


def _write_jsonl(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


class ScoreVisibilityGridTest(unittest.TestCase):
    def test_unasked_pair_shows_plain_dash_without_arrow_or_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            sdir = home / "sites" / "example.invalid"
            sdir.mkdir(parents=True, exist_ok=True)
            (sdir / "site.json").write_text(
                json.dumps(
                    {
                        "domain": "example.invalid",
                        "brand_names": ["AcmeBrand"],
                        "competitors": ["RivalCo"],
                    }
                ),
                encoding="utf-8",
            )
            env = {
                **os.environ,
                "SEO_KINGDOM_HOME": str(home),
                "SEO_KINGDOM_CONFIG": str(Path(tmp) / "cfg"),
            }
            runs = sdir / "runs"

            # Day 1: both engines answer q1 and q2
            _write_jsonl(
                runs / "2026-12-01" / "visibility" / "day1.jsonl",
                [
                    _rec("1", "alpha", "q1", "Best tool?", "Try RivalCo."),
                    _rec(
                        "2",
                        "beta",
                        "q1",
                        "Best tool?",
                        "See AcmeBrand.",
                        [{"url": "https://example.invalid/guide", "title": "Guide"}],
                    ),
                    _rec(
                        "3",
                        "alpha",
                        "q2",
                        "Best workflow?",
                        "See AcmeBrand.",
                        [{"url": "https://example.invalid/flow", "title": "Flow"}],
                    ),
                    _rec(
                        "4",
                        "beta",
                        "q2",
                        "Best workflow?",
                        "See AcmeBrand.",
                        [{"url": "https://example.invalid/flow", "title": "Flow"}],
                    ),
                ],
            )
            subprocess.run(
                [sys.executable, str(SCRIPT), "--site", "example.invalid", "--date", "2026-12-01"],
                env=env,
                check=True,
                capture_output=True,
                text=True,
            )

            # Day 2:
            # - q1: alpha improves missing -> cited (↑), beta drops cited -> named (↓)
            # - q2: alpha unchanged cited, beta UNASKED (must be plain "-", not "- ↓")
            # - q3: first-run on alpha only (named, beta "-")
            _write_jsonl(
                runs / "2026-12-02" / "visibility" / "day2.jsonl",
                [
                    _rec(
                        "5",
                        "alpha",
                        "q1",
                        "Best tool?",
                        "See AcmeBrand.",
                        [{"url": "https://example.invalid/guide", "title": "Guide"}],
                    ),
                    _rec("6", "beta", "q1", "Best tool?", "AcmeBrand is an option."),
                    _rec(
                        "7",
                        "alpha",
                        "q2",
                        "Best workflow?",
                        "See AcmeBrand.",
                        [{"url": "https://example.invalid/flow", "title": "Flow"}],
                    ),
                    _rec("8", "alpha", "q3", "New question?", "AcmeBrand works well."),
                ],
            )
            subprocess.run(
                [sys.executable, str(SCRIPT), "--site", "example.invalid", "--date", "2026-12-02"],
                env=env,
                check=True,
                capture_output=True,
                text=True,
            )

            summary = (runs / "2026-12-02" / "visibility" / "summary.md").read_text(encoding="utf-8")
            # Grid assertions
            self.assertIn("| q1 | Best tool? | cited ↑ | named ↓ |", summary)
            self.assertIn("| q2 | Best workflow? | cited | - |", summary)
            self.assertNotIn("- ↓", summary)
            self.assertNotIn("- ↑", summary)
            self.assertIn("| q3 | New question? | named | - |", summary)

            # Changes section: real changes present, unasked (beta, q2) absent
            changes_section = summary.split("## Changes since last run")[1].split("## ")[0]
            self.assertIn("| alpha | q1 | missing | cited |", changes_section)
            self.assertIn("| beta | q1 | cited | named |", changes_section)
            self.assertNotIn("q2", changes_section)
            self.assertNotIn("q3", changes_section)


if __name__ == "__main__":
    unittest.main()
