# Kaynak Arama

[Türkçe](README.md) · [English](README.en.md)

**Kaynak Arama** is a local-first semantic source search tool (CLI & MCP) for Turkish and English Markdown (`.md`) and plain text (`.txt`) archives. Ask a question in Turkish or English, retrieve up to five distinct source files with verified verbatim quotes, SHA-256 freshness checks, optional temporal validity (`--as-of`), and a local extractive answer candidate — completely offline after initial model download, with no API keys required.

## Highlights

- **Cross-lingual TR/EN retrieval:** Persistent SQLite vector index powered by `intfloat/multilingual-e5-base`.
- **Verifiable evidence:** Exact Unicode quote offsets (`text[start:end] == quote`), raw file SHA-256 digests, and local extractive QA (`deepset/xlm-roberta-base-squad2`) with abstention. Low-scoring candidates are never hidden.
- **Temporal validity (`--as-of`):** Optional YAML frontmatter or sidecar metadata distinguishes `active`, `future`, `expired`, `superseded`, and `unknown` documents.
- **Optional Preserve bilingual search:** Preserves original abstention decisions while adding local Turkish-to-English fallback retrieval ([docs/PRESERVE.md](docs/PRESERVE.md)).
- **MCP server & read-only `connect` helper:** Works with Claude Desktop, Cursor, Codex, and VS Code without mutating external config files ([AGENT_KURULUM.md](AGENT_KURULUM.md)).

## Quick Start

Requires **Python 3.12 or 3.13**. First-time setup downloads two pinned open models (~2.25 GB total) verified by SHA-256; all searches run offline afterward.

### Option 1: Install as a Python CLI (`pipx` / `uv` / `pip`)

```sh
pipx install "git+https://github.com/yigitbstnci/kaynak-arama.git"
# or with uv:
uv tool install "git+https://github.com/yigitbstnci/kaynak-arama.git"
```

Global CLI installs store config, models, and indexes under `~/.kaynak-arama/` by default (override with `--config` or `KAYNAK_ARAMA_CONFIG`):

```sh
kaynak-arama setup --demo --download-models
kaynak-arama search "Which database did Atlas choose in 2025?"
```

### Option 2: Portable folder-local installer

Clone the repository or unpack a release ZIP archive and run inside the folder (creates an isolated `.venv` and `.kaynak-arama` in place):

```sh
# macOS / Linux
python3 kurulum.py --demo --yes
python3 calistir.py search "Which database did Atlas choose in 2025?"
```

```powershell
# Windows PowerShell
py -3.13 kurulum.py --demo --yes
py -3.13 calistir.py search "Which database did Atlas choose in 2025?"
```

## Search Your Own Notes

```sh
kaynak-arama setup --archive "/path/to/your/notes" --reconfigure
kaynak-arama search "Why did we change our backup encryption key rotation?"
```

After adding, editing, or deleting notes, run an incremental update:

```sh
kaynak-arama update
```

Query with an explicit validity date:

```sh
kaynak-arama --json search "Which database does Atlas use?" --as-of 2027-01-01
```

## Connect to MCP Clients

Generate the exact target config path and pasteable JSON/TOML snippet for your OS without modifying any external files:

```sh
kaynak-arama connect claude-desktop
kaynak-arama connect cursor --project "/path/to/project"
kaynak-arama connect codex
kaynak-arama connect vscode --project "/path/to/project"
```

## Roadmap (v1.1+)

- `.pdf` and `.docx` document support
- Local Web UI (`127.0.0.1`) for non-terminal users
- Multi-archive profiles and automatic file watching (`watch`)
- Optional Apple Silicon (MPS) and CUDA acceleration with CPU fallback

## License & Attribution

Licensed under the [MIT License](LICENSE). Third-party runtime model licenses and attributions are documented in [NOTICE](NOTICE). See [CHANGELOG.md](CHANGELOG.md) and [CONTRIBUTING.md](CONTRIBUTING.md) for release notes and development guidelines.
