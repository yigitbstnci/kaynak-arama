# Kaynak Arama Operations Handbook

## 1. Index Lifecycle
The persistent SQLite index stores normalized documents, metadata declarations, and L2-normalized float32 embeddings in a single WAL-mode database.

### 1.1 Snapshot Isolation
Every build or update publishes a new `snapshot_id` atomically inside a `BEGIN IMMEDIATE` transaction. Concurrent readers either observe the complete previous snapshot or the complete new snapshot.

### 1.2 Fast Snapshot Detection
Cache hits validate `(index_file_signature, published_snapshot_id)` using a single 64-byte `snapshot_id` metadata row rather than parsing the full vector hash manifest.

## 2. MCP Worker Architecture
Production MCP servers isolate PyTorch and Transformer models inside a spawned child process whose `stdout` is redirected to `stderr`.

### 2.1 Idle Memory Reclamation
After 300 seconds without a model call, the parent MCP server gracefully retires and reaps the child worker, returning over 1.8 GiB of model RSS back to the operating system while keeping model-free tools such as `read_source` and `get_search_session` instant.

## 3. Disaster Recovery
If a local SQLite index becomes corrupted or incompatible after a format upgrade, the original user archive is never modified. Running `python3 calistir.py index` rebuilds a fresh verified snapshot directly from the archive files.
