"""Portable setup contracts; controlled models here, real model delivery checked separately."""
from contextlib import redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from kaynak_arama import service
from kaynak_arama.assets import PreparationError, _load_spec, _manifest_path, prepare_model
from kaynak_arama.evidence import app
from kaynak_arama.evidence.search import E03Search
from fakes import FixtureEncoder, FixtureQA

ROOT = Path(__file__).resolve().parents[1]


class PortableSetupTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="kaynak-portable-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.archive = self.base / "Türkçe arşiv"
        self.archive.mkdir()
        (self.archive / "a.md").write_bytes("Ayşe Mira şirketinde çalışıyor.\r\n".encode())
        (self.archive / "b.md").write_bytes("Mira 2010 yılında kuruldu.\r\n".encode())
        self.index = self.base / "index"
        self.config = self.base / "data" / "config.json"
        self.encoder = FixtureEncoder()
        service.build_index(self.archive, self.index, encoder=self.encoder)
        self.settings = {"schema_version": 1, "archive_root": str(self.archive), "index_dir": str(self.index),
                         "e5_model_dir": str(self.base / "e5"), "qa_model_dir": str(self.base / "qa")}
        app.save_config(self.config, self.settings)

    def test_packaged_search_returns_expected_contract_without_experiment_import(self):
        packaged = E03Search(self.index, "unused", encoder=self.encoder, scorer=FixtureQA()).search("Tarih?")
        self.assertEqual(packaged["status"], "ok")
        self.assertEqual(packaged["query"], "Tarih?")
        self.assertEqual(packaged["decision"], "sufficient_evidence")
        self.assertEqual(packaged["best_answer"]["text"], "2010")
        self.assertEqual(len(packaged["results"]), 2)
        self.assertFalse(packaged["semantic_evidence_verified"])

    def test_model_manifests_are_packaged_with_both_pinned_revisions(self):
        for name, repo in (("e5", "intfloat/multilingual-e5-base"), ("qa", "deepset/xlm-roberta-base-squad2")):
            spec = _load_spec(_manifest_path(name))
            self.assertEqual(spec["repo"], repo)
            self.assertTrue(all(item["sha256"] and item["bytes"] > 0 for item in spec["files"]))
        with self.assertRaises(PreparationError):
            prepare_model(self.base / "missing", model="qa")

    def test_agent_config_keeps_virtual_environment_executable_and_absolute_config(self):
        python = str(self.base / "venv space/bin/python")
        with patch.object(app.sys, "executable", python):
            result = app.agent_config(self.config)["mcpServers"]["kaynak-arama"]
        self.assertEqual(result["command"], python)
        self.assertEqual(result["args"], ["-B", "-m", "kaynak_arama.evidence.app", "--config", str(self.config), "mcp"])

    def test_codex_toml_keeps_windows_unicode_paths_and_observation_budget(self):
        server = {"command": r"C:\Users\Kişi\venv space\Scripts\python.exe",
                  "args": ["-B", "-m", "kaynak_arama.evidence.app", "--config", r"C:\Proje\config.json", "mcp"]}
        with patch.object(app, "agent_config", return_value={"mcpServers": {"kaynak-arama": server}}):
            parsed = tomllib.loads(app.codex_config(self.config))["mcp_servers"]["kaynak-arama"]
        self.assertEqual(parsed["command"], server["command"])
        self.assertEqual(parsed["args"], server["args"])
        self.assertEqual(parsed["tool_timeout_sec"], 600.0)

    def test_skill_is_project_scoped_idempotent_and_preserves_existing_changes(self):
        project = self.base / "agent project"
        project.mkdir()
        first = app.install_skill(project, self.config)
        target = Path(first["skill"])
        self.assertTrue(target.is_relative_to(project / ".agents/skills"))
        self.assertIn(str(self.config), target.read_text(encoding="utf-8"))
        self.assertEqual(app.install_skill(project, self.config)["status"], "already_installed")
        target.write_text("User-owned skill\n")
        with self.assertRaises(app.SetupError):
            app.install_skill(project, self.config)
        self.assertEqual(target.read_text(encoding="utf-8"), "User-owned skill\n")
        self.assertEqual(app.install_skill(project, self.config, replace=True)["status"], "installed")

    def test_setup_reconfiguration_keeps_old_index_and_backs_up_configuration(self):
        def prepared(directory, **kwargs):
            return {"status": "verified", "model_dir": str(directory)}
        original_build = service.build_index
        def build(root, index, **kwargs):
            return original_build(root, index, encoder=self.encoder)
        with patch.object(app, "prepare_model", side_effect=prepared), patch.object(app.service, "build_index", side_effect=build):
            first = app.setup(self.config, archive=self.archive, e5_model_dir=self.base / "e5", qa_model_dir=self.base / "qa")
            old = app.load_config(self.config)
            other = self.base / "other archive"
            other.mkdir()
            (other / "new.txt").write_text("A different source")
            with self.assertRaises(app.SetupError):
                app.setup(self.config, archive=other)
            self.assertEqual(app.load_config(self.config), old)
            second = app.setup(self.config, archive=other, reconfigure=True)
        self.assertNotEqual(app.load_config(self.config)["index_dir"], old["index_dir"])
        self.assertTrue(Path(old["index_dir"]).is_dir())
        backups = list((self.config.parent / "previous-configs").glob("*.json"))
        self.assertTrue(any(json.loads(p.read_text(encoding="utf-8")) == old for p in backups))
        self.assertEqual(first["status"], second["status"])
        self.assertEqual(app.load_config(self.config)["e5_model_dir"], old["e5_model_dir"])
        self.assertEqual(app.load_config(self.config)["qa_model_dir"], old["qa_model_dir"])

    def test_demo_does_not_overwrite_a_modified_source(self):
        demo = self.config.parent / "demo"
        demo.mkdir(parents=True)
        from importlib.resources import files
        source = next(item for item in files("kaynak_arama").joinpath("examples").iterdir() if item.is_file())
        target = demo / source.name
        target.write_text("Personal modification")
        with self.assertRaises(app.SetupError):
            app.setup(self.config, demo=True)
        self.assertEqual(target.read_text(encoding="utf-8"), "Personal modification")

    def test_doctor_flags_old_package_missing_archive_and_incompatible_preserve(self):
        self.settings.update(archive_root=str(self.base / "fixtures"),
                             translation_model_dir=str(self.base / "translation"))
        app.save_config(self.config, self.settings)
        versions = {"kaynak-arama": "0.4.0", "torch": "2.16.0+cpu"}
        with patch("kaynak_arama.evidence.config.metadata.version",
                   side_effect=lambda name: versions.get(name, "1.0.0")):
            report = app.doctor(self.config)
        checks = {entry["name"]: entry for entry in report["checks"]}
        self.assertEqual(checks["kaynak-arama"]["status"], "mismatch")
        self.assertEqual(checks["preserve_runtime"]["status"], "incompatible")
        self.assertIn("--reconfigure", checks["archive"]["message"])
        self.assertEqual(app.load_config(self.config), self.settings)

    def test_missing_config_doctor_is_actionable_and_does_not_load_models(self):
        with patch.object(app, "E03Search", side_effect=AssertionError("Model must not load")):
            body = app.doctor(self.base / "absent.json")
        self.assertEqual(body["status"], "setup_required")
        self.assertFalse(body["model_loaded"])
        self.assertIn("kurulum", body["checks"][-1]["message"].lower())

    def test_valid_json_with_wrong_shape_is_an_actionable_setup_error(self):
        for value in ([], None, "text", 17, True):
            with self.subTest(value=value):
                self.config.write_text(json.dumps(value))
                with self.assertRaises(app.SetupError):
                    app.load_config(self.config)
                self.assertEqual(app.doctor(self.config)["status"], "setup_required")

    def test_skill_refuses_parent_or_file_links_even_with_replace(self):
        outside = self.base / "outside"
        outside.mkdir()
        project = self.base / "linked project"
        project.mkdir()
        try:
            (project / ".agents").symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("This OS does not permit creating symlink fixtures")
        with self.assertRaises(app.SetupError):
            app.install_skill(project, self.config)
        self.assertEqual(list(outside.iterdir()), [])
        (project / ".agents").unlink()
        app.install_skill(project, self.config)
        skill = project / ".agents/skills/kaynak-arama/SKILL.md"
        skill.unlink()
        protected = outside / "keep.md"
        protected.write_text("Keep this user file")
        skill.symlink_to(protected)
        with self.assertRaises(app.SetupError):
            app.install_skill(project, self.config, replace=True)
        self.assertEqual(protected.read_text(encoding="utf-8"), "Keep this user file")

    def test_cli_status_codes_and_config_errors_are_not_answers(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = app.main(["--config", str(self.base / "absent.json"), "--json", "search", "Q"])
        self.assertEqual(code, 3)
        self.assertEqual(json.loads(buffer.getvalue())["status"], "error")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = app.main(["--config", str(self.base / "absent.json"), "--json", "doctor"])
        self.assertEqual(code, 2)

    def test_installer_drops_inherited_python_path_and_does_not_install_on_check(self):
        spec = importlib.util.spec_from_file_location("portable_installer", ROOT / "kurulum.py")
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        with patch.dict(os.environ, {"PYTHONPATH": "/old/environment", "PYTHONHOME": "/old/home"}):
            environment = installer.child_environment()
        self.assertNotIn("PYTHONPATH", environment)
        self.assertNotIn("PYTHONHOME", environment)
        buffer = io.StringIO()
        with patch.object(installer.venv, "EnvBuilder", side_effect=AssertionError("Must not create a venv")), redirect_stdout(buffer):
            code = installer.main(["--check"])
        self.assertEqual(code, 0)
        self.assertFalse(json.loads(buffer.getvalue())["installation_performed"])

    def test_package_import_stays_model_free(self):
        result = subprocess.run([sys.executable, "-B", "-c", "import sys; import kaynak_arama.evidence.app; assert not {'torch','transformers','numpy'} & sys.modules.keys()"],
                                cwd=self.base, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_installer_selects_official_cpu_torch_and_respects_offline_wheelhouse(self):
        spec = importlib.util.spec_from_file_location("portable_installer_cpu", ROOT / "kurulum.py")
        installer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(installer)
        for system in ("linux", "win32"):
            plan = installer.install_commands("venv-python", ROOT, system=system)
            self.assertEqual(len(plan), 2)
            self.assertEqual(plan[0][-3:], ["torch>=2.5,<3", "--index-url", "https://download.pytorch.org/whl/cpu"])
            self.assertEqual(plan[1][-1], str(ROOT))
            preserve_plan = installer.install_commands("venv-python", ROOT, system=system, preserve=True)
            self.assertEqual(preserve_plan[0][-3], "torch>=2.6,<2.16")
            self.assertEqual(preserve_plan[1][-1], str(ROOT) + "[preserve]")
            offline = installer.install_commands("venv-python", ROOT, system=system, wheelhouse=self.base)
            self.assertEqual(len(offline), 1)
            self.assertIn("--no-index", offline[0])
            self.assertNotIn("--index-url", offline[0])
        self.assertEqual(len(installer.install_commands("venv-python", ROOT, system="darwin")), 1)


if __name__ == "__main__":
    unittest.main()
