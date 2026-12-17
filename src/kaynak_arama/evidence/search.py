"""E03-only multi-source output. Scoring and the frozen experiment stay intact."""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
from importlib.resources import files
import json
import logging
import math
from pathlib import Path
import sys
import time

from kaynak_arama import service
from kaynak_arama.errors import SourceSearchError
from kaynak_arama.index import published_snapshot_id
from kaynak_arama.sources import source_path, read_bytes, sha256
from kaynak_arama.source_metadata import METADATA_FILE, as_of_date, validity_catalog

from .qa import LocalAnswerability, LocalDecisionError, decide

logger = logging.getLogger(__name__)


class _PinnedQA(LocalAnswerability):
    def load(self):
        cold = self.metadata is None
        if self.metadata is None:
            started = time.perf_counter()
            logger.info("QA dosya doğrulaması başladı")
            manifest = json.loads(files("kaynak_arama.evidence").joinpath("qa_model_spec.json").read_text(encoding="utf-8"))
            for item in manifest["files"]:
                path = self.model_dir / item["name"]
                try:
                    if path.is_symlink() or not path.is_file() or path.stat().st_size != item["bytes"]:
                        raise LocalDecisionError("MODEL_NOT_FOUND", "Pinned E03 QA file is missing or has the wrong size.")
                    digest = hashlib.sha256()
                    with path.open("rb") as stream:
                        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
                            digest.update(block)
                    if digest.hexdigest() != item["sha256"]:
                        raise LocalDecisionError("MODEL_LOAD_FAILED", "Pinned E03 QA file checksum mismatch.")
                except OSError as error:
                    raise LocalDecisionError("MODEL_NOT_FOUND", "Pinned E03 QA file cannot be read.") from error
            logger.info("QA dosyaları doğrulandı (%.3f s); model yükleniyor", time.perf_counter() - started)
        result = super().load()
        if cold:
            logger.info("QA modeli hazır (doğrulama + yükleme %.3f s)", time.perf_counter() - started)
        return result


def _invalid(message):
    raise LocalDecisionError("INVALID_EVIDENCE", message)


def _literal(span, document):
    if not isinstance(span, dict):
        _invalid("Expected a literal source span.")
    start, end = span.get("start"), span.get("end")
    if (any(isinstance(x, bool) or not isinstance(x, int) for x in (start, end))
            or not 0 <= start < end <= len(document["text"])
            or span.get("text") != document["text"][start:end]):
        _invalid("Quote text or Unicode offsets do not match the indexed source.")
    return {"text": span["text"], "start": start, "end": end}


