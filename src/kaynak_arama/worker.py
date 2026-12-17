"""A lazy, reusable search process; the owning process stays model-free.

Only this module's spawned child imports the encoder and executes the complete
shared search operation. ``read_source`` remains a direct service operation.
The Pipe connects only this parent and its trusted child, never an MCP peer.
"""
from __future__ import annotations

import math
import multiprocessing
import os
import sys
import threading
import time
import traceback

from .errors import SourceSearchError


# This bounds cooperative *shutdown*, not a search or model-loading operation.
_SHUTDOWN_GRACE_SECONDS = 1.0


def _internal_error(message="Search worker exited or could not communicate."):
    return SourceSearchError("INTERNAL_ERROR", message, retryable=True)


class _LazyEncoder:
    """Obtain one encoder only when the shared service actually needs it."""

    def __init__(self, model_dir, factory):
        self._model_dir = model_dir
        self._factory = factory
        self._encoder = None

    def _get(self):
        if self._encoder is None:
            if self._factory is None:
                from .encoder import get_encoder
                self._encoder = get_encoder(self._model_dir)
            else:
                self._encoder = self._factory()
        return self._encoder

    @property
    def spec(self):
        return getattr(self._get(), "spec", None)

    @property
    def last_truncated(self):
        return getattr(self._get(), "last_truncated", 0)

    def encode(self, texts, role="document"):
        return self._get().encode(texts, role=role)


def _worker_main(connection, index_dir, model_dir, encoder_factory):
    # Redirect both Python prints and native-library writes before importing
    # service/model code. The parent's stdout is reserved for the MCP protocol.
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    try:
        from .service import SnapshotCache, search_with_snapshot
        encoder = _LazyEncoder(model_dir, encoder_factory)
        snapshot_cache = SnapshotCache()
        while True:
            try:
                message = connection.recv()
            except EOFError:
                return
            if message["operation"] == "close":
                return
            try:
                result, _ = search_with_snapshot(
                    index_dir, message["query"], encoder=encoder, snapshot_cache=snapshot_cache)
                response = {"result": result}
            except SourceSearchError as exc:
                response = {"error": {"code": exc.code, "message": exc.message,
                                      "retryable": exc.retryable}}
            except Exception:
                traceback.print_exc(file=sys.stderr)
                response = {"error": {"code": "INTERNAL_ERROR",
                                      "message": "Unexpected search worker failure.",
                                      "retryable": True}}
            connection.send(response)
    except (BrokenPipeError, EOFError, OSError):
        # The owner closed the session; there is no external recipient to notify.
        return
    finally:
        connection.close()


