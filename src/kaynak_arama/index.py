"""Atomic SQLite snapshots; model libraries are never imported by catalog reads."""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
import json
import math
from pathlib import Path
import sqlite3
from urllib.parse import quote

from .errors import SourceSearchError
from .sources import archive_root, is_link, scan_sources, sha256
from .chunking import CONTEXT_POLICY, contextual_chunks
from .source_metadata import METADATA_POLICY, normalize_metadata, validate_relationships

FORMAT_VERSION = 2
DEFAULT_SETTINGS = {"chunk_words": 60, "chunk_overlap": 12,
                    "excerpt_chars": 600, "weak_threshold": None}
SCAN_POLICY = {"version": 2, "extensions": [".md", ".txt"],
               "extension_case_sensitive": False, "exclude_hidden": True,
               "exclude_links_and_junctions": True,
               "exclude_configured_index_tree": True, "encoding": "utf-8",
               "newline_normalization": False}


def representation_identity(spec):
    return sha256(canonical({"encoder_spec": spec, "context_policy": CONTEXT_POLICY}))


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def settings_dict(settings=None):
    if settings is not None and not isinstance(settings, dict):
        raise SourceSearchError("INDEX_INCOMPATIBLE", "Index settings must be an object.")
    if settings and set(settings) - set(DEFAULT_SETTINGS):
        raise SourceSearchError("INDEX_INCOMPATIBLE", "Unknown index setting.")
    values = {**DEFAULT_SETTINGS, **(settings or {})}
    for name in ("chunk_words", "chunk_overlap", "excerpt_chars"):
        if isinstance(values[name], bool) or not isinstance(values[name], int):
            raise SourceSearchError("INDEX_INCOMPATIBLE", "Chunk and excerpt settings must be integers.")
    if (values["chunk_words"] < 1 or not 0 <= values["chunk_overlap"] < values["chunk_words"]
            or values["excerpt_chars"] < 1):
        raise SourceSearchError("INDEX_INCOMPATIBLE", "Invalid chunk or excerpt settings.")
    threshold = values["weak_threshold"]
    if threshold is not None:
        if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not math.isfinite(threshold):
            raise SourceSearchError("INDEX_INCOMPATIBLE", "Weak threshold must be a finite number.")
        values["weak_threshold"] = float(threshold)
    return values


def encoder_spec(encoder):
    spec = getattr(encoder, "spec", None)
    if (not isinstance(spec, dict) or isinstance(spec.get("dimension"), bool)
            or not isinstance(spec.get("dimension"), int) or spec["dimension"] < 1):
        raise SourceSearchError("INDEX_INCOMPATIBLE", "Encoder must expose a spec with a positive dimension.")
    try:
        return json.loads(canonical(spec))
    except (TypeError, ValueError) as exc:
        raise SourceSearchError("INDEX_INCOMPATIBLE", "Encoder spec must be finite JSON data.") from exc


def database_path(index_dir, *, create=False):
    try:
        directory = Path(index_dir).expanduser()
        if is_link(directory):
            raise SourceSearchError("INDEX_CORRUPT", "Index directory cannot be a link.")
        if create:
            directory.mkdir(parents=True, exist_ok=True)
        directory = directory.resolve(strict=False)
        path = directory / "index.sqlite3"
        if is_link(path):
            raise SourceSearchError("INDEX_CORRUPT", "Index database cannot be a link.")
        if not create and not path.is_file():
            raise SourceSearchError("INDEX_NOT_FOUND", "Index not found; run index first.")
        return path
    except SourceSearchError:
        raise
    except (OSError, TypeError, ValueError) as exc:
        raise SourceSearchError("INDEX_NOT_FOUND", "Index directory is not accessible.") from exc


def _sqlite_error(exc, *, writing=False):
    if isinstance(exc, sqlite3.OperationalError) and any(
            word in str(exc).lower() for word in ("locked", "busy")):
        return SourceSearchError("INDEX_BUSY", "Another index writer is active.", True)
    return SourceSearchError("UPDATE_FAILED" if writing else "INDEX_CORRUPT",
                             "Index transaction failed." if writing else "Index cannot be read.")


