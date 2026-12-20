"""Configuration persistence, setup and model-free health checks."""
from __future__ import annotations

import hashlib
from importlib import metadata, resources
import json
import os
from pathlib import Path
import tempfile

from kaynak_arama import __version__, service
from kaynak_arama.assets import PreparationError, check_model_presence, _load_spec, _manifest_path, prepare_model
from kaynak_arama.errors import SourceSearchError
from kaynak_arama.index import read_snapshot


class SetupError(ValueError):
    pass


def config_path(value=None):
    if value:
        return Path(value).expanduser().resolve()
    env_value = os.environ.get("KAYNAK_ARAMA_CONFIG")
    if env_value:
        return Path(env_value).expanduser().resolve()
    return (Path.home() / ".kaynak-arama" / "config.json").resolve()


def load_config(path):
    try:
        config = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SetupError("Kurulum dosyası okunamadı. Önce `kaynak-arama setup` veya `kurulum.py` çalıştırın ya da --config ile doğru yolu verin. Dosya bozuksa silmeden config.eski.json olarak yeniden adlandırıp aynı kurulum komutunu tekrarlayın.") from error
    if not isinstance(config, dict):
        raise SetupError("Kurulum dosyası bir JSON nesnesi olmalı. Dosyayı silmeden config.eski.json olarak yeniden adlandırıp aynı kurulum komutunu tekrarlayın.")
    required = ("archive_root", "index_dir", "e5_model_dir", "qa_model_dir")
    if "translation_model_dir" in config:
        required += ("translation_model_dir",)
    if config.get("schema_version") != 1 or any(not isinstance(config.get(key), str) or not Path(config[key]).is_absolute() for key in required):
        raise SetupError("Kurulum dosyasının sürümü veya mutlak yolları geçersiz. Dosyayı silmeden config.eski.json olarak yeniden adlandırıp aynı kurulum komutunu tekrarlayın.")
    return config


