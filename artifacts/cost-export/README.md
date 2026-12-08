# Portable P07 cost evidence

Only an operational run marked complete is exported. Metadata local path prefixes become placeholders; query/excerpt/text fields, CLI --query arguments, numeric values and JSON/JSONL row/result order are preserved. Raw evidence remains unchanged. SQLite indexes/WAL/SHM, copied corpora and model weights are excluded.

export-catalog.json maps each raw-relative file and raw SHA256/byte count to its exported relative file and exported SHA256/byte count. Hash fields INSIDE evidence still identify the ORIGINAL RAW artifacts. Resolve them through records.raw_sha256; external P05/platform references use their existing public catalogs. The catalog is not self-hashed. Metadata-only path redaction can make raw/export hashes differ.

These are reading copies, not executable freeze inputs. Preserve the measured/estimated distinction, 50-query percentiles versus matched 15-query mean, unavailable physical I/O and sampled single-PID RSS limits. Reproduction requires new operational artifacts from the published product, model, data, dependencies and protocol.
