#!/usr/bin/env python3
"""Project-local installer. Requires Python 3.12/3.13; no global packages or agent settings."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import venv


def python_in(directory):
    return directory / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def child_environment():
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1",
           "HF_HUB_DISABLE_TELEMETRY": "1", "TOKENIZERS_PARALLELISM": "false"}
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    return env


def install_commands(executable, root, *, wheelhouse=None, system=None, preserve=False):
    system = sys.platform if system is None else system
    common = [str(executable), "-B", "-m", "pip", "install", "--disable-pip-version-check", "--upgrade"]
    commands = []
    if not wheelhouse and system in {"linux", "win32"}:
        torch_spec = "torch>=2.6,<2.16" if preserve else "torch>=2.5,<3"
        commands.append([*common, torch_spec, "--index-url", "https://download.pytorch.org/whl/cpu"])
    project = list(common)
    if wheelhouse:
        project.extend(["--no-index", "--find-links", str(Path(wheelhouse).expanduser().resolve())])
    target = str(root) + ("[preserve]" if preserve else "")
    project.append(target)
    commands.append(project)
    return commands


def _run_streaming_progress(command, *, cwd, env, log):
    process = subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    assert process.stdout is not None
    for line in process.stdout:
        log.write(line)
        log.flush()
        stripped = line.strip()
        if stripped.startswith("[indir]") or stripped.startswith("İndiriliyor:"):
            print(stripped, file=sys.stderr, flush=True)
    code = process.wait()
    if code != 0:
        raise subprocess.CalledProcessError(code, command)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if callable(getattr(stream, "reconfigure", None)):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Kaynak Arama'yı yalnız bu klasöre kur.")
    parser.add_argument("--archive", help="Kendi .md/.txt arşivinizin klasörü.")
    parser.add_argument("--demo", action="store_true", help="Paket içi örnek TR/EN notlarla başla.")
    parser.add_argument("--yes", action="store_true", help="Soruları atla; arşiv verilmezse demo kullan.")
    parser.add_argument("--check", action="store_true", help="Yalnız Python uyumluluğunu kontrol et; kurulum yapma.")
    parser.add_argument("--venv", help="Varsayılan .venv yerine ayrı bir kurulum dizini.")
    parser.add_argument("--config", help="Varsayılan .kaynak-arama/config.json yerine kurulum dosyası.")
    parser.add_argument("--e5-model-dir", help="Varsa önceden indirilmiş sabit E5 dosyaları.")
    parser.add_argument("--preserve", action="store_true", help="Yerel Türkçe-İngilizce çeviriyi etkinleştir.")
    parser.add_argument("--qa-model-dir", help="Varsa önceden indirilmiş sabit QA dosyaları.")
    parser.add_argument("--no-download-models", action="store_true")
    parser.add_argument("--skip-install", action="store_true", help="Mevcut bu-projeye-ait venv ile yalnız setup çalıştır.")
    parser.add_argument("--reconfigure", action="store_true")
    parser.add_argument("--wheelhouse", help="Bağımlılıkları yalnız yerel wheel klasöründen kur.")
    args = parser.parse_args(argv)
    compatible = (3, 12) <= sys.version_info[:2] < (3, 14)
    if args.check:
        print(json.dumps({"python": sys.version.split()[0], "supported": compatible,
                          "required": "Python 3.12 veya 3.13", "installation_performed": False}, ensure_ascii=False))
        return 0 if compatible else 2
    if not compatible:
        print("Python 3.12 veya 3.13 gerekiyor. https://www.python.org/downloads/ adresinden kurup tekrar çalıştırın.", file=sys.stderr)
        return 2
    root = Path(__file__).resolve().parent
    if not (root / "pyproject.toml").is_file():
        print("Bu dosyayı indirilen kaynak-arama klasörünün içinden çalıştırın.", file=sys.stderr)
        return 2
    if args.demo and args.archive:
        parser.error("--demo ve --archive birlikte kullanılamaz")
    archive, demo = args.archive, args.demo
    if not archive and not demo:
        if args.yes:
            demo = True
        else:
            print("Kurulum yalnız bu proje klasörünü kullanır. Model dosyaları yaklaşık 2,25 GB; Python paketleri ve indeks ek alan kullanır.")
            answer = input("Metin arşivinizin klasörü (örneklerle başlamak için Enter): ").strip()
            archive, demo = (answer, False) if answer else (None, True)
    if archive and not Path(archive).expanduser().is_dir():
        print(f"Arşiv klasörü bulunamadı: {archive}", file=sys.stderr)
        return 2
    directory = Path(args.venv).expanduser().absolute() if args.venv else root / ".venv"
    config = Path(args.config).expanduser().absolute() if args.config else root / ".kaynak-arama" / "config.json"
    config.parent.mkdir(parents=True, exist_ok=True)
    marker = directory / ".kaynak-arama-installer"
    executable = python_in(directory)
    log_path = config.parent / "kurulum.log"
    try:
        if directory.exists() and not marker.exists():
            raise RuntimeError(f"Mevcut ortam korunuyor: {directory}. Yeni bir --venv dizini seçin.")
        if not directory.exists():
            if args.skip_install:
                raise RuntimeError("--skip-install için bu kurucunun oluşturduğu mevcut bir ortam gerekir.")
            print("1/3 Ayrı Python ortamı hazırlanıyor…", flush=True)
            venv.EnvBuilder(with_pip=True).create(directory)
            marker.write_text("Kaynak Arama project-local environment\n", encoding="utf-8")
        if not executable.is_file():
            raise RuntimeError("Kurulum ortamının Python dosyası eksik; yeni bir --venv dizini seçin.")
        env = child_environment()
        env["PIP_CACHE_DIR"] = str(config.parent / "pip-cache")
        with log_path.open("a", encoding="utf-8") as log:
            if not args.skip_install:
                print("2/3 Python paketleri kuruluyor; ilerleme kurulum.log dosyasına yazılıyor…", flush=True)
                for command in install_commands(executable, root, wheelhouse=args.wheelhouse, preserve=args.preserve):
                    subprocess.run(command, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
            print("3/3 Modeller hazırlanıyor ve seçili arşiv indeksleniyor…", flush=True)
            command = [str(executable), "-B", "-m", "kaynak_arama.evidence.app", "--config", str(config), "setup"]
            command.extend(["--demo"] if demo else ["--archive", str(Path(archive).expanduser().resolve())])
            if not args.no_download_models:
                command.append("--download-models")
            for name in ("e5_model_dir", "qa_model_dir"):
                if getattr(args, name):
                    command.extend(["--" + name.replace("_", "-"), str(Path(getattr(args, name)).expanduser().resolve())])
            if args.preserve:
                command.append("--preserve")
            if args.reconfigure:
                command.append("--reconfigure")
            _run_streaming_progress(command, cwd=root, env=env, log=log)
            subprocess.run([str(executable), "-B", "-m", "kaynak_arama.evidence.app", "--config", str(config), "doctor"],
                           cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
        installation = {"schema_version": 1, "python": str(executable), "config": str(config)}
        (root / ".kaynak-arama").mkdir(exist_ok=True)
        (root / ".kaynak-arama" / "installation.json").write_text(json.dumps(installation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print('Hazır. Aramak için: python3 calistir.py search "Atlas projesi 2025\'te hangi veritabanını seçti?"')
        print("Ajan bağlantısı için: python3 calistir.py connect claude-desktop")
        print(f"Kurulum kaydı: {log_path}")
        return 0
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Kurulum tamamlanamadı: {error}\nAyrıntı: {log_path}\nMevcut arşivler ve ortamlar silinmedi; hatayı düzelterek aynı komutu yeniden çalıştırın.", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