def _context(span, document, limit=600):
    width = max(limit, span["end"] - span["start"])
    start = max(0, span["start"] - (width - (span["end"] - span["start"])) // 2)
    end = min(len(document["text"]), start + width)
    start = max(0, end - width)
    return {"text": document["text"][start:end], "start": start, "end": end}


def format_response(retrieval, snapshot, raw, *, threshold=0, as_of=None):
    """Keep every retrieved candidate, including QA rejections, for the host LLM.

    Quotes describe the indexed snapshot, not necessarily the current file.
    Neither an individual QA decision nor the best answer verifies semantics.
    """
    if snapshot["state"]["snapshot_id"] != retrieval["snapshot_id"]:
        raise SourceSearchError("SNAPSHOT_CHANGED", "Index changed during E03 search; retry the query.", retryable=True)
    reference = as_of_date(as_of)
    root = snapshot["state"]["archive_root"]
    try:
        current_sidecar = sha256(read_bytes(root, METADATA_FILE))
    except FileNotFoundError:
        current_sidecar = None
    indexed_sidecar = snapshot["state"]["metadata_state"]["sidecar_sha256"]
    metadata_state = {"status": "current" if current_sidecar == indexed_sidecar else "changed",
                      "indexed_sidecar_sha256": indexed_sidecar, "current_sidecar_sha256": current_sidecar}
    validity_cache = snapshot.get("_validity_by_as_of")
    if isinstance(validity_cache, dict):
        validity = validity_cache.get(reference)
        if validity is None:
            validity = validity_catalog(snapshot["documents"], reference)
            if len(validity_cache) >= 16:
                validity_cache.clear()
            validity_cache[reference] = validity
    else:
        validity = validity_catalog(snapshot["documents"], reference)
    response = {"schema_version": "e03-context-1", "status": retrieval["status"],
                "query": retrieval["query"], "snapshot_id": retrieval["snapshot_id"],
                "as_of": reference, "index_metadata": metadata_state,
                "decision": "insufficient_evidence", "threshold": threshold,
                "best_answer": None, "results": [],
                "evidence_scope": "retrieved_sources_individually",
                "semantic_evidence_verified": False,
                "warnings": deepcopy(retrieval["warnings"])}
    if metadata_state["status"] == "changed":
        response["warnings"].append("Declared metadata sidecar changed after indexing; run update before relying on current metadata. Validity describes the indexed declarations.")
    if not retrieval["results"]:
        return response
    candidates = retrieval["results"]
    ids = [item["source_id"] for item in candidates]
    if not 1 <= len(ids) <= 5 or len(ids) != len(set(ids)):
        _invalid("Expected one to five distinct retrieved sources.")
    if not isinstance(raw, dict) or raw.get("question") != retrieval["query"]:
        _invalid("QA record belongs to a different query.")
    scored = raw.get("sources", [])
    if (len(scored) != len(ids) or {item["source_id"] for item in scored} != set(ids)
            or raw.get("source_count") != len(ids)):
        _invalid("QA sources do not match retrieved sources.")
    per_source = {item["source_id"]: item for item in scored}
    documents = snapshot.get("_documents_by_id")
    if documents is None:
        documents = {item["source_id"]: item for item in snapshot["documents"]}
    chunks_by_source_start = snapshot.get("_chunks_by_source_start")
    decision = decide(raw, threshold=threshold)
    response["decision"] = decision["status"]
    for item in candidates:
        document = documents.get(item["source_id"])
        if (document is None or document["relative_path"] != item["relative_path"]
                or document["content_sha256"] != item["content_sha256"]
                or str(source_path(snapshot["state"]["archive_root"], document["relative_path"])) != item["path"]):
            _invalid("Source identity, path or content hash does not match the snapshot.")
        source = per_source[item["source_id"]]
        span = source["best_span"]
        if span.get("source_id") != item["source_id"]:
            _invalid("QA span points to a different source.")
        _literal(span, document)
        quote = _literal({"text": item["excerpt"], "start": item["start"], "end": item["end"]}, document)
        quotes = [{"kind": "retrieval", **quote}]
        if not quote["start"] <= span["start"] < span["end"] <= quote["end"]:
            quotes.append({"kind": "qa_context", **_context(span, document)})
        source_decision = decide({"status": "scored", "score": source["margin"], "best_span": span}, threshold=threshold)
        default_context = {"document_title": None, "heading_path": [], "embedding_context": "", "prefix_truncated": False}
        if chunks_by_source_start is not None:
            context = chunks_by_source_start.get((item["source_id"], item["start"]), default_context)
        else:
            context = next((chunk["context"] for chunk in snapshot["chunks"]
                            if chunk["source_id"] == item["source_id"] and chunk["start"] == item["start"]),
                           default_context)
        try:
            current_hash = sha256(read_bytes(root, item["relative_path"]))
            source_status = "current" if current_hash == item["content_sha256"] else "changed"
        except FileNotFoundError:
            current_hash, source_status = None, "missing"
        response["results"].append({
            "source_id": item["source_id"], "path": item["path"],
            "relative_path": item["relative_path"], "content_sha256": item["content_sha256"],
            "rank": item["rank"], "retrieval_score": item["score"],
            "match_status": item["match_status"], "quotes": quotes, "qa": source_decision,
            "context": deepcopy(context), "metadata": deepcopy(document["metadata"]),
            "metadata_source": deepcopy(document["metadata_source"]), "validity": deepcopy(validity[item["source_id"]]),
            "source_status": source_status, "current_sha256": current_hash})
        if source_status != "current":
            response["warnings"].append(f"Source {item['relative_path']} is {source_status}; search evidence and validity belong to the indexed version.")
    winner = min(scored, key=lambda item: (-item["margin"], item["best_span"]["source_id"],
                                         item["best_span"]["start"], item["best_span"]["end"], item["window_index"]))
    if winner["best_span"] != raw["best_span"] or winner["margin"] != raw["score"]:
        _invalid("Global QA winner does not match per-source scores.")
    if decision["best_span"] is not None:
        source = next(item for item in candidates if item["source_id"] == decision["best_span"]["source_id"])
        response["best_answer"] = {**deepcopy(decision["best_span"]),
                                   "path": source["path"], "relative_path": source["relative_path"],
                                   "score": decision["score"], "semantic_evidence_verified": False}
        selected = next(item for item in response["results"] if item["source_id"] == source["source_id"])
        response["best_answer"].update(validity=deepcopy(selected["validity"]),
                                        source_status=selected["source_status"], content_sha256=selected["content_sha256"])
    return response


class E03Search:
    """Explicit experimental session; models are lazy and reused until exit."""

    def __init__(self, index_dir, qa_model_dir, *, model_dir=None, threshold=0, encoder=None, scorer=None):
        if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not math.isfinite(threshold):
            raise LocalDecisionError("INVALID_ARGUMENTS", "Threshold must be finite.")
        self.index_dir, self.model_dir, self.threshold = index_dir, model_dir, threshold
        self.encoder = encoder
        self.scorer = scorer if scorer is not None else _PinnedQA(qa_model_dir)
        self._snapshot_cache = service.SnapshotCache()

    def unload(self):
        self._snapshot_cache.clear()
        if self.encoder is not None and callable(getattr(self.encoder, "unload", None)):
            self.encoder.unload()
        if self.scorer is not None and callable(getattr(self.scorer, "unload", None)):
            self.scorer.unload()

    def search(self, query, *, as_of=None):
        if not isinstance(query, str) or not query.strip():
            raise SourceSearchError("INVALID_QUERY", "Query must be a non-empty string.")
        reference = as_of_date(as_of)
        if self.encoder is None:
            from kaynak_arama.encoder import get_encoder
            self.encoder = get_encoder(self.model_dir)
        started = time.perf_counter()
        logger.info("E5 araması başladı")
        retrieval, snapshot = service.search_with_snapshot(
            self.index_dir, query, encoder=self.encoder, snapshot_cache=self._snapshot_cache)
        logger.info("E5 araması tamamlandı (%.3f s), %s aday", time.perf_counter() - started, len(retrieval["results"]))
        if published_snapshot_id(self.index_dir) != retrieval["snapshot_id"]:
            raise SourceSearchError("SNAPSHOT_CHANGED", "Index changed during E03 search; retry the query.", retryable=True)
        documents = snapshot.get("_documents_by_id")
        if documents is None:
            documents = {item["source_id"]: item for item in snapshot["documents"]}
        # Only question + literal indexed text reach QA. Paths and E5 scores
        # are joined after scoring and never become model input features.
        # Skip YAML frontmatter via body_start so metadata never enters QA windows.
        contexts = []
        for item in retrieval["results"]:
            doc = documents[item["source_id"]]
            body_start = doc.get("body_start", 0)
            body_text = doc["text"][body_start:] if body_start else doc["text"]
            if body_text.strip():
                contexts.append({"source_id": item["source_id"], "text": body_text, "start": body_start})
            else:
                contexts.append({"source_id": item["source_id"], "text": doc["text"], "start": 0})
        started = time.perf_counter()
        logger.info("QA değerlendirmesi başladı")
        raw = self.scorer.score(query, contexts) if contexts else None
        logger.info("QA değerlendirmesi tamamlandı (%.3f s)", time.perf_counter() - started)
        return format_response(retrieval, snapshot, raw, threshold=self.threshold, as_of=reference)


def error_response(error):
    if isinstance(error, SourceSearchError):
        return error.to_dict()
    return {"schema_version": "1.0", "status": "error", "error": {
        "code": error.code, "message": str(error), "retryable": False}}


def main(argv=None):
    parser = argparse.ArgumentParser(description="E03: çoklu kaynak, dosya yolları, alıntılar ve ayrı en iyi cevap.")
    parser.add_argument("--index", required=True)
    parser.add_argument("--query", required=True)
    parser.add_argument("--qa-model-dir", required=True)
    parser.add_argument("--model-dir", help="Yerel pinned E5-base dizini.")
    args = parser.parse_args(argv)
    try:
        body = E03Search(args.index, args.qa_model_dir, model_dir=args.model_dir).search(args.query)
    except (SourceSearchError, LocalDecisionError) as error:
        print(json.dumps(error_response(error), ensure_ascii=False, allow_nan=False))
        return 3
    print(json.dumps(body, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
