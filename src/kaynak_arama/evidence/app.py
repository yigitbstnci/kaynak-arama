"""Portable E03 user commands and project-scoped agent setup."""
from __future__ import annotations

import argparse
import hashlib
from importlib import metadata, resources
import json
import logging
import os
from pathlib import Path
import sys
import tempfile

from kaynak_arama import __version__, service
from kaynak_arama.assets import PreparationError, _load_spec, _manifest_path, prepare_model
from kaynak_arama.errors import SourceSearchError
from kaynak_arama.index import read_snapshot
from .qa import LocalDecisionError
from .search import E03Search
from .sessions import SearchSessions


class SetupError(ValueError):
    pass


def config_path(value=None):
    return Path(value or os.environ.get("KAYNAK_ARAMA_CONFIG") or Path.cwd() / ".kaynak-arama" / "config.json").expanduser().resolve()


def load_config(path):
    try:
        config = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SetupError("Kurulum dosyası okunamadı. Önce kurulum.py çalıştırın veya --config ile doğru yolu verin. Dosya bozuksa silmeden config.eski.json olarak yeniden adlandırıp aynı kurulum komutunu tekrarlayın.") from error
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


def setup(path, *, archive=None, demo=False, download=False, e5_model_dir=None, qa_model_dir=None, reconfigure=False, preserve=False):
    path = config_path(path)
    data = path.parent
    previous = load_config(path) if path.exists() else None
    if demo:
        if archive:
            raise SetupError("--demo ve --archive birlikte kullanılamaz.")
        archive = data / "demo"
        archive.mkdir(parents=True, exist_ok=True)
        for source in resources.files("kaynak_arama").joinpath("examples").iterdir():
            if source.is_file():
                target = archive / source.name
                payload = source.read_bytes()
                if target.exists() and target.read_bytes() != payload:
                    raise SetupError(f"Değiştirilmiş demo dosyası korunuyor: {target}")
                target.write_bytes(payload)
    elif archive is None:
        if path.exists():
            archive = load_config(path)["archive_root"]
        else:
            raise SetupError("--archive ile metin arşivini seçin veya --demo kullanın.")
    from kaynak_arama.sources import archive_root
    root = archive_root(archive)
    if previous is not None and not reconfigure and previous["archive_root"] != str(root):
        raise SetupError("Mevcut arşiv farklı. Değiştirmek için setup --reconfigure kullanın; eski indeks korunur.")
    models = {}
    for model, requested in (("e5", e5_model_dir), ("qa", qa_model_dir)):
        spec = _load_spec(_manifest_path(model))
        existing = previous.get(f"{model}_model_dir") if previous is not None else None
        destination = Path(requested or existing).expanduser().resolve() if requested or existing else data / "models" / f"{model}-{spec['revision']}"
        # Reuse is limited to an explicit directory; old environments are never referenced.
        models[model] = prepare_model(destination, download=download, model=model)
    index = data / "indexes" / hashlib.sha256(str(root).encode()).hexdigest()[:16]
    config = {"schema_version": 1, "product_version": __version__, "mode": "e03",
              "archive_root": str(root), "index_dir": str(index),
              "e5_model_dir": models["e5"]["model_dir"], "qa_model_dir": models["qa"]["model_dir"]}
    if previous and previous.get("translation_model_dir"):
        config["translation_model_dir"] = previous["translation_model_dir"]
    if preserve:
        from .fetch_translation import download as prepare_translation
        directory = Path(config.get("translation_model_dir", data / "models" / "tr-en"))
        prepare_translation(directory, offline=not download)
        config["translation_model_dir"] = str(directory)
    built = service.build_index(root, index, model_dir=config["e5_model_dir"])
    if path.exists():
        old = load_config(path)
        if old != config:
            backup = data / "previous-configs" / f"{hashlib.sha256(json.dumps(old, sort_keys=True).encode()).hexdigest()[:16]}.json"
            save_config(backup, old)
    save_config(path, config)
    return {"status": "ready", "config": str(path), "archive_root": str(root), "index": built,
            "models": models, "model_loaded": "E5 for indexing; QA remains lazy"}


