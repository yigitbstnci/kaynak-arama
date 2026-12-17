"""Bounded host-led retrieval, with durable reservations before model calls.

This module never generates an answer or a query with another model. The host
supplies a source-backed bridge and the server joins its two short components.
"""
from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
import unicodedata
import uuid

from kaynak_arama import service
from kaynak_arama.errors import SourceSearchError
from kaynak_arama.index import published_snapshot_id, read_snapshot
from kaynak_arama.source_metadata import as_of_date
from .search import error_response


def _now():
    return datetime.now(timezone.utc).isoformat()


def _fail(code, message):
    raise SourceSearchError(code, message)


def _text(value, name, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        _fail("INVALID_ARGUMENTS", f"{name} requires nonempty text up to {limit} characters.")
    return " ".join(value.split())


def _normalized(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


class SessionStore:
    """One local SQLite journal. A committed pending attempt consumes budget."""

    def __init__(self, directory):
        self.directory = Path(directory).expanduser().absolute()

    @contextmanager
    def _connection(self, *, create=False):
        path = self.directory / "sessions.sqlite3"
        if self.directory.is_symlink() or path.is_symlink():
            _fail("SESSION_STORE_ERROR", "Linked session stores are not supported.")
        if not create and not path.is_file():
            _fail("SESSION_NOT_FOUND", "Search session does not exist.")
        connection = None
        try:
            if create:
                self.directory.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(path, timeout=5)
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, body TEXT NOT NULL)")
            yield connection
            connection.commit()
        except sqlite3.Error as error:
            _fail("SESSION_STORE_ERROR", f"Session journal could not be updated: {type(error).__name__}.")
        except OSError as error:
            raise SourceSearchError("SESSION_STORE_ERROR", "Session journal could not be opened.") from error
        finally:
            if connection is not None:
                connection.close()

    def create(self, body):
        with self._connection(create=True) as connection:
            connection.execute("INSERT INTO sessions VALUES (?,?)", (body["id"], json.dumps(body, ensure_ascii=False, allow_nan=False)))

    @contextmanager
    def edit(self, session_id):
        if not isinstance(session_id, str) or re.fullmatch(r"[a-f0-9]{32}", session_id) is None:
            _fail("INVALID_ARGUMENTS", "session_id must be the returned 32-character identifier.")
        with self._connection() as connection:
            row = connection.execute("SELECT body FROM sessions WHERE id=?", (session_id,)).fetchone()
            if row is None:
                _fail("SESSION_NOT_FOUND", "Search session does not exist.")
            try:
                body = json.loads(row[0])
            except (TypeError, ValueError) as error:
                raise SourceSearchError("SESSION_STORE_ERROR", "Session journal contains an invalid record.") from error
            yield body
            connection.execute("UPDATE sessions SET body=? WHERE id=?", (json.dumps(body, ensure_ascii=False, allow_nan=False), session_id))

    def read(self, session_id):
        if not isinstance(session_id, str) or re.fullmatch(r"[a-f0-9]{32}", session_id) is None:
            _fail("INVALID_ARGUMENTS", "session_id must be the returned 32-character identifier.")
        path = self.directory / "sessions.sqlite3"
        if self.directory.is_symlink() or path.is_symlink():
            _fail("SESSION_STORE_ERROR", "Linked session stores are not supported.")
        if not path.is_file():
            _fail("SESSION_NOT_FOUND", "Search session does not exist.")
        connection = None
        try:
            connection = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=5)
            row = connection.execute("SELECT body FROM sessions WHERE id=?", (session_id,)).fetchone()
            if row is None:
                _fail("SESSION_NOT_FOUND", "Search session does not exist.")
            return json.loads(row[0])
        except (sqlite3.Error, ValueError, OSError) as error:
            raise SourceSearchError("SESSION_STORE_ERROR", "Session journal could not be read.") from error
        finally:
            if connection is not None:
                connection.close()

    def recent(self, limit):
        path = self.directory / "sessions.sqlite3"
        if self.directory.is_symlink() or path.is_symlink():
            _fail("SESSION_STORE_ERROR", "Linked session stores are not supported.")
        if not path.is_file():
            return []
        connection = None
        try:
            connection = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=5)
            return [json.loads(row[0]) for row in connection.execute("SELECT body FROM sessions ORDER BY rowid DESC LIMIT ?", (limit,))]
        except (sqlite3.Error, ValueError, OSError) as error:
            raise SourceSearchError("SESSION_STORE_ERROR", "Session journal could not be read.") from error
        finally:
            if connection is not None:
                connection.close()


