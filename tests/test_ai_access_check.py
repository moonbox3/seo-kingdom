"""Offline report checks. Run with python -m unittest discover -s tests."""
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

# _common reads configuration at import time. Keep the user's site files out of the test.
with patch.dict(os.environ, SEO_KINGDOM_CONFIG=__file__, SEO_KINGDOM_HOME=__file__):
    from scripts import ai_access_check
    from _web import Response


class VisibleDateTest(unittest.TestCase):
    def report(self, html):
        url = "https://example.invalid/"

        def fetch(target, *args):
            return Response(200, html if target == url else "", url=target)

        files = {}

        def write_text(path, text, encoding):
            files[path.name] = text

        with (
            patch.object(sys, "argv", ["ai_access_check", "--site", "example.invalid"]),
            patch.object(ai_access_check, "load_site", return_value={"domain": "example.invalid"}),
            patch.object(ai_access_check, "run_dir", return_value=Path(".")),
            patch.object(Path, "write_text", write_text),
            patch.object(ai_access_check, "fetch", fetch),
            patch("builtins.print"),
        ):
            ai_access_check.main()
        return json.loads(files["ai-access.json"]), files["ai-access.md"]

    def check_date(self, html, expected):
        report, markdown = self.report(html)
        warning = "no visible 'updated/published"
        page = report["pages"][0]
        self.assertEqual(page["visible_date"], expected)
        self.assertEqual(any(warning in p for p in report["problems"]), not expected)
        self.assertEqual(warning in markdown, not expected)
        if expected:
            self.assertIn(expected, markdown)
        else:
            self.assertNotIn("<time> ", markdown)
        return page

    def test_visible_time(self):
        self.check_date('<time datetime="2026-06-03">June 3</time>', "<time> 2026-06-03")
        for content in ("June 3", "<span><b>June</b> 3</span>", "<!--note--><em>오늘</em>"):
            with self.subTest(content=content):
                self.check_date(f'<time datetime="2026-06-03T12:00:00Z">{content}</time>', "<time> 2026-06-03")

    def test_invisible_or_empty_time(self):
        time = '<time datetime="2026-06-03">June 3</time>'
        for html in (
            f"<!-- {time} -->",
            f"<script>const markup = '{time}'</script>",
            f"<template>{time}</template>",
            f"<div hidden><div></div>{time}</div>",
            '<time hidden datetime="2026-06-03">June 3</time>',
            '<time datetime="2026-06-03"><span hidden>Updated June 3, 2026</span></time>',
            '<time datetime="2026-06-03"><script>date</script><template>date</template></time>',
            '<time datetime="2026-06-03">&nbsp; <span></span><!-- date --></time>Later text',
            '<time datetime="2026-06-03"></time>',
            '<time data-datetime="2026-06-03">June 3</time>',
            '<time datetime="12:00">Noon</time>',
        ):
            with self.subTest(html=html):
                self.check_date(html, "")

    def test_first_visible_date_after_hidden_markup(self):
        self.check_date('<div hidden><time datetime="2025-01-01">Old</time></div><input hidden>'
                        '<time datetime="2026-06-03"><span hidden>Old</span>Today</time>'
                        '<time datetime="2026-06-04">Tomorrow</time>', "<time> 2026-06-03")

    def test_text_dates_and_word_counts(self):
        self.check_date('<time datetime="2025-01-01">Old</time> Updated June 3, 2026', "Updated June 3, 2026")
        korean = self.check_date("업데이트 2026-06-03", "업데이트 2026-06-03")
        self.assertEqual(korean["raw_words"], 2)
        cjk = self.check_date("中文日本語", "")
        self.assertEqual(cjk["raw_words"], 3)
