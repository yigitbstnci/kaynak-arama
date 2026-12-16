"""Synthetic unit tests for tools/analyze_quality.py (no model required)."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import analyze_quality  # noqa: E402


class TestAnalyzeQuality(unittest.TestCase):
    def test_reciprocal_rank(self) -> None:
        self.assertAlmostEqual(analyze_quality.reciprocal_rank(1), 1.0)
        self.assertAlmostEqual(analyze_quality.reciprocal_rank(2), 0.5)
        self.assertAlmostEqual(analyze_quality.reciprocal_rank(5), 0.2)
        self.assertAlmostEqual(analyze_quality.reciprocal_rank(6), 0.0)
        self.assertAlmostEqual(analyze_quality.reciprocal_rank(0), 0.0)
        self.assertAlmostEqual(analyze_quality.reciprocal_rank(None), 0.0)
        self.assertAlmostEqual(analyze_quality.reciprocal_rank(True), 0.0)

    def test_compute_metrics_excludes_controlled_absence_from_denominator(self) -> None:
        rows = [
            {
                "answerable": True,
                "first_relevant_rank": 1,
                "hit5": True,
                "same_language_hit5": True,
                "cross_language_hit5": True,
                "top_status": "candidate",
            },
            {
                "answerable": True,
                "first_relevant_rank": 2,
                "hit5": True,
                "same_language_hit5": True,
                "cross_language_hit5": False,
                "top_status": "candidate",
            },
            {
                "answerable": True,
                "first_relevant_rank": None,
                "hit5": False,
                "same_language_hit5": False,
                "cross_language_hit5": False,
                "top_status": "weak",
            },
            {
                "answerable": False,
                "first_relevant_rank": None,
                "hit5": None,
                "same_language_hit5": None,
                "cross_language_hit5": None,
                "top_status": "weak",
            },
            {
                "answerable": False,
                "first_relevant_rank": None,
                "hit5": None,
                "same_language_hit5": None,
                "cross_language_hit5": None,
                "top_status": "candidate",
            },
        ]
        m = analyze_quality.compute_metrics(rows)
        self.assertEqual(m["n"], 3)
        self.assertEqual(m["controlled_absence_n"], 2)
        self.assertEqual(m["total_rows"], 5)
        self.assertEqual(m["hit1_count"], 1)
        self.assertAlmostEqual(m["hit1"], 1 / 3)
        self.assertEqual(m["hit5_count"], 2)
        self.assertAlmostEqual(m["hit5"], 2 / 3)
        self.assertAlmostEqual(m["mrr5"], (1.0 + 0.5 + 0.0) / 3.0)
        self.assertEqual(m["cross_language_hit5_count"], 1)
        self.assertAlmostEqual(m["cross_language_hit5"], 1 / 3)
        self.assertEqual(m["same_language_hit5_count"], 2)
        self.assertAlmostEqual(m["same_language_hit5"], 2 / 3)
        self.assertEqual(m["positive_top1_weak"], 1)
        self.assertEqual(m["absence_top1_weak"], 1)
        self.assertEqual(m["absence_top1_candidate"], 1)

    def test_summarize_rows_panels_and_directions(self) -> None:
        rows = [
            {
                "panel": "mixed",
                "language": "en",
                "direction": None,
                "answerable": True,
                "first_relevant_rank": 1,
                "hit5": True,
                "cross_language_hit5": True,
            },
            {
                "panel": "mixed",
                "language": "tr",
                "direction": None,
                "answerable": False,
                "first_relevant_rank": None,
                "hit5": None,
                "cross_language_hit5": None,
            },
            {
                "panel": "historical",
                "language": "en",
                "direction": "en-tr",
                "answerable": True,
                "first_relevant_rank": 4,
                "hit5": True,
                "cross_language_hit5": True,
            },
            {
                "panel": "historical",
                "language": "tr",
                "direction": "tr-en",
                "answerable": True,
                "first_relevant_rank": 2,
                "hit5": True,
                "cross_language_hit5": True,
            },
        ]
        summary = analyze_quality.summarize_rows(rows)
        self.assertEqual(summary["overall"]["n"], 3)
        self.assertEqual(summary["overall"]["controlled_absence_n"], 1)
        self.assertIn("mixed", summary["panels"])
        self.assertIn("historical", summary["panels"])
        self.assertAlmostEqual(summary["by_direction"]["en-tr"]["mrr5"], 0.25)
        self.assertAlmostEqual(summary["by_direction"]["tr-en"]["mrr5"], 0.5)
        self.assertEqual(list(summary["by_direction"].keys()), ["en-tr", "tr-en"])

        md = analyze_quality.render_markdown(summary, title="Test Raporu")
        self.assertIn("# Test Raporu", md)
        self.assertIn("`en-tr`", md)
        self.assertIn("`tr-en`", md)

    def test_cli_writes_json_and_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows_path = root / "rows.jsonl"
            sample = [
                {
                    "panel": "historical",
                    "language": "tr",
                    "direction": "tr-tr",
                    "answerable": True,
                    "first_relevant_rank": 1,
                    "hit5": True,
                    "cross_language_hit5": False,
                },
                {
                    "panel": "historical",
                    "language": "tr",
                    "direction": "tr-tr",
                    "answerable": False,
                    "first_relevant_rank": None,
                    "hit5": None,
                    "cross_language_hit5": None,
                },
            ]
            rows_path.write_text("\n".join(json.dumps(r) for r in sample) + "\n", encoding="utf-8")
            out_dir = root / "out"
            rc = analyze_quality.main([str(rows_path), "--output-dir", str(out_dir)])
            self.assertEqual(rc, 0)
            data = json.loads((out_dir / "analysis.json").read_text(encoding="utf-8"))
            self.assertEqual(data["by_direction"]["tr-tr"]["hit1"], 1.0)
            self.assertEqual(data["by_direction"]["tr-tr"]["controlled_absence_n"], 1)
            self.assertTrue((out_dir / "analysis.md").is_file())


if __name__ == "__main__":
    unittest.main()
