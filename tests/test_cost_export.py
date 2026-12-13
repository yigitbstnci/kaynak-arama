"""Synthetic cost export checks; no real costs, model, network or final data."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("_cost_export_tests", ROOT / "tools/export_costs.py")
exporter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(exporter)


class CostExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = (Path(self.temp.name) / "Próject private").resolve()
        self.raw = self.project / "artifacts/local/run"
        self.raw.mkdir(parents=True)
        self.freeze = self.project / "artifacts/local/freeze.json"
        self.target = self.project / "artifacts/cost-export"
        self.model = self.project / ".runtime/model"
        protected = "literal " + str(self.project) + "/do-not-redact Türkçe\r\n"
        self.result = {"query": protected, "score": 0.12345678901234568, "negative_zero": -0.0,
                       "results": [{"path": str(self.project / "source.md"), "rank": 1,
                                    "excerpt": protected, "text": protected, "score": 0.9876543210987654}]}
        self.write(self.freeze, {"version": "product-cost-v1", "kind": "prospective-cost-freeze",
                                "context": {"project": str(self.project), "model_dir": str(self.model)},
                                "identity": {"product_commit": "a" * 40},
                                "workload": {"queries": [{"text": protected}]},
                                "references": {"quality": {"path": str(self.project / "quality.json"), "sha256": "f" * 64}}})
        reference = {"path": str(self.freeze), "sha256": exporter.sha256(self.freeze.read_bytes())}
        self.write(self.raw / "summary.json", {"version": "product-cost-v1", "status": "complete", "freeze": reference,
                                               "workers": {str(size): {} for size in exporter.SIZES}})
        self.write(self.raw / "invocation.json", {"freeze": reference, "argv": [str(self.project / "tools/costs.py")]})
        processes = []
        for size in exporter.SIZES:
            processes += [{"stage": "worker_start", "size": size, "command": [str(self.project / ".venv/bin/python"), "_worker"]},
                          {"stage": "worker_exited", "size": size, "returncode": 0}]
            self.write(self.raw / f"{size}.stdout", {"status": "complete", "output": str(self.raw / str(size))})
            (self.raw / f"{size}.stderr").write_text("warning: " + str(self.model / "config.json") + "\n", encoding="utf-8")
            row = {"stage": "indexed_warm", "seconds": 0.012345678901234567,
                   "result": self.result, "text": protected,
                   "command": ["python", "--query", protected, "--index", str(self.raw / str(size) / "index")],
                   "normalization_variant": unicodedata.normalize("NFD", str(self.project / "path")),
                   "uri": (self.model / "model.safetensors").as_uri()}
            self.write(self.raw / f"{size}/rows.jsonl", [row, {"stage": "second", "count": 50}])
            self.write(self.raw / f"{size}/summary.json", {"warm_count": 50, "physical_disk_io": "unavailable"})
            if size:
                self.write(self.raw / f"{size}/cold-cli.stdout", self.result)
                (self.raw / str(size) / "cold-cli.stderr").write_bytes(b"")
        self.write(self.raw / "processes.jsonl", processes)
        # Explicit allowlist must ignore working state and unrelated files, even JSON.
        (self.raw / "48/index").mkdir()
        (self.raw / "48/index/index.sqlite3").write_bytes(b"private SQLite")
        (self.raw / "unrelated.json").write_bytes(b"not even JSON")

    def write(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = b"".join(exporter.encode(row) for row in value) if path.suffix == ".jsonl" else exporter.encode(value)
        path.write_bytes(payload)

    def snapshot(self):
        return {str(path): path.read_bytes() for path in self.project.rglob("*") if path.is_file()
                and not path.is_relative_to(self.target)}

    def test_complete_export_preserves_raw_values_order_counts_and_catalog_hash_meaning(self):
        original = self.snapshot()
        catalog = exporter.export_costs(self.raw, self.freeze, self.target, self.project)
        self.assertEqual(self.snapshot(), original)
        self.assertEqual(catalog["counts"], {"files": 26, "json": 7, "jsonl": 5, "stdout": 7, "stderr": 7, "jsonl_rows": 16})
        self.assertEqual(len(catalog["records"]), 26)
        self.assertFalse(any("sqlite" in str(path) or "unrelated" in str(path) for path in self.target.rglob("*")))
        for record in catalog["records"]:
            raw = (self.project / record["raw_relative_path"]).read_bytes()
            public = (self.target / record["export_relative_path"]).read_bytes()
            self.assertEqual(record["raw_sha256"], exporter.sha256(raw))
            self.assertEqual(record["raw_bytes"], len(raw))
            self.assertEqual(record["export_sha256"], exporter.sha256(public))
            self.assertEqual(record["export_bytes"], len(public))
        before = [json.loads(line) for line in (self.raw / "48/rows.jsonl").read_text(encoding="utf-8").splitlines()]
        after = [json.loads(line) for line in (self.target / "run/48/rows.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([row["stage"] for row in before], [row["stage"] for row in after])
        self.assertEqual(after[0]["result"]["query"], before[0]["result"]["query"])
        self.assertEqual(after[0]["result"]["results"][0]["excerpt"], before[0]["result"]["results"][0]["excerpt"])
        self.assertEqual(after[0]["command"][2], before[0]["command"][2])
        self.assertEqual(after[0]["seconds"].hex(), before[0]["seconds"].hex())
        self.assertEqual(after[0]["result"]["negative_zero"].hex(), (-0.0).hex())
        self.assertEqual(after[0]["result"]["results"][0]["path"], "<PROJECT>/source.md")
        self.assertEqual(after[0]["uri"], "<MODEL_DIR>/model.safetensors")
        self.assertNotIn(str(self.project), (self.target / "run/48.stderr").read_text(encoding="utf-8"))
        portable_summary = json.loads((self.target / "run/summary.json").read_bytes())
        freeze_record = next(row for row in catalog["records"] if row["export_relative_path"] == "freeze.json")
        self.assertEqual(portable_summary["freeze"]["sha256"], freeze_record["raw_sha256"])
        self.assertNotEqual(freeze_record["raw_sha256"], freeze_record["export_sha256"])
        self.assertIn("ORIGINAL RAW", (self.target / "README.md").read_text(encoding="utf-8"))
        with self.assertRaisesRegex(ValueError, "never overwrite"):
            exporter.export_costs(self.raw, self.freeze, self.target, self.project)

    def test_partial_bad_hash_unknown_path_and_protected_mutation_fail_closed(self):
        summary_path = self.raw / "summary.json"
        summary = json.loads(summary_path.read_bytes())
        partial = copy.deepcopy(summary)
        partial["status"] = "running"
        self.write(summary_path, partial)
        with self.assertRaisesRegex(ValueError, "complete P07"):
            exporter.export_costs(self.raw, self.freeze, self.target, self.project)
        self.assertFalse(self.target.exists())
        broken = copy.deepcopy(summary)
        broken["freeze"]["sha256"] = "0" * 64
        self.write(summary_path, broken)
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            exporter.export_costs(self.raw, self.freeze, self.target, self.project)
        self.write(summary_path, summary)
        self.write(self.raw / "invocation.json", {"path": "/unmapped/private/place/file.txt"})
        original = self.snapshot()
        with self.assertRaisesRegex(ValueError, "Unmapped absolute"):
            exporter.export_costs(self.raw, self.freeze, self.target, self.project)
        self.assertFalse(self.target.exists())
        self.assertEqual(self.snapshot(), original)
        self.write(self.raw / "invocation.json", {"freeze": {"path": str(self.freeze), "sha256": "0" * 64}})
        with self.assertRaisesRegex(ValueError, "Internal reference"):
            exporter.export_costs(self.raw, self.freeze, self.target, self.project)
        self.assertFalse(self.target.exists())
        with self.assertRaisesRegex(ValueError, "Protected"):
            exporter.assert_preserved({"query": "original"}, {"query": "changed"}, [])
        with self.assertRaises(ValueError):
            exporter.parse(b'{"seconds": NaN}')


if __name__ == "__main__":
    unittest.main()
