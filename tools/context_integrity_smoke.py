#!/usr/bin/env python3
"""Installed-model data integrity check on an owned synthetic archive; no quality metric."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Output exists; preserve it and choose a new path.")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    from kaynak_arama import __version__, service
    from kaynak_arama.evidence.app import load_config
    from kaynak_arama.evidence.search import E03Search
    from kaynak_arama.index import read_snapshot

    report = {"status": "running", "scope": "implementation/data-integrity, owned synthetic archive with fixed installed models; not retrieval quality evaluation",
              "product_version": __version__, "python": sys.executable}
    def save():
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    save()
    try:
        config = load_config(args.config)
        with tempfile.TemporaryDirectory(prefix="context-native-integrity-") as temporary:
            work = Path(temporary).resolve()
            archive, index = work / "archive", work / "index"
            archive.mkdir()
            old = archive / "old.md"
            old.write_text("---\ntitle: Mira\nkaynak_arama:\n  document_date: 2025-01-01\n  valid_from: 2025-01-01\n---\n# Mira\n## Depolama\n"
                + "Mira şirketi PostgreSQL kullanıyor. " * 40, encoding="utf-8")
            (archive / "future.md").write_text("---\ntitle: Mira planı\nkaynak_arama:\n  document_date: 2026-11-01\n  valid_from: 2027-01-01\n  supersedes: [old.md]\n---\n# Mira planı\n## Depolama\nMira şirketi 2027-01-01 tarihinden itibaren SQLite kullanmayı planlıyor.\n", encoding="utf-8")
            (archive / "unknown.txt").write_text("Mira hakkında tarihsiz çalışma notu.", encoding="utf-8")
            hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in archive.iterdir()}
            report["initial_index"] = service.build_index(archive, index, model_dir=config["e5_model_dir"])
            snapshot = read_snapshot(index)
            old_doc = next(d for d in snapshot["documents"] if d["relative_path"] == "old.md")
            old_chunks = [c for c in snapshot["chunks"] if c["source_id"] == old_doc["source_id"]]
            assert len(old_chunks) > 2 and old_chunks[-1]["context"]["heading_path"] == ["Mira", "Depolama"]
            assert old_chunks[-1]["embedding_text"].startswith(old_chunks[-1]["text"])
            assert "Document: Mira" in old_chunks[-1]["embedding_text"]
            engine = E03Search(index, config["qa_model_dir"], model_dir=config["e5_model_dir"])
            current = engine.search("Mira hangi depolama sistemini kullanıyor?", as_of="2026-12-12")
            states = {s["relative_path"]: s["validity"]["status"] for s in current["results"]}
            assert states == {"old.md": "active", "future.md": "future", "unknown.txt": "unknown"}, states
            assert all(s["source_status"] == "current" for s in current["results"])
            historical = engine.search("Mira hangi depolama sistemini kullanıyor?", as_of="2027-01-01")
            later = {s["relative_path"]: s["validity"]["status"] for s in historical["results"]}
            assert later == {"old.md": "superseded", "future.md": "active", "unknown.txt": "unknown"}, later
            for response in (current, historical):
                for source in response["results"]:
                    raw = Path(source["path"]).read_bytes().decode("utf-8")
                    assert all(raw[q["start"]:q["end"]] == q["text"] for q in source["quotes"])
            sidecar = archive / ".kaynak-arama-metadata.json"
            sidecar.write_text(json.dumps({"schema_version": 1, "documents": {"old.md": {"document_date": "2025-02-01"}}}), encoding="utf-8")
            report["metadata_only_update"] = service.update_index(archive, index, model_dir=config["e5_model_dir"], encoder=engine.encoder)
            assert report["metadata_only_update"]["encoded_chunks"] == 0
            assert report["metadata_only_update"]["snapshot_id"] != report["initial_index"]["snapshot_id"]
            assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in archive.iterdir() if not p.name.startswith(".")} == hashes
            # Deliberate mutation is limited to this function's temporary fixture.
            old.write_text(old.read_text(encoding="utf-8").replace("## Depolama", "## Veri tabanı"), encoding="utf-8")
            assert service.read_source(index, old_doc["source_id"])["status"] == "changed"
            report["heading_update"] = service.update_index(archive, index, model_dir=config["e5_model_dir"], encoder=engine.encoder)
            assert report["heading_update"]["encoded_chunks"] > 0
            updated = read_snapshot(index)
            after = [c for c in updated["chunks"] if c["source_id"] == old_doc["source_id"]]
            assert old_chunks[-1]["vector_key"] != after[-1]["vector_key"]
            assert service.read_source(index, old_doc["source_id"])["status"] == "current"
            report.update(status="passed", current_validity=states, later_validity=later,
                original_sources_unchanged_by_indexing=True, quotes_literal=True,
                heading_invalidated_vectors=True, metadata_only_reused_vectors=True,
                search_responses=[current, historical])
    except BaseException as error:
        report.update(status="failed", error={"type": type(error).__name__, "message": str(error)})
        raise
    finally:
        save()
    print(json.dumps({key: report[key] for key in ("status", "current_validity", "later_validity", "quotes_literal", "heading_invalidated_vectors", "metadata_only_reused_vectors")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
