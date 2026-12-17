# Vega Protocol — Acceptance Specification

## Mandatory Gates
1. Retrieval quality: Hit@5 of at least 90% (54/60) on the frozen 60-query mixed evaluation split.
2. Integrity: zero broken local links and 100% SHA-256 checksum match on pinned model weights.
3. Provenance: every quoted span must match exact Unicode start/end offsets in the indexed snapshot.
