# Local CPU-Only Execution Policy

## Scope
All default search, indexing, and extractive QA workflows must run on standard laptop CPUs (Apple Silicon ARM64, Windows x64, and Linux x64) without requiring an NVIDIA GPU or CUDA toolkit.

## Thread Budget
PyTorch intra-op threads default to 4 via `KAYNAK_ARAMA_THREADS`, and inter-op threads are fixed to 1 to avoid thread oversubscription on desktop machines.