def save_config(path, config):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        json.dump(config, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def setup(path, *, archive=None, demo=False, download=False, e5_model_dir=None, qa_model_dir=None,
          reconfigure=False, preserve=False, prepare_fn=None, build_index_fn=None):
    path = config_path(path)
    data = path.parent
    previous = load_config(path) if path.exists() else None
    if demo:
        if archive:
            raise SetupError("--demo ve --archive birlikte kullanılamaz.")
        archive = data / "demo"
        archive.mkdir(parents=True, exist_ok=True)
        def _copy_demo_tree(source_node, target_dir):
            for child in source_node.iterdir():
                if child.is_dir():
                    child_dir = target_dir / child.name
                    child_dir.mkdir(parents=True, exist_ok=True)
                    _copy_demo_tree(child, child_dir)
                elif child.is_file():
                    target = target_dir / child.name
                    payload = child.read_bytes()
                    if target.exists() and target.read_bytes() != payload:
                        raise SetupError(f"Değiştirilmiş demo dosyası korunuyor: {target}")
                    target.write_bytes(payload)
        _copy_demo_tree(resources.files("kaynak_arama").joinpath("examples"), archive)
    elif archive is None:
        if path.exists():
            archive = load_config(path)["archive_root"]
        else:
            raise SetupError("--archive ile metin arşivini seçin veya --demo kullanın.")
    from kaynak_arama.sources import archive_root
    root = archive_root(archive)
    if previous is not None and not reconfigure and previous["archive_root"] != str(root):
        raise SetupError("Mevcut arşiv farklı. Değiştirmek için setup --reconfigure kullanın; eski indeks korunur.")
    prepare = prepare_model if prepare_fn is None else prepare_fn
    build_index = service.build_index if build_index_fn is None else build_index_fn
    models = {}
    for model, requested in (("e5", e5_model_dir), ("qa", qa_model_dir)):
        spec = _load_spec(_manifest_path(model))
        existing = previous.get(f"{model}_model_dir") if previous is not None else None
        destination = Path(requested or existing).expanduser().resolve() if requested or existing else data / "models" / f"{model}-{spec['revision']}"
        # Reuse is limited to an explicit directory; old environments are never referenced.
        models[model] = prepare(destination, download=download, model=model)
    index = data / "indexes" / hashlib.sha256(str(root).encode()).hexdigest()[:16]
    config = {"schema_version": 1, "product_version": __version__, "mode": "standard",
              "archive_root": str(root), "index_dir": str(index),
              "e5_model_dir": models["e5"]["model_dir"], "qa_model_dir": models["qa"]["model_dir"]}
    if previous and previous.get("translation_model_dir"):
        config["translation_model_dir"] = previous["translation_model_dir"]
    if preserve:
        from .fetch_translation import download as prepare_translation
        directory = Path(config.get("translation_model_dir", data / "models" / "tr-en"))
        prepare_translation(directory, offline=not download)
        config["translation_model_dir"] = str(directory)
    built = build_index(root, index, model_dir=config["e5_model_dir"])
    if path.exists():
        old = load_config(path)
        if old != config:
            backup = data / "previous-configs" / f"{hashlib.sha256(json.dumps(old, sort_keys=True).encode()).hexdigest()[:16]}.json"
            save_config(backup, old)
    save_config(path, config)
    return {"status": "ready", "config": str(path), "archive_root": str(root), "index": built,
            "models": models, "model_loaded": "E5 for indexing; QA remains lazy"}


def doctor(path, *, verify_models=False, check_staleness=False):
    checks = []
    for name in ("kaynak-arama", "mcp", "torch", "transformers", "sentencepiece", "protobuf"):
        try:
            version = metadata.version(name)
            entry = {"name": name, "status": "ok", "version": version}
            if name == "kaynak-arama" and version != __version__:
                entry.update(status="mismatch", expected=__version__,
                             message="Paket sürümü çalışan kodla uyuşmuyor. Kurulumu güncelleyin.")
            checks.append(entry)
        except metadata.PackageNotFoundError:
            checks.append({"name": name, "status": "missing"})
    try:
        config = load_config(path)
        archive = Path(config["archive_root"])
        archive_check = {"name": "archive", "status": "ok" if archive.is_dir() else "missing"}
        if archive_check["status"] == "missing":
            archive_check.update(path=str(archive), message=(
                "Arşiv bulunamadı. Yolu kontrol edin. Yeni bir arşiv seçmek için setup --archive "
                "<klasör> --reconfigure, paket örneklerine geçmek için setup --demo --reconfigure kullanın."
            ))
        checks.append(archive_check)
        for model in ("e5", "qa"):
            directory = Path(config[f"{model}_model_dir"])
            present = check_model_presence(directory, model=model)
            if verify_models:
                prepare_model(directory, model=model)
            checks.append({"name": model, "status": "ok" if present else "missing", "sha256_verified": bool(verify_models)})
        if "translation_model_dir" in config:
            torch_version = next(c.get("version") for c in checks if c["name"] == "torch")
            if torch_version:
                import re
                match = re.match(r"(\d+)\.(\d+)", torch_version)
                if match and not (2, 6) <= tuple(map(int, match.groups())) < (2, 16):
                    checks.append({"name": "preserve_runtime", "status": "incompatible",
                                   "message": "Marian için torch>=2.6,<2.16 gerekir. Paketi [preserve] ile kurun."})
            directory = Path(config["translation_model_dir"])
            present = check_model_presence(directory, model="translation")
            if verify_models:
                prepare_model(directory, model="translation")
            checks.append({"name": "translation", "status": "ok" if present else "missing", "sha256_verified": bool(verify_models)})
        snapshot = read_snapshot(config["index_dir"])
        if snapshot["state"]["archive_root"] != config["archive_root"]:
            raise SetupError("İndeks farklı bir arşive bağlı; setup komutunu yeniden çalıştırın.")
        index_entry = {"name": "index", "status": "ok", "documents": len(snapshot["documents"])}
        if check_staleness:
            from kaynak_arama.sources import scan_sources
            current_docs, _, current_meta = scan_sources(
                Path(config["archive_root"]), Path(config["index_dir"]), include_metadata_state=True)
            old_hashes = {doc["source_id"]: doc["content_sha256"] for doc in snapshot["documents"]}
            new_hashes = {doc["source_id"]: doc["content_sha256"] for doc in current_docs}
            added = len(new_hashes.keys() - old_hashes.keys())
            removed = len(old_hashes.keys() - new_hashes.keys())
            modified = sum(1 for sid in (new_hashes.keys() & old_hashes.keys()) if new_hashes[sid] != old_hashes[sid])
            meta_changed = current_meta["sidecar_sha256"] != snapshot["state"]["metadata_state"]["sidecar_sha256"]
            index_entry["staleness"] = {
                "stale": bool(added or removed or modified or meta_changed),
                "added": added, "removed": removed, "modified": modified, "metadata_changed": meta_changed,
            }
        checks.append(index_entry)
    except (SetupError, PreparationError, SourceSearchError, OSError) as error:
        checks.append({"name": "configuration", "status": "missing", "message": str(error)})
    return {"status": "ready" if all(item["status"] == "ok" for item in checks) else "setup_required",
            "config": str(path), "checks": checks, "model_loaded": False}
