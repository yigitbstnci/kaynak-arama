import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from tools.export_evaluation import export_evidence, redact
from tools.export_costs import redact as redact_costs


class EvaluationExportTests(unittest.TestCase):
    def test_windows_metadata_paths_are_portable_and_evidence_text_is_unchanged(self):
        evidence = r"C:\models\verbatim evidence"
        value = {"path": r"C:\models\nested\file", "query": evidence,
                 "excerpt": evidence, "text": evidence}
        for transform in (redact, redact_costs):
            with self.subTest(transform=transform.__module__):
                public = transform(value, [(r"C:\models", "<MODEL_DIR>")])
                self.assertEqual(public["path"], "<MODEL_DIR>/nested/file")
                self.assertEqual({key: public[key] for key in ("query", "excerpt", "text")},
                                 {key: evidence for key in ("query", "excerpt", "text")})

    def test_export_preserves_rows_values_raw_hash_references_and_original_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / "Türkçe"
            source = project / "raw"
            run = source / "run"
            run.mkdir(parents=True)
            rows = [{"id": 2, "score": .9, "path": str(project / "models" / "file")},
                    {"id": 1, "score": .7, "text": "🚀\r\nİstanbul models",
                     "query": "Which models?", "excerpt": str(project / "models")}]
            raw = "".join(json.dumps(row) + "\n" for row in rows).encode()
            (run / "rows.jsonl").write_bytes(raw)
            original_hash = hashlib.sha256(raw).hexdigest()
            (source / "freeze.json").write_text(json.dumps({"rows_sha256": original_hash}))
            cache = run / "views" / "base"
            cache.mkdir(parents=True)
            (cache / "index.sqlite3").write_bytes(b"local cache")
            output = project / "published"
            catalog = export_evidence(source, output, project, project / "models")
            public = [json.loads(line) for line in (output / "run/rows.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual([r["id"] for r in public], [2, 1])
            self.assertEqual([r["score"] for r in public], [.9, .7])
            self.assertEqual(public[0]["path"], "<MODEL_DIR>/file")
            self.assertEqual(public[1], rows[1])
            self.assertEqual((run / "rows.jsonl").read_bytes(), raw)
            self.assertEqual(json.loads((output / "freeze.json").read_text(encoding="utf-8"))["rows_sha256"], original_hash)
            record = next(r for r in catalog["records"] if r["raw_relative_path"] == "run/rows.jsonl")
            self.assertEqual(record["raw_sha256"], original_hash)
            self.assertEqual(record["export_sha256"], hashlib.sha256((output / "run/rows.jsonl").read_bytes()).hexdigest())
            self.assertFalse((output / "run/views").exists())
            with self.assertRaises(ValueError):
                export_evidence(source, output, project)
            with self.assertRaises(ValueError):
                export_evidence(source, source / "overwrite", project)


if __name__ == "__main__":
    unittest.main()
