"""Shared CLI/MCP operations over one immutable, persisted index snapshot.

The reader deliberately needs neither numpy nor the model libraries. Models
are obtained only after catalog validation and only when vectors are needed.
"""
from __future__ import annotations

import math
import re
import threading

from .errors import SourceSearchError
from .index import encode_vectors, encoder_spec, read_snapshot, write_index
from .sources import archive_root, decode_source, exact_matches, read_bytes, sha256, source_path


def _encoder(model_dir, encoder):
    if encoder is not None:
        return encoder
    from .encoder import get_encoder
    return get_encoder(model_dir)


def _bound_root(state):
    """A saved root may not silently resolve to a different location later."""
    root = archive_root(state["archive_root"])
    if str(root) != state["archive_root"]:
        raise SourceSearchError("INDEX_INCOMPATIBLE", "Archive root changed; rebuild the index explicitly.")
    return root


def build_index(root, index_dir, *, model_dir=None, encoder=None, settings=None):
    """Build or explicitly rebuild an index, publishing it in one transaction."""
    return write_index(root, index_dir, _encoder(model_dir, encoder), settings=settings)


def update_index(root, index_dir, *, model_dir=None, encoder=None):
    """Refresh a bound archive, reusing unchanged chunk representations."""
    # Reject missing or incompatible indexes in read-only mode before opening WAL.
    from .index import _read_state, _reader
    with _reader(index_dir) as connection:
        _read_state(connection)
    try:
        return write_index(root, index_dir, _encoder(model_dir, encoder), update=True)
    except SourceSearchError as exc:
        if exc.code == "MODEL_LOAD_FAILED":
            raise SourceSearchError("UPDATE_FAILED", "Index update failed during encoding; the previous snapshot is intact.") from exc
        raise


def search_sources(index_dir, query, *, model_dir=None, encoder=None):
    """Rank at most five distinct files by their maximum chunk cosine score."""
    response, _ = search_with_snapshot(index_dir, query, model_dir=model_dir, encoder=encoder)
    return response


def search_with_snapshot(index_dir, query, *, model_dir=None, encoder=None, snapshot_cache=None):
    """Return the ranking and its verified catalog for downstream evidence checks."""
    if not isinstance(query, str) or not query.strip():
        raise SourceSearchError("INVALID_QUERY", "Query must be a non-empty string.")
    if snapshot_cache is not None:
        snapshot = snapshot_cache.get_or_load(index_dir)
        response = _rank(snapshot, query, model_dir, encoder)
        return response, snapshot
    snapshot = read_snapshot(index_dir, with_vectors=True)
    response = _rank(snapshot, query, model_dir, encoder)
    # The catalog may outlive ranking during QA. Release the embedding bytes now.
    snapshot["vectors"] = {}
    return response, snapshot


class SnapshotCache:
    """Verified in-memory snapshot and matrix cache for long-lived search sessions."""

    def __init__(self):
        self._lock = threading.Lock()
        self._key = None
        self._snapshot = None

    def clear(self):
        with self._lock:
            self._key = None
            self._snapshot = None

    def get_or_load(self, index_dir):
        from .index import index_file_signature, published_snapshot_id
        with self._lock:
            signature = index_file_signature(index_dir)
            snap_id = published_snapshot_id(index_dir)
            cache_key = (signature, snap_id)
            if self._snapshot is not None and self._key == cache_key:
                return self._snapshot
            snapshot = read_snapshot(index_dir, with_vectors=True)
            if snapshot["chunks"]:
                keys, matrix = _validated_matrix(snapshot)
                snapshot["_vector_index"] = {key: i for i, key in enumerate(keys)}
                snapshot["_vector_matrix"] = matrix
            snapshot["_documents_by_id"] = {doc["source_id"]: doc for doc in snapshot["documents"]}
            snapshot["_chunks_by_source_start"] = {
                (chunk["source_id"], chunk["start"]): chunk["context"]
                for chunk in snapshot["chunks"]
            }
            snapshot["_validity_by_as_of"] = {}
            snapshot["vectors"] = {}
            self._key = (index_file_signature(index_dir), snapshot["state"]["snapshot_id"])
            self._snapshot = snapshot
            return snapshot


def _validated_matrix(snapshot):
    import numpy as np
    dimension = snapshot["state"]["encoder_spec"]["dimension"]
    vectors = snapshot["vectors"]
    keys = list(vectors)
    if not keys:
        return keys, np.empty((0, dimension), dtype=np.float32)
    matrix = np.empty((len(keys), dimension), dtype="<f4")
    for idx, key in enumerate(keys):
        matrix[idx] = np.frombuffer(vectors[key], dtype="<f4", count=dimension)
    norms = np.linalg.norm(matrix, axis=1)
    if (not np.isfinite(matrix).all() or not np.isfinite(norms).all()
            or bool((np.abs(norms - 1.0) > 1e-5).any())):
        raise SourceSearchError("INDEX_CORRUPT", "Saved embedding is not a finite normalized vector.")
    return keys, matrix