def _chunks(documents, settings, representation_id):
    chunks = []
    for doc in documents:
        values = contextual_chunks(doc["text"], relative_path=doc["relative_path"], metadata=doc["metadata"],
                                   body_start=doc["body_start"], words=settings["chunk_words"], overlap=settings["chunk_overlap"])
        for position, chunk in enumerate(values):
            key = sha256(canonical({"representation_id": representation_id, "embedding_text": chunk["embedding_text"]}))
            chunks.append({**chunk, "source_id": doc["source_id"], "position": position, "vector_key": key})
    return chunks


def _snapshot_manifest(root, documents, chunks, settings, spec, vector_hashes, metadata_state):
    return {"format_version": FORMAT_VERSION, "schema_version": "1.0",
            "scan_policy": SCAN_POLICY, "context_policy": CONTEXT_POLICY, "metadata_policy": METADATA_POLICY,
            "metadata_state": metadata_state, "archive_root": str(root), "settings": settings,
            "encoder_spec": spec, "documents": [
                {name: doc[name] for name in ("source_id", "relative_path", "content_sha256", "metadata", "metadata_source", "body_start")}
                for doc in documents], "chunks": [
                {name: chunk[name] for name in ("source_id", "position", "start", "end", "vector_key")}
                for chunk in chunks], "vector_hashes": vector_hashes}


def _read_state(connection):
    row = connection.execute("SELECT value FROM metadata WHERE key='state'").fetchone()
    if row is None:
        raise SourceSearchError("INDEX_CORRUPT", "Index has no completed snapshot.")
    try:
        state = json.loads(row[0])
        if state["format_version"] != FORMAT_VERSION:
            raise SourceSearchError("INDEX_INCOMPATIBLE", "Index format requires an explicit rebuild for heading context and metadata; run index/setup. Original sources are unchanged.")
        if state.get("schema_version") != "1.0" or state.get("scan_policy") != SCAN_POLICY:
            raise SourceSearchError("INDEX_INCOMPATIBLE", "Saved schema or scan policy requires rebuilding.")
        if state.get("context_policy") != CONTEXT_POLICY or state.get("metadata_policy") != METADATA_POLICY:
            raise SourceSearchError("INDEX_INCOMPATIBLE", "Context or metadata policy changed; rebuild the index.")
        if settings_dict(state["settings"]) != state["settings"]:
            raise SourceSearchError("INDEX_INCOMPATIBLE", "Saved index settings require rebuilding.")
        if not isinstance(state["snapshot_id"], str):
            raise SourceSearchError("INDEX_CORRUPT", "Saved snapshot identity is invalid.")
        return state
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise SourceSearchError("INDEX_CORRUPT", "Saved index metadata is invalid.") from exc


