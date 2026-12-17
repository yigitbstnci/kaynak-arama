# Postmortem: SQLite WAL Shared-Memory Cache Invalidation

## Root Cause
Including the SQLite `-shm` file mtime inside `index_file_signature` caused macOS read-only connections to invalidate in-memory caches on every second call, inflating 5,480-file warm search latency from 38 ms to 453 ms.

## Resolution
Removed `-shm` from `index_file_signature` while retaining the database file header change counter and `-wal` head/tail bytes.
