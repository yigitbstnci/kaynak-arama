"""Focused runner checks using fake rows/files; no model or inference."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments.insufficient_evidence import run as experiment


def body(score=0.9, source="valid"):
    return {"status": "ok", "query": "test", "results": [
        {"source_id": source, "score": score, "excerpt": "İğne"}]}


def dev_rows():
    output = []
    for i in range(80):
        positive = i < 40
        score = (0.9 if i < 38 else 0.2) if positive else 0.85
        output.append({"split": "dev", "panel": "mixed", "query_id": str(i),
                       "answerable": positive, "response": body(score)})
    return output


class ExperimentTests(unittest.TestCase):
    def test_calibration_retention_and_highest_threshold_tie(self):
        fixture = dev_rows()
        original = deepcopy(fixture)
        result = experiment.calibrate(fixture)
        self.assertEqual(result["chosen"], {"threshold": 0.9, "positive_retained": 38,
                         "negative_rejected": 40, "balanced_accuracy": 0.975})
        self.assertEqual(fixture, original)
        # Both 0.85 and 0.9 retain 38 positives; the strict threshold rejects
        # all negatives. If negatives move below both, the highest still wins.
        for item in fixture[40:]:
            item["response"] = body(0.8)
        self.assertEqual(experiment.calibrate(fixture)["chosen"]["threshold"], 0.9)

    def test_final_or_selection_rows_cannot_enter_calibration(self):
        for split in ("selection", "final", "prospective_holdout"):
            fixture = dev_rows()
            fixture[0]["split"] = split
            with self.subTest(split=split), self.assertRaisesRegex(ValueError, "only mixed/dev"):
                experiment.calibrate(fixture)
        fixture = dev_rows()
        fixture[0]["panel"] = "historical"
        with self.assertRaises(ValueError):
            experiment.calibrate(fixture)
        with self.assertRaises(ValueError):
            experiment.calibrate(dev_rows()[:-1])

    def test_frozen_input_drift_and_output_clobber_refused(self):
        with tempfile.TemporaryDirectory(prefix="e01-freeze-test-") as folder:
            path = Path(folder) / "source.txt"
            path.write_text("original", encoding="utf-8")
            frozen = {"files": {str(path): experiment.digest(path)}, "environment": {"fake": "env"},
                      "baseline_root": folder, "baseline_commit": "commit", "worktree_head": "commit",
                      "imports": {"fake": "module"}}
            with patch.object(experiment, "environment", return_value={"fake": "env"}), \
                    patch.object(experiment, "git_head", return_value="commit"), \
                    patch.object(experiment, "runtime", return_value=(None, None, None, {"fake": "module"})):
                experiment.verify_frozen(frozen)
                path.write_text("changed", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "input drift"):
                    experiment.verify_frozen(frozen)
            output = Path(folder) / "new.json"
            experiment.write_new(output, {"immutable": True})
            before = output.read_bytes()
            with self.assertRaises(FileExistsError):
                experiment.write_new(output, {"immutable": False})
            self.assertEqual(output.read_bytes(), before)

    def test_aggregate_hit_reject_negative_payload_and_panels(self):
        positive = {"kind": "answerable", "language": "tr", "answerable": True,
                    "relevant_source_ids": ["valid"]}
        negative = {"kind": "absent_entity", "language": "en", "answerable": False,
                    "relevant_source_ids": []}
        raw = body()
        rejected = {"status": "insufficient_evidence", "results": []}
        paired = [{"question": positive, "baseline": raw, "score": rejected},
                  {"question": negative, "baseline": raw, "score": rejected}]
        output = experiment.aggregate(paired, ("baseline", "score"))
        self.assertEqual(output["all"]["baseline"]["hit5"], 1)
        self.assertEqual(output["all"]["score"]["wrong_reject"], 1)
        self.assertEqual(output["all"]["baseline"]["negative_returned"], 1)
        self.assertEqual(output["all"]["score"]["negative_empty"], 1)
        tr = output["kind:answerable|language:tr"]["baseline"]
        self.assertEqual(tr["excerpt_chars"], 4)
        self.assertEqual(tr["excerpt_utf8_bytes"], 6)
        self.assertEqual(tr["canonical_json_bytes"], len(experiment.canonical(raw)))
        self.assertEqual(output["language:en"]["baseline"]["n"], 1)


if __name__ == "__main__":
    unittest.main()