def _load_connection(connection, *, with_vectors=False):
    state = _read_state(connection)
    try:
        documents = []
        for row in connection.execute("SELECT source_id,relative_path,text,content_sha256,metadata_json FROM documents ORDER BY relative_path"):
            document = {"source_id": row[0], "relative_path": row[1], "text": row[2], "content_sha256": row[3]}
            metadata = json.loads(row[4])
            if not isinstance(metadata, dict) or set(metadata) != {"metadata", "metadata_source", "body_start"}:
                raise SourceSearchError("INDEX_CORRUPT", "Saved metadata fields are invalid.")
            document.update(metadata)
            documents.append(document)
        # Python's Unicode order is the public ordering; do not depend on a DB collation.
        documents.sort(key=lambda doc: doc["relative_path"])
        for doc in documents:
            if (doc["source_id"] != sha256(doc["relative_path"].encode("utf-8"))
                    or doc["content_sha256"] != sha256(doc["text"].encode("utf-8"))):
                raise SourceSearchError("INDEX_CORRUPT", "Saved source identity or content checksum mismatch.")
            if (normalize_metadata(doc["metadata"]) != doc["metadata"]
                    or type(doc["body_start"]) is not int or not 0 <= doc["body_start"] <= len(doc["text"])
                    or not isinstance(doc["metadata_source"], dict)):
                raise SourceSearchError("INDEX_CORRUPT", "Saved source metadata is invalid.")
        validate_relationships(documents)
        expected_representation = representation_identity(state["encoder_spec"])
        if state["representation_id"] != expected_representation:
            raise SourceSearchError("INDEX_CORRUPT", "Saved representation identity mismatch.")
        chunks = _chunks(documents, state["settings"], state["representation_id"])
        manifest = _snapshot_manifest(state["archive_root"], documents, chunks,
                                      state["settings"], state["encoder_spec"], state["vector_hashes"], state["metadata_state"])
        if state["snapshot_id"] != sha256(canonical(manifest)):
            raise SourceSearchError("INDEX_CORRUPT", "Saved snapshot checksum mismatch.")
        # Integrity checking uses only stdlib byte operations. The model-free
        # reader must not silently accept a snapshot with damaged vector data.
        vectors = dict(connection.execute("SELECT key,value FROM vectors"))
        wanted = {chunk["vector_key"] for chunk in chunks}
        if set(vectors) != wanted or set(state["vector_hashes"]) != wanted:
            raise SourceSearchError("INDEX_CORRUPT", "Saved vector catalog mismatch.")
        for key, payload in vectors.items():
            if (not isinstance(payload, bytes)
                    or len(payload) != state["encoder_spec"]["dimension"] * 4
                    or sha256(payload) != state["vector_hashes"][key]):
                raise SourceSearchError("INDEX_CORRUPT", "Saved vector checksum mismatch.")
        return {"state": state, "documents": documents, "chunks": chunks,
                "vectors": vectors if with_vectors else {}}
    except SourceSearchError:
        raise
    except (KeyError, TypeError, ValueError, UnicodeError, OverflowError) as exc:
        raise SourceSearchError("INDEX_CORRUPT", "Saved index metadata is invalid.") from exc


@contextmanager
def _reader(index_dir):
    path = database_path(index_dir)
    connection = None
    try:
        uri = "file:" + quote(path.as_posix(), safe="/:") + "?mode=ro"
        connection = sqlite3.connect(uri, uri=True, timeout=0)
        connection.execute("BEGIN")
        yield connection
    except sqlite3.Error as exc:
        raise _sqlite_error(exc) from exc
    finally:
        if connection is not None:
            connection.close()


def read_snapshot(index_dir, *, with_vectors=False):
    with _reader(index_dir) as connection:
        return _load_connection(connection, with_vectors=with_vectors)


def published_snapshot_id(index_dir):
    """Detect concurrent publication only. Data must still come from read_snapshot."""
    with _reader(index_dir) as connection:
        row = connection.execute("SELECT value FROM metadata WHERE key='snapshot_id'").fetchone()
        if row is not None and isinstance(row[0], str) and row[0]:
            return row[0]
        return _read_state(connection)["snapshot_id"]


def index_file_signature(index_dir):
    """Lightweight O(1) signature of DB header + WAL state to invalidate in-memory caches."""
    path = database_path(index_dir)
    db_stat = path.stat()
    with path.open("rb") as stream:
        header = stream.read(100)
    change_counter = header[24:28] if len(header) >= 28 else b""
    wal_sig = None
    wal = path.with_name(path.name + "-wal")
    if wal.is_file():
        wstat = wal.stat()
        with wal.open("rb") as stream:
            head = stream.read(32)
            if wstat.st_size > 64:
                stream.seek(wstat.st_size - 64)
            tail = stream.read(64)
        wal_sig = (wstat.st_ino, wstat.st_size, wstat.st_mtime_ns, head, tail)
    # The -shm file is shared memory touched by read-only connections, so it is not a content signal.
    return (str(path), db_stat.st_ino, db_stat.st_size, db_stat.st_mtime_ns, change_counter, wal_sig)


