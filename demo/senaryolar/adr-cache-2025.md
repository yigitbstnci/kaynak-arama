---
title: ADR-010 Basic In-Memory Dict Cache (2025)
subject: caching-architecture
document_date: 2025-02-01
valid_from: 2025-02-01
---
# ADR-010 Basic In-Memory Dict Cache (2025)

## Decision
Keep a process-local dictionary cache with a fixed 60-second TTL and no SQLite file signature verification.
