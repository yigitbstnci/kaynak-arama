"""Adapter behavior and offline model preparation; no model inference or network."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

from kaynak_arama.cli import main
from kaynak_arama.errors import SourceSearchError


class CliTests(unittest.TestCase):
    def invoke(self, argv, service=None):
        output, errors = io.StringIO(), io.StringIO()
        module = service or types.ModuleType("kaynak_arama.service")
        with patch.dict(sys.modules, {"kaynak_arama.service": module}):
            with patch("kaynak_arama.service", module, create=True):
                with redirect_stdout(output), redirect_stderr(errors):
                    code = main(argv)
        return code, json.loads(output.getvalue()), errors.getvalue()

    def test_read_source_forwards_only_index_and_source_id(self):
        module = types.ModuleType("kaynak_arama.service")
        response = {"schema_version": "1.0", "status": "missing"}
        module.read_source = Mock(return_value=response)
        code, payload, errors = self.invoke(["read-source", "--index", "index", "--source-id", "a" * 64], module)
        self.assertEqual((code, payload, errors), (0, response, ""))
        module.read_source.assert_called_once_with("index", "a" * 64)

    def test_real_read_source_is_model_free_for_current_changed_and_missing(self):
        from kaynak_arama.service import build_index

        class FixtureEncoder:
            spec = {"repo": "test/cli-fixture-not-e5", "revision": "v1",
                    "backend": "fixture", "dimension": 2}

            def encode(self, texts, role="document"):
                return [[1.0, 0.0] for _ in texts]

        # Import failures are stronger evidence than checking a preloaded process.
        code = """
import importlib.abc
import sys
class ForbidHeavyImports(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'numpy', 'torch', 'transformers', 'sentence_transformers'} or fullname == 'kaynak_arama.encoder':
            raise AssertionError('Model import forbidden during read-source: ' + fullname)