def doctor(path, *, verify_models=False):
    checks = []
    for name in ("kaynak-arama", "mcp", "torch", "transformers", "sentencepiece", "protobuf"):
        try:
            checks.append({"name": name, "status": "ok", "version": metadata.version(name)})
        except metadata.PackageNotFoundError:
            checks.append({"name": name, "status": "missing"})
    try:
        config = load_config(path)
        checks.append({"name": "archive", "status": "ok" if Path(config["archive_root"]).is_dir() else "missing"})
        for model in ("e5", "qa"):
            directory = Path(config[f"{model}_model_dir"])
            spec = _load_spec(_manifest_path(model))
            present = all((directory / item["repository_path"]).is_file() and
                          (directory / item["repository_path"]).stat().st_size == item["bytes"] for item in spec["files"])
            if verify_models:
                prepare_model(directory, model=model)
            checks.append({"name": model, "status": "ok" if present else "missing", "sha256_verified": bool(verify_models)})
        snapshot = read_snapshot(config["index_dir"])
        if snapshot["state"]["archive_root"] != config["archive_root"]:
            raise SetupError("İndeks farklı bir arşive bağlı; setup komutunu yeniden çalıştırın.")
        checks.append({"name": "index", "status": "ok", "documents": len(snapshot["documents"])})
    except (SetupError, PreparationError, SourceSearchError, OSError) as error:
        checks.append({"name": "configuration", "status": "missing", "message": str(error)})
    return {"status": "ready" if all(item["status"] == "ok" for item in checks) else "setup_required",
            "config": str(path), "checks": checks, "model_loaded": False}


def agent_config(path):
    load_config(path)
    args = ["-B", "-m", "kaynak_arama.evidence.app", "--config", str(config_path(path)), "mcp"]
    # A venv executable symlink must not resolve to the base Python executable.
    server = {"command": str(Path(sys.executable).absolute()), "args": args}
    return {"mcpServers": {"kaynak-arama": server}}


def codex_config(path):
    server = agent_config(path)["mcpServers"]["kaynak-arama"]
    return ("[mcp_servers.kaynak-arama]\n"
            + "command = " + json.dumps(server["command"], ensure_ascii=False) + "\n"
            + "args = " + json.dumps(server["args"], ensure_ascii=False) + "\n"
            + "tool_timeout_sec = 600.0\n")


def install_skill(project, path, *, replace=False):
    project = Path(project).expanduser().resolve()
    if not project.is_dir():
        raise SetupError("Skill hedefi mevcut bir proje klasörü olmalı.")
    target = project / ".agents" / "skills" / "kaynak-arama"
    current = project
    for part in (".agents", "skills", "kaynak-arama", "SKILL.md"):
        current = current / part
        if current.is_symlink() or bool(getattr(current, "is_junction", lambda: False)()):
            raise SetupError(f"Skill hedefindeki bağlantı korunuyor; doğrudan proje içi bir hedef seçin: {current}")
    source = resources.files("kaynak_arama").joinpath("agent_skill", "SKILL.md").read_text(encoding="utf-8")
    source += "\n## Bu kurulumun konumu\n\n"
    source += f"Yerel config: `{config_path(path)}`. CLI Python: `{Path(sys.executable).absolute()}`.\n"
    if (target / "SKILL.md").exists():
        if (target / "SKILL.md").read_text(encoding="utf-8") == source:
            return {"status": "already_installed", "skill": str(target / "SKILL.md")}
        if not replace:
            raise SetupError("Mevcut skill korunuyor. İnceledikten sonra --replace ile güncelleyebilirsiniz.")
    target.mkdir(parents=True, exist_ok=True)
    (target / "SKILL.md").write_text(source, encoding="utf-8")
    return {"status": "installed", "skill": str(target / "SKILL.md"), "scope": "project"}


