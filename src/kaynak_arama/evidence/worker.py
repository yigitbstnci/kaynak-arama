"""Spawned, retireable E03 search worker so idle MCP sessions truly release OS RSS."""
from __future__ import annotations

import multiprocessing
import os
import sys
import threading
import traceback

from kaynak_arama.errors import SourceSearchError
from .qa import LocalDecisionError

_SHUTDOWN_GRACE_SECONDS = 1.0


def _internal_error(message="E03 search worker exited or could not communicate."):
    return SourceSearchError("INTERNAL_ERROR", message, retryable=True)


def _e03_worker_main(connection, index_dir, qa_model_dir, model_dir, threshold, translation_dir):
    # Redirect both Python prints and native-library writes before importing
    # model libraries so the parent's MCP stdio stream stays strictly JSON-RPC.
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    try:
        from .preserve import PreserveSearch
        from .search import E03Search

        engine = E03Search(index_dir, qa_model_dir, model_dir=model_dir, threshold=threshold)
        preserve = PreserveSearch(engine, translation_dir)
        while True:
            try:
                message = connection.recv()
            except EOFError:
                return
            op = message.get("operation")
            if op == "close":
                return
            try:
                if op == "search":
                    result = engine.search(message["query"], as_of=message.get("as_of"))
                elif op == "preserve_search":
                    result = preserve.search(
                        message["query"],
                        language=message.get("language", "auto"),
                        as_of=message.get("as_of"),
                    )
                else:
                    raise SourceSearchError("INVALID_ARGUMENTS", f"Unknown worker operation: {op}")
                response = {"result": result}
            except SourceSearchError as exc:
                response = {
                    "error": {
                        "kind": "source",
                        "code": exc.code,
                        "message": exc.message,
                        "retryable": exc.retryable,
                    }
                }
            except LocalDecisionError as exc:
                response = {
                    "error": {
                        "kind": "local",
                        "code": exc.code,
                        "message": str(exc),
                        "retryable": False,
                    }
                }
            except Exception:
                traceback.print_exc(file=sys.stderr)
                response = {
                    "error": {
                        "kind": "source",
                        "code": "INTERNAL_ERROR",
                        "message": "Unexpected E03 worker failure.",
                        "retryable": True,
                    }
                }
            connection.send(response)
    except (BrokenPipeError, EOFError, OSError):
        return
    finally:
        connection.close()


class E03WorkerEngine:
    """E03Search-compatible proxy that runs E5/XLM-R/Marian in a spawned child process.

    Calling ``unload()`` (e.g. on MCP idle timeout) terminates and reaps the child,
    returning 100% of PyTorch/allocator RSS to the OS while keeping the MCP parent
    process model-free.
    """

    def __init__(self, index_dir, qa_model_dir, *, model_dir=None, threshold=0, translation_dir=None):
        self.index_dir = index_dir
        self.qa_model_dir = qa_model_dir
        self.model_dir = model_dir
        self.threshold = threshold
        self.translation_dir = translation_dir
        self._context = multiprocessing.get_context("spawn")
        self._lock = threading.Lock()
        self._process = None
        self._connection = None
        self._generation = 0
        self._closed = False

    def stats(self):
        with self._lock:
            return {
                "pid": self._process.pid if self._process else None,
                "alive": bool(self._process and self._process.is_alive()),
                "generation": self._generation,
                "closed": self._closed,
            }

    def _stop_locked(self, *, graceful):
        process, connection = self._process, self._connection
        self._process = self._connection = None
        if process is None:
            return
        try:
            if process.is_alive():
                if graceful and connection is not None:
                    try:
                        connection.send({"operation": "close"})
                    except (BrokenPipeError, EOFError, OSError):
                        pass
                    process.join(_SHUTDOWN_GRACE_SECONDS)
                if process.is_alive():
                    process.terminate()
                    process.join(_SHUTDOWN_GRACE_SECONDS)
                if process.is_alive():
                    process.kill()
            process.join()
        finally:
            if connection is not None:
                connection.close()
            process.close()

    def _ensure_started_locked(self):
        if self._closed:
            raise SourceSearchError("INTERNAL_ERROR", "E03 worker engine is closed.")
        if self._process is not None:
            if self._process.is_alive():
                return
            self._stop_locked(graceful=False)
            raise _internal_error()
        parent_conn = child_conn = process = None
        try:
            parent_conn, child_conn = self._context.Pipe(duplex=True)
            process = self._context.Process(
                target=_e03_worker_main,
                args=(
                    child_conn,
                    self.index_dir,
                    self.qa_model_dir,
                    self.model_dir,
                    self.threshold,
                    self.translation_dir,
                ),
                name="kaynak-arama-e03-worker",
                daemon=True,
            )
            process.start()
        except Exception as exc:
            if parent_conn is not None:
                parent_conn.close()
            if child_conn is not None:
                child_conn.close()
            if process is not None:
                if process.pid is not None:
                    if process.is_alive():
                        process.terminate()
                    process.join()
                process.close()
            raise _internal_error("E03 search worker could not start.") from exc
        child_conn.close()
        self._process, self._connection = process, parent_conn
        self._generation += 1

    def _call(self, payload):
        with self._lock:
            self._ensure_started_locked()
            connection = self._connection
            try:
                connection.send(payload)
                response = connection.recv()
            except (BrokenPipeError, EOFError, OSError) as exc:
                self._stop_locked(graceful=False)
                raise _internal_error() from exc
        if "error" in response:
            err = response["error"]
            if err.get("kind") == "local":
                raise LocalDecisionError(err["code"], err["message"])
            raise SourceSearchError(err["code"], err["message"], err.get("retryable", False))
        return response["result"]

    def search(self, query, *, as_of=None):
        if not isinstance(query, str) or not query.strip():
            raise SourceSearchError("INVALID_QUERY", "Query must be a non-empty string.")
        return self._call({"operation": "search", "query": query, "as_of": as_of})

    def preserve_search(self, query, language="auto", *, as_of=None):
        if language not in ("tr", "en", "auto"):
            raise SourceSearchError("INVALID_ARGUMENTS", "language must be tr, en, or auto.")
        if not isinstance(query, str) or not query.strip():
            raise SourceSearchError("INVALID_QUERY", "Query must be a non-empty string.")
        return self._call({
            "operation": "preserve_search",
            "query": query,
            "language": language,
            "as_of": as_of,
        })

    def unload(self):
        with self._lock:
            self._stop_locked(graceful=True)

    def close(self):
        with self._lock:
            self._closed = True
            self._stop_locked(graceful=True)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
