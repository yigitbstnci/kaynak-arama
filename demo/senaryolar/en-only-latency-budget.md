# Interactive Search Latency Budget

## Targets
For archives up to 5,000 Markdown and plain-text notes on a laptop CPU:
- Warm core E5 retrieval (`search_sources`): p95 under 50 ms.
- Model-free `read_source` with `CatalogCache`: p95 under 15 ms.
- Full E03 extractive QA (`E5 + XLM-R`): median under 400 ms on short-to-medium documents.
