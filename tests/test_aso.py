import csv
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from aso import audit, report

AS_OF = dt.date(2026, 11, 17)
BASE = dict(storefront="US", locale="en-US", end="2026-11-08",
            metrics_source="ASC", metrics={"downloads": 0},
            ranks_source="tracker", ranks={"planner": 15})


class AsoTests(unittest.TestCase):
    def test_metadata(self):
        result = audit(dict(name="Planner", subtitle="a" * 31, keywords="Planner," + "가" * 31))
        self.assertIn("- keywords: 101/100 bytes OVER LIMIT", result)
        self.assertIn("- subtitle: 31/30 characters OVER LIMIT", result)
        self.assertIn("- Review repeated term: planner", result)
        self.assertIn("- keywords: unavailable", audit({}))

    def test_metadata_does_not_hide_exports(self):
        latest = dict(BASE, end="2026-11-15", metrics={"downloads": 5}, ranks={"planner": 8})
        listing = dict(storefront="US", locale="en-US", end="2026-11-17", name="Planner")
        result = report([latest, listing, BASE], AS_OF)
        self.assertIn("downloads: 0 → 5", result)
        self.assertIn("planner: 15 → 8", result)
        self.assertIn("Metadata observed 2026-11-17", result)

    def test_incomparable_data(self):
        for change in [dict(storefront="CA"), dict(locale="fr"), dict(end="2026-11-16"),
                       dict(metrics_source="Ads", ranks_source="other")]:
            latest = dict(BASE, end="2026-11-15")
            latest.update(change)
            self.assertNotIn("→", report([BASE, latest], AS_OF))
        self.assertIn("Stale metrics", report([BASE], AS_OF))

    def test_invalid_data(self):
        for bad in [dict(ranks={"planner": 0}), dict(metrics_source=""),
                    dict(metrics={"conversion_pct": 120}), dict(end="2027-01-01")]:
            with self.assertRaises(ValueError):
                report([dict(BASE, **bad)], AS_OF)
        with self.assertRaises(ValueError):
            report([BASE, BASE], AS_OF)

    def test_site_workflow(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, SEO_KINGDOM_HOME=home, SEO_KINGDOM_CONFIG=home, PYTHONUTF8="1")

            def run(script):
                return subprocess.check_output(
                    [sys.executable, ROOT / "scripts" / script, "--site", "example.com"],
                    env=env, encoding="utf-8")

            run("new_site.py")
            site = Path(home) / "sites/example.com"
            config = site / "site.json"
            cfg = json.loads(config.read_text(encoding="utf-8"))
            self.assertIn("disabled", run("aso.py"))
            del cfg["aso"]
            config.write_text(json.dumps(cfg), encoding="utf-8")
            self.assertIn("disabled", run("aso.py"))
            self.assertFalse(list((site / "runs").iterdir()))
            cfg["aso"] = dict(enabled=True, listing_url="https://apps.apple.com/us/app/example/id123")
            config.write_text(json.dumps(cfg), encoding="utf-8")
            folder = site / "data/aso/123"
            folder.mkdir(parents=True)
            row = dict(BASE, end=dt.date.today().isoformat())
            (folder / "snapshots.json").write_text(json.dumps([row]), encoding="utf-8")
            output = Path(run("aso.py").strip())
            self.assertIn("downloads: 0", output.read_text(encoding="utf-8"))
            visibility = output.parent / "visibility"
            visibility.mkdir()
            record = dict(id="1", engine="test", question_id="q1", question="Planner?",
                          answer="Try this", citations=["https://apps.apple.com/kr/app/other/id123?l=en",
                                                       "https://apps.apple.com/app/id1234",
                                                       "https://example.org/app/id123"])
            (visibility / "test.jsonl").write_text(json.dumps(record), encoding="utf-8")
            run("score_visibility.py")
            with (site / "citations.csv").open(encoding="utf-8-sig") as f:
                owned = {r["url"] for r in csv.DictReader(f) if r["is_own"].lower() == "true"}
            self.assertEqual(owned, {record["citations"][0]})