def normalized_vectors(values, count, dimension):
    import numpy as np
    try:
        vectors = np.asarray(values, dtype=np.float32)
        if vectors.shape != (count, dimension) or not np.isfinite(vectors).all():
            raise ValueError("Invalid embedding dimensions or values")
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        if (norms <= 0).any() or not np.isfinite(norms).all():
            raise ValueError("Invalid embedding norm")
        return np.ascontiguousarray(vectors / norms, dtype="<f4")
    except (TypeError, ValueError, OverflowError) as exc:
        raise SourceSearchError("MODEL_LOAD_FAILED", "Encoder returned invalid vectors.") from exc


def encode_vectors(encoder, texts, role):
    try:
        values = encoder.encode(texts, role=role)
    except SourceSearchError:
        raise
    except Exception as exc:
        raise SourceSearchError("MODEL_LOAD_FAILED", "Embedding operation failed.") from exc
    return normalized_vectors(values, len(texts), encoder_spec(encoder)["dimension"])


def _create_tables(connection, *, replace=False):
    if replace:
        # SQLite DDL participates in the caller's transaction. A failed rebuild
        # restores both the old schema and its rows, including incompatible ones.
        for table in ("vectors", "documents", "metadata"):
            connection.execute(f"DROP TABLE IF EXISTS {table}")
    connection.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY,value TEXT NOT NULL)")
    connection.execute("CREATE TABLE IF NOT EXISTS documents (source_id TEXT PRIMARY KEY,relative_path TEXT UNIQUE NOT NULL,text TEXT NOT NULL,content_sha256 TEXT NOT NULL,metadata_json TEXT NOT NULL)")
    connection.execute("CREATE TABLE IF NOT EXISTS vectors (key TEXT PRIMARY KEY,value BLOB NOT NULL)")


