#!/usr/bin/env python3
"""Use this checkout's installed environment from any working directory."""
import json
import os
from pathlib import Path
import subprocess
import sys


def main(argv=None):
    root = Path(__file__).resolve().parent
    try:
        installation = json.loads((root / ".kaynak-arama" / "installation.json").read_text(encoding="utf-8"))
        executable = Path(installation["python"])
        if not executable.is_file():
            raise ValueError("Kurulan Python ortamı bulunamadı.")
    except (OSError, ValueError, KeyError) as error:
        print(f"Önce kurulum.py dosyasını çalıştırın. {error}", file=sys.stderr)
        return 2
    arguments = list(sys.argv[1:] if argv is None else argv)
    if not arguments:
        if not sys.stdin.isatty():
            arguments = ["--help"]
        else:
            question = input("Arşive sorun (çıkmak için boş bırakın): ").strip()
            if not question:
                return 0
            arguments = ["search", question]
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    return subprocess.call([str(executable), "-B", "-m", "kaynak_arama.evidence.app",
                            "--config", installation["config"], *arguments], env=env)


if __name__ == "__main__":
    raise SystemExit(main())
