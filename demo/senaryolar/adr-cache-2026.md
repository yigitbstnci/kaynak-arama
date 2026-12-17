---
title: ADR-014 Signature-Verified Snapshot and Catalog Caches (2026)
subject: caching-architecture
document_date: 2026-08-15
valid_from: 2026-09-01
supersedes:
  - senaryolar/adr-cache-2025.md
---
# ADR-014 Signature-Verified Snapshot and Catalog Caches (2026)

## Decision
Replace TTL caching with `(index_file_signature, published_snapshot_id)` validation using a thread-safe `SnapshotCache` for vector scoring and a model-free `CatalogCache` for `read_source`.

## Consequences
Stale reads are prevented immediately after `update_index` while warm `read_source` latency stays under 10 ms even at 5,480 indexed files.