def write_index(root, index_dir, encoder, *, settings=None, update=False):
    root = archive_root(root)
    path = database_path(index_dir, create=True)
    spec = encoder_spec(encoder)
    representation_id = representation_identity(spec)
    connection = None
    try:
        connection = sqlite3.connect(str(path), timeout=0, isolation_level=None)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute("BEGIN IMMEDIATE")
        _create_tables(connection)
        existing = connection.execute("SELECT value FROM metadata WHERE key='state'").fetchone()
        old = None
        if existing:
            try:
                old = _load_connection(connection, with_vectors=True)
            except SourceSearchError as exc:
                # An explicit build is the recovery path for recognized
                # incompatible metadata, even when the old table layout differs.
                # Never reuse representations from that incompatible snapshot.
                if update or exc.code != "INDEX_INCOMPATIBLE":
                    raise
                _create_tables(connection, replace=True)
        if update and old is None:
            raise SourceSearchError("INDEX_NOT_FOUND", "Index not found; run index first.")
        if update:
            if (old["state"]["archive_root"] != str(root)
                    or old["state"]["representation_id"] != representation_id):
                raise SourceSearchError("INDEX_INCOMPATIBLE", "Archive or encoder changed; rebuild the index.")
            settings = old["state"]["settings"]
        else:
            settings = settings_dict(settings)
        documents, excluded, metadata_state = scan_sources(root, path.parent, include_metadata_state=True)
        chunks = _chunks(documents, settings, representation_id)
        unique_texts = {chunk["vector_key"]: chunk["embedding_text"] for chunk in chunks}
        cache = old["vectors"] if (old and old["state"]["representation_id"] == representation_id) else {}
        missing = [key for key in unique_texts if key not in cache]
        vectors = {key: cache[key] for key in unique_texts if key in cache}
        truncated = 0
        if missing:
            encoded = encode_vectors(encoder, [unique_texts[key] for key in missing], "document")
            vectors.update({key: row.tobytes() for key, row in zip(missing, encoded)})
            truncated = int(getattr(encoder, "last_truncated", 0))
        hashes = {key: sha256(payload) for key, payload in sorted(vectors.items())}
        manifest = _snapshot_manifest(root, documents, chunks, settings, spec, hashes, metadata_state)
        snapshot_id = sha256(canonical(manifest))
        state = {"format_version": FORMAT_VERSION, "schema_version": "1.0", "scan_policy": SCAN_POLICY,
                 "context_policy": CONTEXT_POLICY, "metadata_policy": METADATA_POLICY, "metadata_state": metadata_state,
                 "archive_root": str(root), "settings": settings,
                 "encoder_spec": spec, "representation_id": representation_id,
                 "snapshot_id": snapshot_id, "vector_hashes": hashes}
        if old is not None:
            old_docs = {doc["source_id"]: doc for doc in old["documents"]}
            new_docs = {doc["source_id"]: doc for doc in documents}
            removed_doc_ids = [(sid,) for sid in (old_docs.keys() - new_docs.keys())]
            if removed_doc_ids:
                connection.executemany("DELETE FROM documents WHERE source_id=?", removed_doc_ids)
            upserted_docs = [
                (doc["source_id"], doc["relative_path"], doc["text"], doc["content_sha256"],
                 canonical({name: doc[name] for name in ("metadata", "metadata_source", "body_start")}).decode("utf-8"))
                for doc in documents
                if doc["source_id"] not in old_docs or old_docs[doc["source_id"]] != doc
            ]
            if upserted_docs:
                connection.executemany("INSERT OR REPLACE INTO documents VALUES(?,?,?,?,?)", upserted_docs)
            old_vec_keys = set(old["vectors"].keys())
            new_vec_keys = set(vectors.keys())
            removed_vec_keys = [(key,) for key in (old_vec_keys - new_vec_keys)]
            if removed_vec_keys:
                connection.executemany("DELETE FROM vectors WHERE key=?", removed_vec_keys)
            added_vecs = [(key, vectors[key]) for key in (new_vec_keys - old_vec_keys)]
            if added_vecs:
                connection.executemany("INSERT OR REPLACE INTO vectors VALUES(?,?)", added_vecs)
        else:
            connection.execute("DELETE FROM documents")
            connection.executemany("INSERT INTO documents VALUES(?,?,?,?,?)", [
                (doc["source_id"], doc["relative_path"], doc["text"], doc["content_sha256"],
                 canonical({name: doc[name] for name in ("metadata", "metadata_source", "body_start")}).decode("utf-8")) for doc in documents])
            connection.execute("DELETE FROM vectors")
            connection.executemany("INSERT INTO vectors VALUES(?,?)", list(vectors.items()))
        connection.execute("INSERT OR REPLACE INTO metadata VALUES('state',?)", (canonical(state).decode("utf-8"),))
        connection.execute("INSERT OR REPLACE INTO metadata VALUES('snapshot_id',?)", (snapshot_id,))
        connection.commit()
        summary = {"schema_version": "1.0", "status": "ok", "snapshot_id": snapshot_id,
                   "documents": len(documents), "chunks": len(chunks), "encoded_chunks": len(missing),
                   "reused_chunks": len(unique_texts) - len(missing), "excluded": excluded,
                   "truncated_texts": truncated}
        summary["metadata_unmatched_paths"] = metadata_state["unmatched_paths"]
        if update:
            previous = {doc["source_id"]: doc for doc in old["documents"]}
            current = {doc["source_id"]: doc for doc in documents}
            added, removed = current.keys() - previous.keys(), previous.keys() - current.keys()
            removed_hashes = Counter(previous[key]["content_sha256"] for key in removed)
            added_hashes = Counter(current[key]["content_sha256"] for key in added)
            common = current.keys() & previous.keys()
            summary.update(added_documents=len(added), removed_documents=len(removed),
                           modified_documents=sum(current[key] != previous[key] for key in common),
                           unchanged_documents=sum(current[key] == previous[key] for key in common),
                           renamed_documents=sum((removed_hashes & added_hashes).values()))
        return summary
    except sqlite3.Error as exc:
        raise _sqlite_error(exc, writing=True) from exc
    finally:
        if connection is not None:
            if connection.in_transaction:
                connection.rollback()
            connection.close()