def _rank(snapshot, query, model_dir, encoder):
    state = snapshot["state"]
    root = _bound_root(state)
    response = {"schema_version": "1.0", "status": "empty_archive", "query": query,
                "snapshot_id": state["snapshot_id"], "results": [], "warnings": []}
    if not snapshot["chunks"]:
        return response
    active_encoder = _encoder(model_dir, encoder)
    spec = encoder_spec(active_encoder)
    if spec != state["encoder_spec"]:
        raise SourceSearchError("INDEX_INCOMPATIBLE", "Encoder representation changed; rebuild the index.")
    query_text = query.strip()
    query_vector = encode_vectors(active_encoder, [query_text], "query")[0]
    if query_text != query:
        response["warnings"].append("Surrounding query whitespace was stripped for embedding; the returned query is unchanged.")
    if "native_max_tokens" in spec:
        response["warnings"].append(f"Query embedding token limit: {spec['native_max_tokens']} (including the encoder prefix and special tokens).")
    if getattr(active_encoder, "last_truncated", 0):
        response["warnings"].append("Query exceeded the embedding token limit and was truncated by the encoder.")
    threshold = state["settings"]["weak_threshold"]
    if threshold is None:
        response["warnings"].append("Match status is uncalibrated; scores are not correctness probabilities.")

    import numpy as np
    if "_vector_matrix" in snapshot and "_vector_index" in snapshot:
        key_index = snapshot["_vector_index"]
        matrix = snapshot["_vector_matrix"]
    else:
        keys, matrix = _validated_matrix(snapshot)
        key_index = {key: i for i, key in enumerate(keys)}
    scores = matrix @ np.asarray(query_vector, dtype=np.float32)
    if not np.isfinite(scores).all():
        raise SourceSearchError("INDEX_CORRUPT", "Saved embedding produced a non-finite score.")
    scores_list = scores.tolist()
    best = {}
    for chunk in snapshot["chunks"]:
        score = float(scores_list[key_index[chunk["vector_key"]]])
        if not math.isfinite(score):
            raise SourceSearchError("INDEX_CORRUPT", "Saved embedding produced a non-finite score.")
        previous = best.get(chunk["source_id"])
        if previous is None or (-score, chunk["start"]) < (-previous[0], previous[1]["start"]):
            best[chunk["source_id"]] = (score, chunk)
    documents = snapshot.get("_documents_by_id")
    if documents is None:
        documents = {doc["source_id"]: doc for doc in snapshot["documents"]}
    ranked = sorted(best.items(), key=lambda item: (-item[1][0], documents[item[0]]["relative_path"]))[:5]
    for rank, (source_id, (score, chunk)) in enumerate(ranked, start=1):
        doc = documents[source_id]
        end = min(chunk["end"], chunk["start"] + state["settings"]["excerpt_chars"])
        status = "uncalibrated" if threshold is None else "weak" if score < threshold else "candidate"
        response["results"].append({
            "source_id": source_id, "relative_path": doc["relative_path"],
            "path": str(source_path(root, doc["relative_path"])), "rank": rank, "score": score,
            "content_sha256": doc["content_sha256"], "excerpt": doc["text"][chunk["start"]:end],
            "start": chunk["start"], "end": end, "match_status": status,
            "exact_matches": exact_matches(query, doc["text"])})
    response["status"] = "ok"
    return response


class CatalogCache:
    """Verified, model-free in-memory catalog cache for repeated read_source calls."""

    def __init__(self):
        self._lock = threading.Lock()
        self._key = None
        self._snapshot = None

    def clear(self):
        with self._lock:
            self._key = None
            self._snapshot = None

    def get_or_load(self, index_dir):
        from .index import index_file_signature, published_snapshot_id
        with self._lock:
            signature = index_file_signature(index_dir)
            snap_id = published_snapshot_id(index_dir)
            cache_key = (signature, snap_id)
            if self._snapshot is not None and self._key == cache_key:
                return self._snapshot
            snapshot = read_snapshot(index_dir, with_vectors=False)
            snapshot["_documents_by_id"] = {doc["source_id"]: doc for doc in snapshot["documents"]}
            self._key = (index_file_signature(index_dir), snapshot["state"]["snapshot_id"])
            self._snapshot = snapshot
            return snapshot


def read_source(index_dir, source_id, *, expected_snapshot_id=None, snapshot=None, catalog_cache=None):
    """Read current bytes of an indexed source without obtaining an encoder."""
    if not isinstance(source_id, str) or re.fullmatch(r"[a-f0-9]{64}", source_id) is None:
        raise SourceSearchError("INVALID_SOURCE_ID", "Source identity must be a lowercase SHA256 digest.")
    if snapshot is None:
        snapshot = catalog_cache.get_or_load(index_dir) if catalog_cache is not None else read_snapshot(index_dir)
    if expected_snapshot_id is not None and snapshot["state"]["snapshot_id"] != expected_snapshot_id:
        raise SourceSearchError("SNAPSHOT_CHANGED", "Index changed since this session started; start a new session.")
    by_id = snapshot.get("_documents_by_id")
    if by_id is not None:
        doc = by_id.get(source_id)
    else:
        doc = next((doc for doc in snapshot["documents"] if doc["source_id"] == source_id), None)
    if doc is None:
        raise SourceSearchError("SOURCE_NOT_FOUND", "Source identity is not present in this index.")
    root = _bound_root(snapshot["state"])
    path = source_path(root, doc["relative_path"])
    response = {"schema_version": "1.0", "status": "missing", "source_id": source_id,
                "relative_path": doc["relative_path"], "path": str(path),
                "indexed_sha256": doc["content_sha256"], "current_sha256": None, "text": None}
    try:
        payload = read_bytes(root, doc["relative_path"])
    except FileNotFoundError:
        return response
    response["text"] = decode_source(payload)
    response["current_sha256"] = sha256(payload)
    response["status"] = "current" if response["current_sha256"] == response["indexed_sha256"] else "changed"
    return response