sys.meta_path.insert(0, ForbidHeavyImports())
from kaynak_arama.cli import main
raise SystemExit(main(sys.argv[1:]))
"""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            archive, index = root / "archive", root / "index"
            archive.mkdir()
            source = archive / "kaynak.md"
            original = "Türkçe kaynak\r\nİkinci satır."
            source.write_bytes(original.encode("utf-8"))
            build_index(archive, index, encoder=FixtureEncoder())
            source_id = hashlib.sha256(b"kaynak.md").hexdigest()
            for state in ("current", "changed", "missing"):
                with self.subTest(state=state):
                    if state == "changed":
                        source.write_bytes("Güncel kaynak".encode("utf-8"))
                    elif state == "missing":
                        source.unlink()
                    result = subprocess.run([sys.executable, "-c", code, "read-source", "--index",
                        str(index), "--source-id", source_id], capture_output=True, encoding="utf-8")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stderr, "")
                    payload = json.loads(result.stdout)
                    self.assertEqual(payload["status"], state)
                    self.assertEqual(payload["text"], original if state == "current" else
                        "Güncel kaynak" if state == "changed" else None)

    def test_search_preserves_shared_result_without_filtering(self):
        module = types.ModuleType("kaynak_arama.service")
        response = {"schema_version": "1.0", "status": "ok", "results": [{"score": -0.1, "match_status": "weak"}]}
        module.search_sources = Mock(return_value=response)
        code, payload, errors = self.invoke(["search", "--index", "index", "--query", "soru", "--model-dir", "model"], module)
        self.assertEqual((code, payload, errors), (0, response, ""))
        module.search_sources.assert_called_once_with("index", "soru", model_dir="model")

    def test_public_read_source_emits_utf8_json_with_ascii_io_environment(self):
        from kaynak_arama.service import build_index

        class FixtureEncoder:
            spec = {"repo": "test/cli-utf8-not-e5", "revision": "1", "dimension": 2}

            def encode(self, texts, role="document"):
                return [[1.0, 0.0] for _ in texts]

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            archive, index = root / "archive", root / "index"
            archive.mkdir()
            original = "Türkçe 🚀\r\nEnglish source."
            (archive / "note.md").write_bytes(original.encode("utf-8"))
            build_index(archive, index, encoder=FixtureEncoder())
            result = subprocess.run(
                [sys.executable, "-B", "-m", "kaynak_arama", "read-source", "--index", str(index),
                 "--source-id", hashlib.sha256(b"note.md").hexdigest()],
                capture_output=True, timeout=30,
                env={**os.environ, "PYTHONIOENCODING": "ascii", "PYTHONDONTWRITEBYTECODE": "1"})
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8"))
            self.assertEqual(result.stderr, b"")
            payload = json.loads(result.stdout.decode("utf-8"))
            self.assertEqual(payload["status"], "current")
            self.assertEqual(payload["text"], original)
            self.assertIn("Türkçe 🚀".encode("utf-8"), result.stdout)

    def test_public_help_emits_utf8_with_ascii_io_environment(self):
        result = subprocess.run([sys.executable, "-B", "-m", "kaynak_arama", "--help"],
            capture_output=True, timeout=30,
            env={**os.environ, "PYTHONIOENCODING": "ascii", "PYTHONDONTWRITEBYTECODE": "1"})
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8"))
        self.assertEqual(result.stderr, b"")
        self.assertIn("Yerel arşivde kaynak dosyalarını bul.", result.stdout.decode("utf-8"))

    def test_failure_diagnostics_emit_utf8_with_ascii_io_environment(self):
        code = '''
from kaynak_arama.cli import main
from kaynak_arama import service
def fail(*args):
    raise RuntimeError("Türkçe 🚀")
service.read_source = fail
raise SystemExit(main(["read-source", "--index", "index", "--source-id", "a" * 64]))
'''
        result = subprocess.run([sys.executable, "-B", "-c", code],
            capture_output=True, timeout=30,
            env={**os.environ, "PYTHONIOENCODING": "ascii", "PYTHONDONTWRITEBYTECODE": "1"})
        self.assertEqual(result.returncode, 3, result.stderr.decode("utf-8"))
        self.assertEqual(json.loads(result.stdout.decode("utf-8"))["error"]["code"], "INTERNAL_ERROR")
        self.assertIn("RuntimeError: Türkçe 🚀", result.stderr.decode("utf-8"))

    def test_index_and_update_forward_archive_and_model_arguments(self):
        for command, name in [("index", "build_index"), ("update", "update_index")]:
            with self.subTest(command=command):
                module = types.ModuleType("kaynak_arama.service")
                function = Mock(return_value={"status": "ok"})
                setattr(module, name, function)
                code, _, _ = self.invoke([command, "--root", "archive", "--index", "index"], module)
                self.assertEqual(code, 0)
                function.assert_called_once_with("archive", "index", model_dir=None)

    def test_invalid_argv_is_json_exit_two(self):
        for argv in [[], ["search", "--index", "index"], ["read-source", "--index", "index", "--source-id", "x", "--model-dir", "model"]]:
            with self.subTest(argv=argv):
                code, payload, _ = self.invoke(argv)
                self.assertEqual(code, 2)
                self.assertEqual(payload["error"]["code"], "INVALID_ARGUMENTS")

    def test_service_errors_have_consistent_json_and_exit_codes(self):
        for error_code, expected in [("INVALID_QUERY", 2), ("INVALID_SOURCE_ID", 2), ("INDEX_NOT_FOUND", 3)]:
            with self.subTest(error_code=error_code):
                module = types.ModuleType("kaynak_arama.service")
                error = SourceSearchError(error_code, "Açık hata", retryable=False)
                module.search_sources = Mock(side_effect=error)
                code, payload, errors = self.invoke(["search", "--index", "index", "--query", "soru"], module)
                self.assertEqual((code, payload, errors), (expected, error.to_dict(), ""))

    def test_unexpected_failure_is_stderr_and_json_exit_three(self):
        module = types.ModuleType("kaynak_arama.service")
        module.search_sources = Mock(side_effect=RuntimeError("örnek bozuk durum"))
        code, payload, errors = self.invoke(["search", "--index", "index", "--query", "soru"], module)
        self.assertEqual(code, 3)
        self.assertEqual(payload["error"]["code"], "INTERNAL_ERROR")
        self.assertIn("RuntimeError", errors)

    def test_nonfinite_success_is_rejected_as_json_error(self):
        module = types.ModuleType("kaynak_arama.service")
        module.search_sources = Mock(return_value={"score": float("nan")})
        code, payload, errors = self.invoke(["search", "--index", "index", "--query", "soru"], module)
        self.assertEqual(code, 3)
        self.assertEqual(payload["error"]["code"], "INTERNAL_ERROR")
        self.assertIn("ValueError", errors)

    def test_service_import_failure_is_json_exit_three(self):
        # A broken installation must not escape the CLI as an unstructured traceback.
        code = ("import sys; import kaynak_arama.cli as cli; "
                "sys.modules['kaynak_arama.service'] = None; "
                "raise SystemExit(cli.main(['search','--index','index','--query','soru']))")
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual(result.returncode, 3)
        self.assertEqual(json.loads(result.stdout)["error"]["code"], "INTERNAL_ERROR")
        self.assertIn("ModuleNotFoundError", result.stderr)

    def test_module_entrypoint_reports_invalid_arguments(self):
        result = subprocess.run([sys.executable, "-m", "kaynak_arama"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["error"]["code"], "INVALID_ARGUMENTS")
        self.assertEqual(result.stderr, "")

    def test_cli_import_does_not_import_model_libraries(self):
        # A fresh process prevents previous tests' imports from hiding eager loading.
        code = ("import sys; import kaynak_arama.cli; "
                "assert not {'torch','transformers','sentence_transformers'} & set(sys.modules)")
        subprocess.run([sys.executable, "-c", code], check=True, capture_output=True, text=True)


class OfflineModelPreparationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "tools" / "prepare_model.py"
        spec = importlib.util.spec_from_file_location("prepare_model_test", path)
        cls.helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.helper)

    def fixture(self, root, payload=b"small verification fixture"):
        model = root / "model"
        model.mkdir()
        manifest = root / "manifest.json"
        manifest.write_text(json.dumps({"repo": "intfloat/multilingual-e5-base", "revision": "a" * 40,
            "files": [{"repository_path": "config.json", "bytes": len(payload),
                       "sha256": hashlib.sha256(payload).hexdigest()}]}), encoding="utf-8")
        return model, manifest

    def test_verify_only_is_read_only_and_never_uses_network(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            model = root / "model"
            model.mkdir()
            payload = b"small verification fixture"
            (model / "config.json").write_bytes(payload)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"repo": "intfloat/multilingual-e5-base", "revision": "a" * 40,
                "files": [{"repository_path": "config.json", "bytes": len(payload),
                           "sha256": hashlib.sha256(payload).hexdigest()}]}))
            before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            with patch.object(self.helper, "urlopen", side_effect=AssertionError("Network forbidden")):
                result = self.helper.prepare_model(model, manifest=manifest)
            self.assertEqual(result["files_verified"], 1)
            self.assertFalse(result["model_loaded"])
            self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})
            (model / "config.json").write_bytes(b"corrupt")
            with patch.object(self.helper, "urlopen", side_effect=AssertionError("Network forbidden")):
                with self.assertRaises(self.helper.PreparationError):
                    self.helper.prepare_model(model, manifest=manifest)
            self.assertEqual((model / "config.json").read_bytes(), b"corrupt")

    def test_missing_model_verification_does_not_create_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"repo": "intfloat/multilingual-e5-base", "revision": "a" * 40,
                "files": [{"repository_path": "config.json", "bytes": 1, "sha256": "a" * 64}]}))
            target = root / "missing"
            with self.assertRaises(self.helper.PreparationError):
                self.helper.prepare_model(target, manifest=manifest)
            self.assertFalse(target.exists())

    def test_manifest_rejects_unpinned_revision_invalid_hash_and_escaping_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            model, manifest = self.fixture(root)
            original = json.loads(manifest.read_text(encoding="utf-8"))
            invalid_specs = [[], {**original, "revision": "main"}, {**original, "files": [None]}]
            for field, value in [("sha256", "missing"), ("bytes", True),
                                 ("repository_path", "../outside"), ("repository_path", "/absolute"),
                                 ("repository_path", "C:/outside"), ("repository_path", ".")]:
                invalid_specs.append({**original, "files": [{**original["files"][0], field: value}]})
            with patch.object(self.helper, "urlopen", side_effect=AssertionError("Network forbidden")):
                for spec in invalid_specs:
                    with self.subTest(spec=spec):
                        manifest.write_text(json.dumps(spec), encoding="utf-8")
                        with self.assertRaises(self.helper.PreparationError):
                            self.helper.prepare_model(model, manifest=manifest, download=True)
            self.assertEqual(list(model.iterdir()), [])

    def test_download_uses_pinned_url_and_verified_atomic_replacement(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            payload = b"verified fixture"
            model, manifest = self.fixture(root, payload)
            (model / "config.json").write_bytes(b"previous invalid artifact")
            with patch.object(self.helper, "urlopen", return_value=io.BytesIO(payload)) as request:
                with redirect_stderr(io.StringIO()):
                    result = self.helper.prepare_model(model, manifest=manifest, download=True)
            self.assertEqual(request.call_args.args[0].full_url,
                "https://huggingface.co/intfloat/multilingual-e5-base/resolve/" + "a" * 40 + "/config.json")
            self.assertEqual((model / "config.json").read_bytes(), payload)
            self.assertEqual(result["downloaded_files"], ["config.json"])
            self.assertEqual(result["downloaded_bytes"], len(payload))
            self.assertEqual(list(model.glob(".download-*")), [])

    def test_failed_download_preserves_existing_file_and_removes_partial_data(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            model, manifest = self.fixture(root, b"verified fixture")
            previous = b"previous invalid artifact"
            (model / "config.json").write_bytes(previous)
            for received in [b"wrong hash data!", b"too much transferred data for this artifact"]:
                with self.subTest(received=received):
                    with patch.object(self.helper, "urlopen", return_value=io.BytesIO(received)):
                        with redirect_stderr(io.StringIO()):
                            with self.assertRaises(self.helper.PreparationError):
                                self.helper.prepare_model(model, manifest=manifest, download=True)
                    self.assertEqual((model / "config.json").read_bytes(), previous)
                    self.assertEqual(list(model.glob(".download-*")), [])

    def test_symlink_destination_is_rejected_before_network(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            model, manifest = self.fixture(root)
            outside = root / "outside"
            outside.write_bytes(b"unchanged")
            try:
                (model / "config.json").symlink_to(outside)
            except OSError as exc:
                self.skipTest(f"Symlink oluşturulamadı: {exc}")
            with patch.object(self.helper, "urlopen", side_effect=AssertionError("Network forbidden")):
                with self.assertRaises(self.helper.PreparationError):
                    self.helper.prepare_model(model, manifest=manifest, download=True)
            self.assertEqual(outside.read_bytes(), b"unchanged")

    def test_prepare_helper_import_does_not_import_model_libraries(self):
        code = ("import runpy, sys; runpy.run_path(sys.argv[1]); "
                "assert not {'torch','transformers','sentence_transformers'} & set(sys.modules)")
        path = Path(__file__).resolve().parents[1] / "tools" / "prepare_model.py"
        subprocess.run([sys.executable, "-c", code, str(path)], check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
