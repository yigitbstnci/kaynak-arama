"""Agent MCP configuration generators and project-scoped skill installer."""
from __future__ import annotations

from importlib import resources
import json
from pathlib import Path
import sys

from .config import SetupError, config_path, load_config

CONNECT_CLIENTS = ("claude-desktop", "cursor", "codex", "vscode")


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


def _target_path(client: str, *, project: Path | None, platform_name: str) -> str:
    if project is not None:
        if client == "cursor":
            return str(project / ".cursor" / "mcp.json")
        if client == "codex":
            return str(project / ".codex" / "config.toml")
        if client == "vscode":
            return str(project / ".vscode" / "mcp.json")
    if client == "claude-desktop":
        if platform_name == "darwin":
            return "~/Library/Application Support/Claude/claude_desktop_config.json"
        if platform_name == "win32":
            return r"%APPDATA%\Claude\claude_desktop_config.json"
        return "~/.config/Claude/claude_desktop_config.json"
    if client == "cursor":
        return "~/.cursor/mcp.json"
    if client == "codex":
        return "~/.codex/config.toml"
    if client == "vscode":
        if platform_name == "darwin":
            return "~/Library/Application Support/Code/User/mcp.json"
        if platform_name == "win32":
            return r"%APPDATA%\Code\User\mcp.json"
        return "~/.config/Code/User/mcp.json"
    raise SetupError(f"Desteklenmeyen istemci: {client}")


def connect_config(client: str, path, *, project=None, executable=None, platform_name=None):
    """Return read-only MCP connection instructions and pasteable snippet for a client."""
    if client not in CONNECT_CLIENTS:
        raise SetupError(f"Desteklenmeyen istemci: {client}. Seçenekler: {', '.join(CONNECT_CLIENTS)}.")
    load_config(path)
    resolved_project = None
    if project is not None:
        if client == "claude-desktop":
            raise SetupError("claude-desktop yalnızca kullanıcı düzeyinde yapılandırmayı destekler; --project kullanmayın.")
        resolved_project = Path(project).expanduser().resolve()
        if not resolved_project.is_dir():
            raise SetupError(f"Proje klasörü bulunamadı: {project}")
    platform_key = sys.platform if platform_name is None else platform_name
    target = _target_path(client, project=resolved_project, platform_name=platform_key)
    base = agent_config(path, executable=executable)
    server = base["mcpServers"]["kaynak-arama"]
    if client == "codex":
        fmt = "toml"
        config_object = {
            "mcp_servers": {
                "kaynak-arama": {
                    "command": server["command"],
                    "args": server["args"],
                    "tool_timeout_sec": 600.0,
                }
            }
        }
        snippet = codex_config(path, agent_config_fn=lambda _: base)
    elif client == "vscode":
        fmt = "json"
        config_object = {
            "servers": {
                "kaynak-arama": {
                    "type": "stdio",
                    "command": server["command"],
                    "args": server["args"],
                }
            }
        }
        snippet = json.dumps(config_object, ensure_ascii=False, indent=2) + "\n"
    else:
        fmt = "json"
        config_object = base
        snippet = json.dumps(config_object, ensure_ascii=False, indent=2) + "\n"
    steps = [
        f"Hedef dosyayı açın (yoksa oluşturun): {target}",
        "Aşağıdaki bloğu mevcut sunucularınızı koruyarak dosyaya ekleyin.",
        f"Değişiklikten sonra {client} uygulamasını yeniden başlatın veya MCP sunucularını yenileyin.",
    ]
    return {
        "schema_version": "connect-1",
        "client": client,
        "scope": "project" if resolved_project is not None else "user",
        "target_path": target,
        "format": fmt,
        "files_modified": False,
        "config_object": config_object,
        "snippet": snippet,
        "steps": steps,
    }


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
