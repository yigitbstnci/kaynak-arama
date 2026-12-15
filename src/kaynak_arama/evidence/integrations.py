"""Agent MCP configuration generators and project-scoped skill installer."""
from __future__ import annotations

from importlib import resources
import json
from pathlib import Path
import sys

from .config import SetupError, config_path, load_config


def agent_config(path, *, executable=None):
    load_config(path)
    args = ["-B", "-m", "kaynak_arama.evidence.app", "--config", str(config_path(path)), "mcp"]
    # A venv executable symlink must not resolve to the base Python executable.
    python_path = str(Path(sys.executable if executable is None else executable).absolute())
    server = {"command": python_path, "args": args}
    return {"mcpServers": {"kaynak-arama": server}}


def codex_config(path, *, agent_config_fn=None):
    get_config = agent_config if agent_config_fn is None else agent_config_fn
    server = get_config(path)["mcpServers"]["kaynak-arama"]
    return ("[mcp_servers.kaynak-arama]\n"
            + "command = " + json.dumps(server["command"], ensure_ascii=False) + "\n"
            + "args = " + json.dumps(server["args"], ensure_ascii=False) + "\n"
            + "tool_timeout_sec = 600.0\n")


def install_skill(project, path, *, replace=False, executable=None):
    project = Path(project).expanduser().resolve()
    if not project.is_dir():
        raise SetupError("Skill hedefi mevcut bir proje klasörü olmalı.")
    target = project / ".agents" / "skills" / "kaynak-arama"
    current = project
    for part in (".agents", "skills", "kaynak-arama", "SKILL.md"):
        current = current / part
        if current.is_symlink() or bool(getattr(current, "is_junction", lambda: False)()):
            raise SetupError(f"Skill hedefindeki bağlantı korunuyor; doğrudan proje içi bir hedef seçin: {current}")
    python_path = Path(sys.executable if executable is None else executable).absolute()
    source = resources.files("kaynak_arama").joinpath("agent_skill", "SKILL.md").read_text(encoding="utf-8")
    source += "\n## Bu kurulumun konumu\n\n"
    source += f"Yerel config: `{config_path(path)}`. CLI Python: `{python_path}`.\n"
    if (target / "SKILL.md").exists():
        if (target / "SKILL.md").read_text(encoding="utf-8") == source:
            return {"status": "already_installed", "skill": str(target / "SKILL.md")}
        if not replace:
            raise SetupError("Mevcut skill korunuyor. İnceledikten sonra --replace ile güncelleyebilirsiniz.")
    target.mkdir(parents=True, exist_ok=True)
    (target / "SKILL.md").write_text(source, encoding="utf-8")
    return {"status": "installed", "skill": str(target / "SKILL.md"), "scope": "project"}
