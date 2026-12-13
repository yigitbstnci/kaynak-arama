#!/usr/bin/env python3
"""Verify pinned E5-base files, or explicitly download missing/invalid files.

Uses only Python's standard library; importing it does not load a model.
The default operation is read-only and offline. Network access requires --download.
"""
from __future__ import annotations

import argparse
import hashlib
from importlib.resources import files
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import sys
import tempfile
from urllib.parse import quote
from urllib.request import Request, urlopen


class PreparationError(Exception):
    pass


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _manifest_path(model="e5"):
    if model == "e5":
        return files("kaynak_arama").joinpath("model_spec.json")
    if model == "qa":
        return files("kaynak_arama.evidence").joinpath("qa_model_spec.json")
    raise PreparationError("Model e5 veya qa olmalı.")


def _load_spec(path: Path) -> dict:
    try:
        spec = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PreparationError(f"Model manifesti okunamadı: {exc}") from exc
    if not isinstance(spec, dict):
        raise PreparationError("Model manifesti JSON nesnesi olmalı.")
    if spec.get("repo") not in {"intfloat/multilingual-e5-base", "deepset/xlm-roberta-base-squad2"}:
        raise PreparationError("Bu hazırlayıcı yalnız sabit E5-base ve E03 QA modellerini destekler.")
    if not re.fullmatch(r"[a-f0-9]{40}", str(spec.get("revision", ""))):
        raise PreparationError("Model revision'ı tam commit kimliği olmalı.")
    if not isinstance(spec.get("files"), list) or not spec["files"]:
        raise PreparationError("Model dosya manifesti boş veya geçersiz.")
    seen = set()
    for entry in spec["files"]:
        if not isinstance(entry, dict):
            raise PreparationError("Model dosya kaydı JSON nesnesi olmalı.")
        name = entry.get("repository_path")
        if not isinstance(name, str) or not name or "\\" in name:
            raise PreparationError("Geçersiz model dosya yolu.")
        rel = PurePosixPath(name)
        if (not rel.parts or rel.is_absolute() or PureWindowsPath(name).drive
                or ".." in rel.parts or name in seen or str(rel) != name):
            raise PreparationError("Model dosya yolu göreli, benzersiz ve normal olmalı.")
        if not re.fullmatch(r"[a-f0-9]{64}", str(entry.get("sha256", ""))):
            raise PreparationError(f"Dosyanın sabit SHA256 değeri yok: {name}")
        size = entry.get("bytes", entry.get("expected_bytes"))
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            raise PreparationError(f"Dosyanın sabit boyutu yok: {name}")
        seen.add(name)
    return spec


def _destination(root: Path, name: str) -> Path:
    destination = root.joinpath(*PurePosixPath(name).parts)
    current = destination
    while current != root:
        if current.is_symlink():
            raise PreparationError(f"Model hedefinde symlink kullanılamaz: {name}")
        current = current.parent
    return destination


def _matches(path: Path, entry: dict) -> bool:
    size = entry.get("bytes", entry.get("expected_bytes"))
    return (path.is_file() and path.stat().st_size == size
            and _sha256(path) == entry["sha256"])


def _download(spec: dict, entry: dict, destination: Path) -> int:
    name = entry["repository_path"]
    url = (f"https://huggingface.co/{spec['repo']}/resolve/{spec['revision']}/"
           + quote(name, safe="/"))
    destination.parent.mkdir(parents=True, exist_ok=True)
    expected = entry.get("bytes", entry.get("expected_bytes"))
    request = Request(url, headers={"User-Agent": "kaynak-arama/0.1.0",
                                   "Accept-Encoding": "identity"})
    temporary = None
    try:
        with urlopen(request, timeout=30) as source:
            with tempfile.NamedTemporaryFile(prefix=".download-", dir=destination.parent,
                                             delete=False) as output:
                temporary = Path(output.name)
                total = 0
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    total += len(block)
                    if total > expected:
                        raise PreparationError(f"İndirilen dosya beklenen boyutu aştı: {name}")
                    output.write(block)
                output.flush()
                os.fsync(output.fileno())
        if not _matches(temporary, entry):
            raise PreparationError(f"İndirilen dosyanın boyutu/SHA256 değeri uyuşmuyor: {name}")
        os.replace(temporary, destination)
        temporary = None
        return total
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def prepare_model(model_dir: str | Path, *, manifest: str | Path | None = None,
                  download: bool = False, model: str = "e5") -> dict:
    spec = _load_spec(Path(manifest) if manifest is not None else _manifest_path(model))
    requested = Path(model_dir).expanduser()
    if requested.is_symlink():
        raise PreparationError("Model kökü symlink olamaz.")
    root = requested.resolve()
    downloaded = []
    downloaded_bytes = 0
    invalid = []
    for entry in spec["files"]:
        destination = _destination(root, entry["repository_path"])
        if _matches(destination, entry):
            continue
        if not download:
            invalid.append(entry["repository_path"])
            continue
        print(f"İndiriliyor: {entry['repository_path']}", file=sys.stderr)
        downloaded_bytes += _download(spec, entry, destination)
        downloaded.append(entry["repository_path"])
    if invalid:
        raise PreparationError("Eksik veya hash/boyutu uyumsuz dosyalar: " + ", ".join(invalid)
                               + ". Edinmek için açıkça --download kullanın.")
    return {"status": "verified", "model_repo": spec["repo"], "revision": spec["revision"],
            "model_dir": str(root), "files_verified": len(spec["files"]),
            "downloaded_files": downloaded, "downloaded_bytes": downloaded_bytes,
            "model_loaded": False}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", required=True, help="Hazırlanacak/doğrulanacak model dizini.")
    parser.add_argument("--manifest", type=Path, help="Sabit model dosya manifesti; varsayılan ürün manifesti.")
    parser.add_argument("--model", choices=["e5", "qa"], default="e5")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--download", action="store_true", help="Eksik/bozuk dosyaları sabit revision'dan edin.")
    mode.add_argument("--verify-only", action="store_true", help="Yalnız yerel doğrulama; varsayılan davranış.")
    args = parser.parse_args(argv)
    try:
        result = prepare_model(args.model_dir, manifest=args.manifest, download=args.download, model=args.model)
    except (PreparationError, OSError, ValueError) as exc:
        print(json.dumps({"status": "error", "message": str(exc), "model_loaded": False},
                         ensure_ascii=False))
        return 3
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
