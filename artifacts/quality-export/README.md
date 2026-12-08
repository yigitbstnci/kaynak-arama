# Portable quality evidence

JSON/JSONL values and row order are preserved; project/model path prefixes are replaced by labels. Operational originals remain unchanged in the local `artifacts/quality/` tree. The `export-catalog.json` maps each original file hash to its published copy hash. Hash fields inside copied artifacts still identify the ORIGINAL files; they were not silently rewritten.

These reading copies are not executable freeze inputs. Reproduce with a new operational calibrate → freeze → evaluate run using the published protocol, data, model and code identities. SQLite indexes and working corpus copies are excluded.
