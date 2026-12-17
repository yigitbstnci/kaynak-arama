"""Kaynak Arama user commands and project-scoped agent setup."""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
import sys

from kaynak_arama import service
from kaynak_arama.assets import PreparationError, prepare_model
from kaynak_arama.errors import SourceSearchError
from . import config as _config
from . import formatting as _formatting
from . import integrations as _integrations
from .config import SetupError, config_path, doctor, load_config, save_config
from .qa import LocalDecisionError
from .search import E03Search
from .sessions import SearchSessions

_emit = _formatting.emit


def setup(path, *, archive=None, demo=False, download=False, e5_model_dir=None, qa_model_dir=None,
          reconfigure=False, preserve=False):
    return _config.setup(
        path, archive=archive, demo=demo, download=download,
        e5_model_dir=e5_model_dir, qa_model_dir=qa_model_dir,
        reconfigure=reconfigure, preserve=preserve,
        prepare_fn=prepare_model, build_index_fn=service.build_index,
    )


def agent_config(path):
    return _integrations.agent_config(path, executable=sys.executable)


def codex_config(path):
    return _integrations.codex_config(path, agent_config_fn=agent_config)


def connect_config(client, path, *, project=None, platform_name=None):
    return _integrations.connect_config(
        client, path, project=project, executable=sys.executable, platform_name=platform_name
    )


def install_skill(project, path, *, replace=False):
    return _integrations.install_skill(project, path, replace=replace, executable=sys.executable)


def _build_parser():
    parser = argparse.ArgumentParser(description="Kaynak Arama: kurulum, kontrol, arama ve ajan bağlantısı.")
    parser.add_argument("--config", help="Yapılandırma dosyası; varsayılan ~/.kaynak-arama/config.json.")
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
    check.add_argument("--check-staleness", action="store_true", help="Arşivde indekslenmemiş değişiklik olup olmadığını modelsiz kontrol et.")
    commands.add_parser("index", help="Seçili arşivin indeksini oluştur.")
    commands.add_parser("update", help="Seçili arşivin değişikliklerini indekse işle.")
    search = commands.add_parser("search", help="Birden fazla kaynağı ve en iyi yanıt adayını getir.")
    search.add_argument("query")
    search.add_argument("--as-of", help="Geçerlilik değerlendirmesi için YYYY-MM-DD; varsayılan bugün.")
    preserve = commands.add_parser("preserve-search", help="Özgün ret kararını koruyan çift dilli arama.")
    preserve.add_argument("query")
    preserve.add_argument("--language", choices=["tr", "en", "auto"], default="auto")
    preserve.add_argument("--as-of")
    preserve.add_argument("--translation-model-dir")
    bounded = commands.add_parser("start-search", help="Host değerlendirmesiyle en fazla iki aramalı oturum başlat.")
    bounded.add_argument("query")
    bounded.add_argument("--as-of")
    bounded.add_argument("--max-searches", type=int, choices=[1, 2], default=2)
    follow = commands.add_parser("continue-search", help="Kanıtlı ara bilgi + eksik ilişkiyle tek hedefli arama yap.")
    follow.add_argument("session_id")
    bridge_group = follow.add_mutually_exclusive_group(required=True)
    bridge_group.add_argument("--bridge-file", help="entity, missing_information, reason, source_id, content_sha256, quote içeren JSON dosyası.")
    bridge_group.add_argument("--bridge-json", help="Aynı bridge nesnesini doğrudan satır içi JSON dizesi olarak ver.")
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
    mcp_cmd = commands.add_parser("mcp", help="Aynı çıktıyı yerel stdio MCP araçlarıyla sun.")
    mcp_cmd.add_argument("--idle-timeout-seconds", type=float, default=300.0,
                         help="Son model çağrısından sonra yüklü modelleri boşaltma süresi (0 kapatır).")
    connection = commands.add_parser("agent-config", help="Host'a eklenebilecek hazır MCP yapılandırmasını yaz.")
    connection.add_argument("--format", choices=["json", "codex"], default="json")
    connect = commands.add_parser("connect", help="Seçilen MCP istemcisi için salt okunur bağlantı yolu ve yapılandırma bloğunu göster.")
    connect.add_argument("client", choices=list(_integrations.CONNECT_CLIENTS))
    connect.add_argument("--project", help="Proje içi yapılandırma yolu üret (cursor, codex, vscode).")
    skill = commands.add_parser("install-skill", help="Kullanım skill'ini seçilen projeye kur.")
    skill.add_argument("--project", required=True)
    skill.add_argument("--replace", action="store_true")
    return parser


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if callable(getattr(stream, "reconfigure", None)):
            stream.reconfigure(encoding="utf-8")
    args = _build_parser().parse_args(argv)
    if args.diagnostics:
        logging.basicConfig(stream=sys.stderr, level=logging.INFO,
                            format="%(asctime)s %(name)s: %(message)s")
    path = config_path(args.config)
    try:
        if args.command == "setup":
            body = setup(path, archive=args.archive, demo=args.demo, download=args.download_models,
                         e5_model_dir=args.e5_model_dir, qa_model_dir=args.qa_model_dir,
                         reconfigure=args.reconfigure, preserve=args.preserve)
        elif args.command == "doctor":
            body = doctor(path, verify_models=args.verify_models, check_staleness=args.check_staleness)
        elif args.command == "agent-config":
            if args.format == "codex":
                if args.json:
                    raise SetupError("Codex TOML çıktısı için --json kullanmayın.")
                print(codex_config(path), end="")
                return 0
            body = agent_config(path)
        elif args.command == "connect":
            body = connect_config(args.client, path, project=args.project)
        elif args.command == "install-skill":
            load_config(path)
            body = install_skill(args.project, path, replace=args.replace)
        else:
            config = load_config(path)
            if args.command == "mcp":
                import anyio
                from .mcp import serve
                from .worker import E03WorkerEngine
                worker_engine = E03WorkerEngine(
                    config["index_dir"],
                    config["qa_model_dir"],
                    model_dir=config["e5_model_dir"],
                    translation_dir=config.get("translation_model_dir"),
                )
                try:
                    anyio.run(
                        serve,
                        worker_engine,
                        path.parent / "search-sessions",
                        config.get("translation_model_dir"),
                        args.idle_timeout_seconds,
                    )
                finally:
                    worker_engine.close()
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
                    bridge = json.loads(args.bridge_json if args.bridge_json is not None else Path(args.bridge_file).read_text(encoding="utf-8"))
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