def _sources(body):
    merged = {}
    for step in body["steps"]:
        for source in (step["response"] or {}).get("results", []):
            key = (source["source_id"], source["content_sha256"])
            if key not in merged:
                merged[key] = {name: deepcopy(source[name]) for name in ("source_id", "path", "relative_path", "content_sha256")}
                merged[key].update(quotes=[], observations=[])
            item = merged[key]
            item["observations"].append({"search": step["number"], "query": step["query"], "result": deepcopy(source)})
            for quote in source["quotes"]:
                if quote not in item["quotes"]:
                    item["quotes"].append(deepcopy(quote))
    return list(merged.values())


def session_response(body):
    responses = [step["response"] for step in body["steps"] if step["response"] is not None]
    latest = responses[-1] if responses else None
    error = next((step["error"] for step in reversed(body["steps"]) if step["error"]), None)
    return {"schema_version": "e03-search-session-1", "status": "error" if body["status"] == "failed" else "ok",
            "session": {key: deepcopy(body[key]) for key in (
                "id", "original_question", "as_of", "max_searches", "search_count", "status", "stop_reason", "snapshot_id")},
            "answer_query": latest["query"] if latest else None,
            "results": deepcopy(latest["results"]) if latest else [],
            "best_answer": deepcopy(latest["best_answer"]) if latest else None,
            "evidence_sources": _sources(body),
            "trace": {"steps": deepcopy(body["steps"]), "reads": deepcopy(body["reads"]), "assessment": deepcopy(body["assessment"])},
            "error": error, "semantic_evidence_verified": False}