def _emit(body, as_json):
    if as_json:
        print(json.dumps(body, ensure_ascii=False, allow_nan=False))
    elif body.get("schema_version") == "preserve-1":
        best = body["best_answer"]
        print("Preserve yanıt adayı: " + (best["text"] if best else "Getirilen kaynaklardan yanıt seçilemedi."))
        if best:
            print("Kaynak: " + best["path"])
            print("Bildirilen geçerlilik: " + best["validity"]["status"])
        print("Arama sayısı: " + str(body["search_count"]))
        for route, response in body["searches"].items():
            print("\nSorgu (" + route + "): " + response["query"])
            _emit(response, False)
    elif "results" in body:
        latest = body
        if "session" in body:
            session = body["session"]
            print(f"Oturum: {session['id']} | Arama: {session['search_count']}/{session['max_searches']} | Durum: {session['status']} | Durma: {session['stop_reason']}")
            if body["error"]:
                print(f"Arama hatası: {body['error']['code']} — {body['error']['message']}")
            assessment = body["trace"]["assessment"]
            if assessment:
                print(f"Ajan değerlendirmesi: {assessment['decision']} — {assessment['reason']}")
                if assessment["answer"]:
                    print("Ajanın yanıtı: " + assessment["answer"])
            if body["answer_query"] is None:
                return
            print("QA adayının sorgusu: " + body["answer_query"])
            latest = next(step["response"] for step in reversed(body["trace"]["steps"]) if step["response"])
        if latest["index_metadata"]["status"] == "changed":
            print("Uyarı: Yan metadata dosyası değişti. Geçerlilik bilgisi indeksleme anına ait.")
        best = body.get("best_answer")
        if best:
            print("Modelin yanıt adayı: " + best["text"])
            validity = best["validity"]
            print(f"Kaynak: {best['relative_path']} | Bildirilen geçerlilik: {validity['status']} ({validity['as_of']})")
            if best["source_status"] != "current":
                change = "değişti" if best["source_status"] == "changed" else "bulunamadı"
                print(f"Uyarı: Dosya {change}. Aday indekslenmiş eski metinden alındı. İndeksi güncelleyip tekrar arayın.")
        elif body["results"]:
            print("Model, getirilen kaynaklardan kısa bir yanıt seçemedi.")
        else:
            print("İndekste aranabilir metin yok.")
        for row in body["results"]:
            print(f"\n{row['rank']}. {row['path']}")
            if "validity" in row:
                print(f"  Dosya: {row['source_status']} | Bildirilen geçerlilik: {row['validity']['status']} ({row['validity']['as_of']})")
            for quote in row["quotes"]:
                print("  " + quote["text"])
    else:
        print(json.dumps(body, ensure_ascii=False, indent=2, allow_nan=False))


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if callable(getattr(stream, "reconfigure", None)):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Kaynak Arama: kurulum, kontrol, arama ve ajan bağlantısı.")
    parser.add_argument("--config", help="Yerel config.json; varsayılan .kaynak-arama/config.json.")
    parser.add_argument("--json", action="store_true", help="Makine tarafından okunabilir JSON çıktı.")
    parser.add_argument("--diagnostics", action="store_true", help="Aşama sürelerini stderr'e yaz.")
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("setup", help="Modelleri hazırla ve arşivi indeksle.")
    start.add_argument("--archive")
    start.add_argument("--demo", action="store_true")
    start.add_argument("--download-models", action="store_true")
    start.add_argument("--e5-model-dir")
    start.add_argument("--qa-model-dir")
    start.add_argument("--preserve", action="store_true", help="Türkçe sorgular için çeviri modelini hazırla.")
    start.add_argument("--reconfigure", action="store_true")
    check = commands.add_parser("doctor", help="Kurulumu model yüklemeden kontrol et.")
    check.add_argument("--verify-models", action="store_true")
    commands.add_parser("index", help="Seçili arşivin indeksini oluştur.")
    commands.add_parser("update", help="Seçili arşivin değişikliklerini indekse işle.")
    search = commands.add_parser("search", help="Birden fazla kaynağı ve E03 en iyi cevap adayını getir.")
    search.add_argument("query")
    search.add_argument("--as-of", help="Geçerlilik değerlendirmesi için YYYY-MM-DD; varsayılan bugün.")
    preserve = commands.add_parser("preserve-search", help="Özgün ret kararını koruyan çift dilli arama.")
    preserve.add_argument("query")
    preserve.add_argument("--language", choices=["tr", "en"], required=True)
    preserve.add_argument("--as-of")
    preserve.add_argument("--translation-model-dir")
    bounded = commands.add_parser("start-search", help="Host değerlendirmesiyle en fazla iki aramalı oturum başlat.")
    bounded.add_argument("query")
    bounded.add_argument("--as-of")
    bounded.add_argument("--max-searches", type=int, choices=[1, 2], default=2)
    follow = commands.add_parser("continue-search", help="Kanıtlı ara bilgi + eksik ilişkiyle tek hedefli arama yap.")
    follow.add_argument("session_id")
    follow.add_argument("--bridge-file", required=True, help="entity, missing_information, reason, source_id, content_sha256, quote içeren JSON.")
    finish = commands.add_parser("finish-search", help="Host değerlendirmesini kaydet ve oturumu bitir.")
    finish.add_argument("session_id")
    finish.add_argument("--decision", required=True, choices=["sufficient", "insufficient", "uncertain"])
    finish.add_argument("--reason", required=True)
    finish.add_argument("--answer")
    finish.add_argument("--source-id", action="append", default=[])
    history = commands.add_parser("search-session", help="Oturum kanıt günlüğünü modelsiz oku.")
    history.add_argument("session_id")
    recent = commands.add_parser("search-sessions", help="Timeout sonrası oturum kimliklerini modelsiz bul.")
    recent.add_argument("--limit", type=int, default=20)
    read = commands.add_parser("read-source", help="Kimliği verilen kaynağın güncel metnini oku.")
    read.add_argument("source_id")
    read.add_argument("--session", dest="session_id", help="Okumayı bu oturumun görülen kanıtına ekle.")
    commands.add_parser("mcp", help="Aynı çıktıyı yerel stdio MCP araçlarıyla sun.")
    connection = commands.add_parser("agent-config", help="Host'a eklenebilecek hazır MCP yapılandırmasını yaz.")
    connection.add_argument("--format", choices=["json", "codex"], default="json")
    skill = commands.add_parser("install-skill", help="Kullanım skill'ini seçilen projeye kur.")
    skill.add_argument("--project", required=True)
    skill.add_argument("--replace", action="store_true")
    args = parser.parse_args(argv)
    if args.diagnostics:
        logging.basicConfig(stream=sys.stderr, level=logging.INFO,
                            format="%(asctime)s %(name)s: %(message)s")
    path = config_path(args.config)
    try:
        if args.command == "setup":
            body = setup(path, archive=args.archive, demo=args.demo, download=args.download_models,
                         e5_model_dir=args.e5_model_dir, qa_model_dir=args.qa_model_dir, reconfigure=args.reconfigure, preserve=args.preserve)
        elif args.command == "doctor":
            body = doctor(path, verify_models=args.verify_models)
        elif args.command == "agent-config":
            if args.format == "codex":
                if args.json:
                    raise SetupError("Codex TOML çıktısı için --json kullanmayın.")
                print(codex_config(path), end="")
                return 0
            body = agent_config(path)
        elif args.command == "install-skill":
            load_config(path)
            body = install_skill(args.project, path, replace=args.replace)
        else:
            config = load_config(path)
            if args.command == "mcp":
                import anyio
                from .mcp import serve
                anyio.run(serve, E03Search(config["index_dir"], config["qa_model_dir"], model_dir=config["e5_model_dir"]), path.parent / "search-sessions", config.get("translation_model_dir"))
                return 0
            if args.command == "preserve-search":
                from .preserve import PreserveSearch
                engine = E03Search(config["index_dir"], config["qa_model_dir"], model_dir=config["e5_model_dir"])
                body = PreserveSearch(engine, args.translation_model_dir or config.get("translation_model_dir")).search(
                    args.query, args.language, as_of=args.as_of)
            elif args.command == "search":
                body = E03Search(config["index_dir"], config["qa_model_dir"], model_dir=config["e5_model_dir"]).search(args.query, as_of=args.as_of)
            elif args.command in ("start-search", "continue-search", "finish-search", "search-session", "search-sessions", "read-source"):
                engine = E03Search(config["index_dir"], config["qa_model_dir"], model_dir=config["e5_model_dir"])
                sessions = SearchSessions(engine, path.parent / "search-sessions")
                if args.command == "start-search":
                    body = sessions.start(args.query, as_of=args.as_of, max_searches=args.max_searches)
                elif args.command == "continue-search":
                    bridge = json.loads(Path(args.bridge_file).read_text(encoding="utf-8"))
                    body = sessions.continue_search(args.session_id, bridge)
                elif args.command == "finish-search":
                    body = sessions.finish(args.session_id, decision=args.decision, reason=args.reason, answer=args.answer, source_ids=args.source_id)
                elif args.command == "search-session":
                    body = sessions.get(args.session_id)
                elif args.command == "search-sessions":
                    body = sessions.list(args.limit)
                else:
                    body = sessions.read_source(args.source_id, args.session_id)
            else:
                operation = service.update_index if args.command == "update" else service.build_index
                body = operation(config["archive_root"], config["index_dir"], model_dir=config["e5_model_dir"])
        _emit(body, args.json)
        return 3 if body.get("status") == "error" else 2 if body.get("status") == "setup_required" else 0
    except (SetupError, PreparationError, SourceSearchError, LocalDecisionError, OSError, ValueError) as error:
        body = {"status": "error", "error": {"code": getattr(error, "code", "SETUP_ERROR"), "message": str(error)}}
        if args.command == "mcp":
            print(json.dumps(body, ensure_ascii=False), file=sys.stderr)
        else:
            _emit(body, args.json)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