class WorkerManager:
    """Serialize searches in one spawned worker and retire it after idle time.

    ``encoder_factory`` is a zero-argument, spawn-picklable test seam. Production
    uses the pinned encoder. No factory, model import, child process, or watcher
    is created until a valid search. Close the manager at session shutdown.
    ``stats`` is diagnostic state, not part of the product response schema.
    """

    def __init__(self, index_dir, model_dir=None, idle_timeout=300, *, encoder_factory=None):
        if (isinstance(idle_timeout, bool) or not isinstance(idle_timeout, (int, float))
                or not math.isfinite(idle_timeout) or idle_timeout <= 0):
            raise ValueError("idle_timeout must be a finite positive number of seconds.")
        self._index_dir = index_dir
        self._model_dir = model_dir
        self._idle_timeout = float(idle_timeout)
        self._encoder_factory = encoder_factory
        self._context = multiprocessing.get_context("spawn")
        self._condition = threading.Condition()
        self._search_lock = threading.Lock()
        self._process = None
        self._connection = None
        self._watcher = None
        self._closed = False
        self._active = False
        self._pending_requests = 0
        self._last_completion = None
        self._generation = 0

    def stats(self):
        """Return model-free state; observing it never starts or refreshes work."""
        with self._condition:
            return {"pid": self._process.pid if self._process else None,
                    "alive": bool(self._process and self._process.is_alive()),
                    "active": self._active, "pending_requests": self._pending_requests,
                    "last_completion": self._last_completion,
                    "generation": self._generation, "closed": self._closed,
                    "idle_timeout": self._idle_timeout}

    def _stop_locked(self, *, graceful):
        """Retire the child while holding the state lock, and reap it fully."""
        process, connection = self._process, self._connection
        self._process = self._connection = None
        if process is None:
            return
        try:
            if process.is_alive():
                if graceful:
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
            connection.close()
            process.close()

    def _start_locked(self):
        if self._process is not None:
            if self._process.is_alive():
                return
            self._stop_locked(graceful=False)
            # Never replay a query silently after observing a worker crash.
            raise _internal_error()
        parent_connection = child_connection = process = None
        try:
            parent_connection, child_connection = self._context.Pipe(duplex=True)
            process = self._context.Process(
                target=_worker_main,
                args=(child_connection, self._index_dir, self._model_dir, self._encoder_factory),
                name="kaynak-arama-search", daemon=True)
            process.start()
        except Exception as exc:
            if parent_connection is not None:
                parent_connection.close()
            if child_connection is not None:
                child_connection.close()
            # A spawn/pickling/open failure is an operational worker error.
            if process is not None:
                if process.pid is not None:
                    if process.is_alive():
                        process.terminate()
                    process.join()
                process.close()
            raise _internal_error("Search worker could not start.") from exc
        child_connection.close()
        self._process, self._connection = process, parent_connection
        self._generation += 1
        if self._watcher is None:
            self._watcher = threading.Thread(target=self._watch_idle,
                                             name="kaynak-arama-idle", daemon=True)
            self._watcher.start()

    def _watch_idle(self):
        with self._condition:
            while not self._closed:
                if (self._process is None or self._pending_requests
                        or self._last_completion is None):
                    self._condition.wait()
                    continue
                remaining = self._idle_timeout - (time.monotonic() - self._last_completion)
                if remaining > 0:
                    self._condition.wait(remaining)
                    continue
                self._stop_locked(graceful=True)

    def search(self, query):
        """Run the entire shared search in the child, retaining its encoder."""
        with self._condition:
            if self._closed:
                raise SourceSearchError("INTERNAL_ERROR", "Search worker manager is closed.")
            # Validate before IPC, including non-picklable invalid arguments.
            if not isinstance(query, str) or not query.strip():
                raise SourceSearchError("INVALID_QUERY", "Query must be a non-empty string.")
            self._pending_requests += 1
            self._condition.notify_all()
        try:
            with self._search_lock:
                try:
                    with self._condition:
                        if self._closed:
                            raise SourceSearchError("INTERNAL_ERROR", "Search worker manager is closed.")
                        self._active = True
                        self._start_locked()
                        connection = self._connection
                    try:
                        connection.send({"operation": "search", "query": query})
                        response = connection.recv()
                    except (BrokenPipeError, EOFError, OSError) as exc:
                        with self._condition:
                            self._stop_locked(graceful=False)
                        raise _internal_error() from exc
                    if "error" in response:
                        error = response["error"]
                        raise SourceSearchError(error["code"], error["message"], error["retryable"])
                    return response["result"]
                finally:
                    with self._condition:
                        self._active = False
                        self._last_completion = time.monotonic()
                        self._condition.notify_all()
        finally:
            with self._condition:
                # Every accepted request completes here, including core errors.
                self._pending_requests -= 1
                self._condition.notify_all()

    def close(self):
        """End the session, stopping even active work on explicit shutdown."""
        with self._condition:
            if not self._closed:
                self._closed = True
                self._stop_locked(graceful=not self._active)
                self._condition.notify_all()
            watcher = self._watcher
        if watcher is not None and watcher is not threading.current_thread():
            watcher.join()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
