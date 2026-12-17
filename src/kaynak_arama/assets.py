#!/usr/bin/env python3
"""Verify pinned model files, or explicitly download missing/invalid files.

Uses only Python's standard library; importing it does not load a model.
The default operation is read-only and offline. Network access requires --download.
Supports pinned E5, QA and Marian translation manifests.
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
import time
from urllib.parse import quote
from urllib.request import Request, urlopen

from . import __version__

SUPPORTED_REPOS = {
    "intfloat/multilingual-e5-base",
    "deepset/xlm-roberta-base-squad2",
    "Helsinki-NLP/opus-mt-tr-en",
}


class PreparationError(Exception):
    pass


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _manifest_path(model: str = "e5"):
    if model == "e5":
        return files("kaynak_arama").joinpath("model_spec.json")
    if model == "qa":
        return files("kaynak_arama.evidence").joinpath("qa_model_spec.json")
    if model == "translation":
        return files("kaynak_arama.evidence").joinpath("translation.json")
    raise PreparationError("Model e5, qa veya translation olmalı.")


def _normalize_entries(spec: dict) -> list[dict]:
    """Normalize both files-list (E5/QA) and sha256-map (translation) manifests."""
    if "files" in spec:
        raw_files = spec.get("files")
        if not isinstance(raw_files, list) or not raw_files:
            raise PreparationError("Model dosya manifesti boş veya geçersiz.")
        return raw_files
    if "sha256" in spec:
        mapping = spec.get("sha256")
        if not isinstance(mapping, dict) or not mapping:
            raise PreparationError("Model SHA256 manifesti boş veya geçersiz.")
        return [{"repository_path": name, "sha256": digest, "bytes": None}
                for name, digest in mapping.items()]
    raise PreparationError("Model dosya manifesti boş veya geçersiz.")


def _load_spec(path: Path, *, allowed_repos: set[str] | None = None) -> dict:
    try:
        spec = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PreparationError(f"Model manifesti okunamadı: {exc}") from exc
    if not isinstance(spec, dict):
        raise PreparationError("Model manifesti JSON nesnesi olmalı.")
    repo = spec.get("repo") or spec.get("model")
    allowed = SUPPORTED_REPOS if allowed_repos is None else allowed_repos
    if repo not in allowed:
        raise PreparationError("Bu hazırlayıcı yalnız sabit E5-base, QA ve Marian modellerini destekler.")
    if not re.fullmatch(r"[a-f0-9]{40}", str(spec.get("revision", ""))):
        raise PreparationError("Model revision'ı tam commit kimliği olmalı.")
    raw_entries = _normalize_entries(spec)
    seen = set()
    normalized_files = []
    for entry in raw_entries:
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
        require_size = "files" in spec
        if require_size:
            if not isinstance(size, int) or isinstance(size, bool) or size < 0:
                raise PreparationError(f"Dosyanın sabit boyutu yok: {name}")
        elif size is not None and (not isinstance(size, int) or isinstance(size, bool) or size < 0):
            raise PreparationError(f"Dosyanın sabit boyutu yok: {name}")
        seen.add(name)
        normalized_files.append({**entry, "repository_path": name, "bytes": size})
    return {**spec, "repo": repo, "files": normalized_files}


def _destination(root: Path, name: str) -> Path:
    destination = root.joinpath(*PurePosixPath(name).parts)
    current = destination
    while current != root:
        if current.is_symlink():
            raise PreparationError(f"Model hedefinde symlink kullanılamaz: {name}")
        current = current.parent
    return destination


def _matches(path: Path, entry: dict) -> bool:
    if not path.is_file() or path.is_symlink():
        return False
    size = entry.get("bytes", entry.get("expected_bytes"))
    if size is not None and path.stat().st_size != size:
        return False
    return _sha256(path) == entry["sha256"]


def _format_progress(name: str, downloaded: int, expected: int | None) -> str:
    mb = downloaded / (1024 * 1024)
    if expected and expected > 0:
        total_mb = expected / (1024 * 1024)
        percent = min(100, int(downloaded * 100 / expected))
        return f"[indir] {name}: {mb:.1f}/{total_mb:.1f} MB (%{percent})"
    return f"[indir] {name}: {mb:.1f} MB"


def _emit_progress(message: str, *, final: bool = False) -> None:
    is_tty = bool(getattr(sys.stderr, "isatty", lambda: False)())
    if is_tty and not final:
        sys.stderr.write("\r" + message)
    else:
        prefix = "\r" if is_tty else ""
        sys.stderr.write(prefix + message + "\n")
    sys.stderr.flush()


def _download(spec: dict, entry: dict, destination: Path, *, opener=None, timeout: int = 180) -> int:
    name = entry["repository_path"]
    url = (f"https://huggingface.co/{spec['repo']}/resolve/{spec['revision']}/"
           + quote(name, safe="/"))
    destination.parent.mkdir(parents=True, exist_ok=True)
    expected = entry.get("bytes", entry.get("expected_bytes"))
    request = Request(url, headers={"User-Agent": f"kaynak-arama/{__version__}",
                                    "Accept-Encoding": "identity"})
    open_url = urlopen if opener is None else opener
    temporary = None
    try:
        with open_url(request, timeout=timeout) as source:
            with tempfile.NamedTemporaryFile(prefix=".download-", dir=destination.parent,
                                             delete=False) as output:
                temporary = Path(output.name)
                total = 0
                last_percent = -5
                last_report = time.monotonic()
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    total += len(block)
                    if expected is not None and total > expected:
                        raise PreparationError(f"İndirilen dosya beklenen boyutu aştı: {name}")
                    output.write(block)
                    now = time.monotonic()
                    if expected and expected > 0:
                        percent = int(total * 100 / expected)
                        if percent - last_percent >= 5 or now - last_report >= 0.5:
                            _emit_progress(_format_progress(name, total, expected))
                            last_percent = percent
                            last_report = now
                    elif now - last_report >= 0.5:
                        _emit_progress(_format_progress(name, total, expected))
                        last_report = now
                output.flush()
                os.fsync(output.fileno())
                _emit_progress(_format_progress(name, total, expected), final=True)
        if not _matches(temporary, entry):
            raise PreparationError(f"İndirilen dosyanın boyutu/SHA256 değeri uyuşmuyor: {name}")
        os.replace(temporary, destination)
        temporary = None
        return total
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def check_model_presence(model_dir: str | Path, *, model: str = "e5", manifest: str | Path | None = None) -> bool:
    """Fast model-free presence and size check without hashing."""
    spec = _load_spec(Path(manifest) if manifest is not None else _manifest_path(model))
    requested = Path(model_dir).expanduser()
    if requested.is_symlink() or not requested.is_dir():
        return False
    root = requested.resolve()
    for entry in spec["files"]:
        try:
            target = _destination(root, entry["repository_path"])
        except PreparationError:
            return False
        if not target.is_file() or target.is_symlink():
            return False
        size = entry.get("bytes", entry.get("expected_bytes"))
        if size is not None and target.stat().st_size != size:
            return False
    return True


def prepare_model(model_dir: str | Path, *, manifest: str | Path | None = None,
                  download: bool = False, model: str = "e5",
                  opener=None, allowed_repos: set[str] | None = None) -> dict:
    spec = _load_spec(Path(manifest) if manifest is not None else _manifest_path(model),
                      allowed_repos=allowed_repos)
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
        downloaded_bytes += _download(spec, entry, destination, opener=opener)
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
    parser.add_argument("--model", choices=["e5", "qa", "translation"], default="e5")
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
