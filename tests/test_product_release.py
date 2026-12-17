"""v1.0.0 product release tests: config paths, read-only connect, progress, demo, and links."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import hashlib
from importlib import resources
import io
import json
import os
from pathlib import Path
import re
import tempfile
import tomllib
import unittest
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

from kaynak_arama import __version__, assets, service
from kaynak_arama.evidence import app, config as cfg, integrations
from fakes import FixtureEncoder

ROOT = Path(__file__).resolve().parents[1]


class ConfigPathTests(unittest.TestCase):
    def test_default_config_path_uses_user_home_and_respects_overrides(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("KAYNAK_ARAMA_CONFIG", None)
            self.assertEqual(cfg.config_path(), (Path.home() / ".kaynak-arama" / "config.json").resolve())
        with tempfile.TemporaryDirectory() as folder:
            custom = Path(folder).resolve() / "custom.json"
            with patch.dict(os.environ, {"KAYNAK_ARAMA_CONFIG": str(custom)}):
                self.assertEqual(cfg.config_path(), custom)
            explicit = Path(folder).resolve() / "explicit.json"
            with patch.dict(os.environ, {"KAYNAK_ARAMA_CONFIG": str(custom)}):
                self.assertEqual(cfg.config_path(str(explicit)), explicit)


class ReadOnlyConnectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="kaynak-connect-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.archive = self.base / "notes"
        self.archive.mkdir()
        (self.archive / "a.md").write_text("# Not\nAtlas PostgreSQL kullanır.\n", encoding="utf-8")
        self.index = self.base / "index"
        service.build_index(self.archive, self.index, encoder=FixtureEncoder())
        self.config = self.base / "data" / "config.json"
        app.save_config(
            self.config,
            {
                "schema_version": 1,
                "archive_root": str(self.archive),
                "index_dir": str(self.index),
                "e5_model_dir": str(self.base / "e5"),
                "qa_model_dir": str(self.base / "qa"),
            },
        )

    def test_connect_all_clients_and_platforms_without_modifying_files(self):
        project = self.base / "my-project"
        project.mkdir()
        for platform_name, claude_expect, vscode_expect in (
            ("darwin", "Library/Application Support/Claude/claude_desktop_config.json", "Library/Application Support/Code/User/mcp.json"),
            ("win32", r"%APPDATA%\Claude\claude_desktop_config.json", r"%APPDATA%\Code\User\mcp.json"),
            ("linux", ".config/Claude/claude_desktop_config.json", ".config/Code/User/mcp.json"),
        ):
            claude = integrations.connect_config("claude-desktop", self.config, platform_name=platform_name)
            self.assertEqual(claude["schema_version"], "connect-1")
            self.assertFalse(claude["files_modified"])
            self.assertEqual(claude["scope"], "user")
            self.assertIn(claude_expect, claude["target_path"])
            self.assertIn("mcpServers", json.loads(claude["snippet"]))

            vscode = integrations.connect_config("vscode", self.config, platform_name=platform_name)
            self.assertIn(vscode_expect, vscode["target_path"])
            parsed_vs = json.loads(vscode["snippet"])
            self.assertEqual(parsed_vs["servers"]["kaynak-arama"]["type"], "stdio")

        for client, suffix in (
            ("cursor", Path(".cursor/mcp.json")),
            ("codex", Path(".codex/config.toml")),
            ("vscode", Path(".vscode/mcp.json")),
        ):
            scoped = integrations.connect_config(client, self.config, project=project)
            self.assertEqual(scoped["scope"], "project")
            self.assertEqual(Path(scoped["target_path"]), project / suffix)
            self.assertFalse((project / suffix).exists())
            if client == "codex":
                parsed = tomllib.loads(scoped["snippet"])
                self.assertIn("kaynak-arama", parsed["mcp_servers"])

        with self.assertRaises(app.SetupError):
            integrations.connect_config("claude-desktop", self.config, project=project)

        self.assertEqual(list(project.iterdir()), [])

    def test_connect_cli_json_and_human_output(self):
        out_json = io.StringIO()
        with redirect_stdout(out_json):
            code = app.main(["--config", str(self.config), "--json", "connect", "cursor"])
        self.assertEqual(code, 0)
        payload = json.loads(out_json.getvalue())
        self.assertEqual(payload["client"], "cursor")
        self.assertFalse(payload["files_modified"])

        out_text = io.StringIO()
        with redirect_stdout(out_text):
            code = app.main(["--config", str(self.config), "connect", "vscode"])
        self.assertEqual(code, 0)
        text = out_text.getvalue()
        self.assertIn("Hedef dosya:", text)
        self.assertIn("Hiçbir harici dosya değiştirilmedi", text)
        self.assertIn('"servers"', text)


class DownloadProgressAndDemoTests(unittest.TestCase):
    def test_download_emits_progress_to_stderr_and_not_stdout(self):
        payload = b"x" * 2048
        spec = {"repo": "intfloat/multilingual-e5-base", "revision": "a" * 40}
        entry = {
            "repository_path": "tokenizer.json",
            "bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        }

        class FakeResponse(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.close()

        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "tokenizer.json"
            stdout, stderr = io.StringIO(), io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                written = assets._download(spec, entry, target, opener=lambda req, timeout=180: FakeResponse(payload))
            self.assertEqual(written, len(payload))
            self.assertEqual(stdout.getvalue(), "")
            self.assertIn("[indir] tokenizer.json:", stderr.getvalue())
            self.assertIn("%100", stderr.getvalue())

    def test_packaged_demo_has_original_notes_and_works_without_fixtures_dir(self):
        examples = resources.files("kaynak_arama").joinpath("examples")
        md_files = sorted(item.name for item in examples.iterdir() if item.is_file() and item.name.endswith(".md"))
        self.assertGreaterEqual(len(md_files), 6)
        self.assertEqual(__version__, "1.0.0")
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder).resolve()
            config_file = base / ".kaynak-arama" / "config.json"

            def fake_prepare(directory, **kwargs):
                return {"status": "verified", "model_dir": str(directory)}

            def fake_build(root, index_dir, **kwargs):
                return service.build_index(root, index_dir, encoder=FixtureEncoder())

            result = cfg.setup(
                config_file,
                demo=True,
                prepare_fn=fake_prepare,
                build_index_fn=fake_build,
            )
            self.assertEqual(result["status"], "ready")
            self.assertEqual(Path(result["archive_root"]), config_file.parent / "demo")
            self.assertGreaterEqual(len(list((config_file.parent / "demo").glob("*.md"))), 6)


class MarkdownLinkIntegrityTests(unittest.TestCase):
    def test_all_local_markdown_links_resolve(self):
        ignored_dirs = {".git", ".venv", ".venv-e03", ".agents", ".codex", ".kaynak-arama", "build", "dist"}
        documents = []
        for path in ROOT.rglob("*.md"):
            if any(part in ignored_dirs for part in path.relative_to(ROOT).parts):
                continue
            documents.append(path)
        self.assertGreater(len(documents), 0)
        broken = []
        for document in sorted(documents):
            text = document.read_text(encoding="utf-8")
            text = re.sub(r"(?ms)^\s*(```|~~~).*?^\s*\1\s*$", "", text)
            for raw in re.findall(r"\]\(([^)]+)\)", text):
                target = raw.strip()
                if not target:
                    continue
                if target.startswith("<") and ">" in target:
                    target = target[1:target.index(">")]
                else:
                    target = target.split(maxsplit=1)[0]
                parsed = urlsplit(target)
                if parsed.scheme or parsed.netloc or not parsed.path:
                    continue
                resolved = (document.parent / unquote(parsed.path)).resolve()
                if not resolved.exists():
                    broken.append(f"{document.relative_to(ROOT)} -> {raw}")
        self.assertEqual(broken, [], "Kırık yerel Markdown bağlantıları:\n" + "\n".join(broken))


if __name__ == "__main__":
    unittest.main()