class SearchSessions:
    def __init__(self, engine, directory=None):
        self.engine = engine
        self.store = SessionStore(directory or Path(engine.index_dir).parent / "search-sessions")
        self._catalog_cache = service.CatalogCache()

    def clear_cache(self):
        self._catalog_cache.clear()

    def _bound(self, body, *, verify_catalog=False):
        if body["index_dir"] != str(Path(self.engine.index_dir).resolve()):
            _fail("SNAPSHOT_CHANGED", "Session belongs to a different index.")
        snapshot_id = (self._catalog_cache.get_or_load(self.engine.index_dir)["state"]["snapshot_id"] if verify_catalog
                       else published_snapshot_id(self.engine.index_dir))
        if snapshot_id != body["snapshot_id"]:
            _fail("SNAPSHOT_CHANGED", "Index changed since this session started; start a new session.")

    @staticmethod
    def _reserve(body, query, reason, bridge):
        token = uuid.uuid4().hex
        body["search_count"] += 1
        body["status"] = "pending"
        body["steps"].append({"number": body["search_count"], "query": query, "reason": reason,
            "bridge": deepcopy(bridge), "status": "pending", "started_at": _now(), "finished_at": None,
            "response": None, "error": None})
        body["operation"] = token
        return token

    def start(self, query, *, as_of=None, max_searches=2):
        query = _text(query, "query", 4096)
        if type(max_searches) is not int or max_searches not in (1, 2):
            _fail("INVALID_ARGUMENTS", "max_searches must be 1 or 2; default is 2.")
        reference = as_of_date(as_of)
        snapshot_id = self._catalog_cache.get_or_load(self.engine.index_dir)["state"]["snapshot_id"]
        body = {"id": uuid.uuid4().hex, "original_question": query, "as_of": reference,
                "max_searches": max_searches, "search_count": 0, "status": "pending", "stop_reason": None,
                "snapshot_id": snapshot_id, "index_dir": str(Path(self.engine.index_dir).resolve()),
                "steps": [], "reads": [], "assessment": None, "operation": None}
        token = self._reserve(body, query, "original_question", None)
        self.store.create(body)  # Durable reservation precedes any model work.
        return self._run(body["id"], token)

    def _run(self, session_id, token):
        body = self.store.read(session_id)
        step = body["steps"][-1]
        response, error, interrupted = None, None, None
        try:
            self._bound(body)
            response = self.engine.search(step["query"], as_of=body["as_of"])
            if response.get("status") == "error":
                error, response = response["error"], None
            elif response["snapshot_id"] != body["snapshot_id"]:
                _fail("SNAPSHOT_CHANGED", "Search returned a different snapshot; start a new session.")
        except BaseException as failure:
            response = None
            if isinstance(failure, (KeyboardInterrupt, SystemExit)):
                error = {"code": "SEARCH_INTERRUPTED", "message": "Search was interrupted; the attempt remains counted.", "retryable": False}
                interrupted = failure
            elif hasattr(failure, "code"):
                error = error_response(failure)["error"]
            else:
                error = {"code": "INTERNAL_ERROR", "message": "Search failed; the attempt remains counted.", "retryable": False}
        with self.store.edit(session_id) as current:
            if current["operation"] != token:
                _fail("SESSION_STORE_ERROR", "Pending search reservation changed unexpectedly.")
            step = current["steps"][-1]
            step.update(status="failed" if error else "completed", response=response, error=error, finished_at=_now())
            current["operation"] = None
            if error:
                current.update(status="failed", stop_reason="search_failed")
            elif not response["results"]:
                current.update(status="stopped", stop_reason="empty_archive" if current["search_count"] == 1 else "no_new_information")
            elif current["search_count"] == 1 and current["max_searches"] > 1:
                current["status"] = "awaiting_assessment"
            else:
                previous = [s for old in current["steps"][:-1] for s in (old["response"] or {}).get("results", [])]
                keys = {(s["source_id"], s["content_sha256"]) for s in previous}
                quotes = {_normalized(q["text"]) for s in previous for q in s["quotes"]}
                reason = "search_budget_exhausted"
                if previous and all((s["source_id"], s["content_sha256"]) in keys for s in response["results"]):
                    reason = "repeated_sources"
                elif previous and all(_normalized(q["text"]) in quotes for s in response["results"] for q in s["quotes"]):
                    reason = "no_new_information"
                current.update(status="stopped", stop_reason=reason)
            result = session_response(current)
        if interrupted is not None:
            raise interrupted
        return result

    def continue_search(self, session_id, bridge):
        if not isinstance(bridge, dict) or set(bridge) != {"entity", "missing_information", "reason", "source_id", "content_sha256", "quote"}:
            _fail("INVALID_BRIDGE", "Bridge requires entity, missing_information, reason, source_id, content_sha256 and a literal quote.")
        try:
            entity = _text(bridge["entity"], "entity", 80)
            missing = _text(bridge["missing_information"], "missing_information", 128)
            reason = _text(bridge["reason"], "reason", 2000)
        except SourceSearchError as error:
            raise SourceSearchError("INVALID_BRIDGE", str(error)) from error
        query = entity + " " + missing
        if len(entity.split()) > 12 or len(missing.split()) > 16 or len(query) > 209:
            _fail("INVALID_BRIDGE", "Use a short bridge entity (12 words) and missing relation (16 words), never a whole answer.")
        with self.store.edit(session_id) as body:
            repeated = _normalized(query) in {_normalized(step["query"]) for step in body["steps"]}
            # Repeats stop here without a subsequent verified source read or search.
            self._bound(body, verify_catalog=repeated)
            if body["status"] == "pending":
                _fail("SESSION_BUSY", "A reserved search is still pending; inspect its trace. No extra attempt was started.")
            if body["status"] != "awaiting_assessment" or body["search_count"] >= body["max_searches"]:
                _fail("SESSION_FINISHED", "Session cannot run another search; inspect its stop_reason.")
            if repeated:
                body.update(status="stopped", stop_reason="repeated_query")
                return session_response(body)
            source_id, digest, quote = bridge["source_id"], bridge["content_sha256"], bridge["quote"]
            if not isinstance(quote, dict) or set(quote) != {"text", "start", "end"}:
                _fail("INVALID_BRIDGE", "Bridge quote requires literal text and Unicode start/end offsets.")
            start, end = quote["start"], quote["end"]
            if type(start) is not int or type(end) is not int or not 0 <= start < end or not isinstance(quote["text"], str):
                _fail("INVALID_BRIDGE", "Invalid bridge quote offsets.")
            seen = [(q["start"], q["end"]) for step in body["steps"] for source in (step["response"] or {}).get("results", [])
                    if source["source_id"] == source_id and source["content_sha256"] == digest for q in source["quotes"]]
            seen.extend((0, item["length"]) for item in body["reads"] if item["source_id"] == source_id
                        and item["current_sha256"] == digest and item["status"] == "current")
            if not any(left <= start < end <= right for left, right in seen):
                _fail("INVALID_BRIDGE", "Bridge must cite evidence actually returned by this session or read_source with its session_id.")
            source = service.read_source(
                self.engine.index_dir, source_id, expected_snapshot_id=body["snapshot_id"],
                catalog_cache=self._catalog_cache)
            if source["status"] != "current" or source["current_sha256"] != digest:
                _fail("STALE_BRIDGE", "Bridge source changed or disappeared; update the index and start a new session.")
            if end > len(source["text"]) or source["text"][start:end] != quote["text"]:
                _fail("INVALID_BRIDGE", "Bridge quote is not a literal slice of the cited source version.")
            # Entity proof is distinct from loose query repetition detection:
            # punctuation changes identities (C, C++, C#), so keep it literal.
            # For alphabetic entities of >= 4 chars, allow Turkish agglutinative
            # suffixes (e.g. "Kütüphane" in "Kütüphanede" or "Kütüphane'de").
            entity_literal = unicodedata.normalize("NFC", entity).casefold()
            quote_literal = unicodedata.normalize("NFC", " ".join(quote["text"].split())).casefold()
            exact_match = re.search(r"(?<!\w)" + re.escape(entity_literal) + r"(?!\w)", quote_literal)
            if not exact_match and len(entity_literal) >= 4 and entity_literal[-1].isalpha():
                exact_match = re.search(r"(?<!\w)" + re.escape(entity_literal) + r"(?:'|\u2019)?[a-zçğıöşü]{1,8}(?!\w)", quote_literal)
            if not exact_match:
                _fail("INVALID_BRIDGE", "Bridge entity must occur in the verified quote.")
            verified = {"entity": entity, "missing_information": missing, "reason": reason,
                        "source_id": source_id, "content_sha256": digest, "quote": deepcopy(quote),
                        "path": source["path"], "relative_path": source["relative_path"],
                        "literal_verified": True, "semantic_relation_verified": False, "verified_at": _now()}
            token = self._reserve(body, query, reason, verified)
        return self._run(session_id, token)

    def read_source(self, source_id, session_id=None):
        if session_id is None:
            return service.read_source(self.engine.index_dir, source_id, catalog_cache=self._catalog_cache)
        with self.store.edit(session_id) as body:
            self._bound(body)
            source = service.read_source(
                self.engine.index_dir, source_id, expected_snapshot_id=body["snapshot_id"],
                catalog_cache=self._catalog_cache)
            body["reads"].append({key: source[key] for key in ("source_id", "path", "relative_path", "indexed_sha256", "current_sha256", "status")} |
                                 {"length": len(source["text"] or ""), "read_at": _now()})
        return source

    def get(self, session_id):
        return session_response(self.store.read(session_id))

    def list(self, limit=20):
        if type(limit) is not int or not 1 <= limit <= 100:
            _fail("INVALID_ARGUMENTS", "limit must be between 1 and 100.")
        rows = [{key: deepcopy(body[key]) for key in ("id", "original_question", "as_of", "max_searches", "search_count",
                    "status", "stop_reason", "snapshot_id", "index_dir")} |
                {"last_started_at": body["steps"][-1]["started_at"]} for body in self.store.recent(limit)]
        return {"schema_version": "e03-session-list-1", "status": "ok", "sessions": rows, "model_loaded": False}

    def finish(self, session_id, *, decision, reason, answer=None, source_ids=None):
        if decision not in ("sufficient", "insufficient", "uncertain"):
            _fail("INVALID_ARGUMENTS", "Host decision must be sufficient, insufficient or uncertain.")
        reason = _text(reason, "reason", 2000)
        if answer is not None:
            answer = _text(answer, "answer", 16000)
        source_ids = [] if source_ids is None else source_ids
        if not isinstance(source_ids, list) or any(not isinstance(value, str) for value in source_ids):
            _fail("INVALID_ARGUMENTS", "source_ids must be an array of observed source identifiers.")
        with self.store.edit(session_id) as body:
            if body["status"] == "pending":
                _fail("SESSION_BUSY", "A search is pending; no final assessment was recorded.")
            observed = {source["source_id"] for source in _sources(body)} | {item["source_id"] for item in body["reads"]}
            if not set(source_ids) <= observed:
                _fail("INVALID_ARGUMENTS", "Final assessment may only cite observed sources.")
            assessment = {"decision": decision, "reason": reason, "answer": answer, "source_ids": sorted(set(source_ids)),
                          "host_supplied": True, "semantic_evidence_verified": False}
            if body["assessment"] is not None and body["assessment"] != assessment:
                _fail("SESSION_FINISHED", "A host assessment is already recorded.")
            body["assessment"] = assessment
            if body["status"] == "awaiting_assessment":
                body.update(status="stopped", stop_reason="host_satisfied" if decision == "sufficient" else "host_stopped")
            return session_response(body)
