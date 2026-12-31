"""Safe, non-destructive MCP client configuration merger for Antigravity, Claude Desktop, Claude Code, and Codex."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

SERVER_NAME = "apple-life-mcp"


def resolve_executable_path() -> str:
    """Resolve the absolute path to the `apple-life-mcp` console script."""
    candidate = Path(sys.argv[0]).resolve()
    if candidate.exists() and candidate.name == SERVER_NAME:
        return str(candidate)
    sibling = Path(sys.executable).resolve().parent / SERVER_NAME
    if sibling.exists():
        return str(sibling)
    return SERVER_NAME


def merge_mcp_json(
    path: Path,
    entry: dict[str, Any],
    *,
    server_name: str = SERVER_NAME,
) -> dict[str, Any]:
    """Safely insert/update `mcpServers[server_name]` in a JSON config without removing other servers."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raw = path.read_text(encoding="utf-8").strip()
        data = json.loads(raw) if raw else {}
    else:
        data = {}

    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object at root of {path}")

    servers = data.get("mcpServers")
    if servers is None:
        servers = {}
        data["mcpServers"] = servers
    if not isinstance(servers, dict):
        raise ValueError(f"Expected 'mcpServers' to be an object in {path}")

    servers[server_name] = entry

    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)
    return data


def merge_codex_toml(
    path: Path,
    command: str,
    args: list[str],
    *,
    server_name: str = SERVER_NAME,
) -> str:
    """Safely insert/update `[mcp_servers.<server_name>]` in Codex config.toml without touching other sections."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = path.read_text(encoding="utf-8") if path.exists() else ""

    args_toml = ", ".join(json.dumps(a) for a in args)
    block = f"[mcp_servers.{server_name}]\ncommand = {json.dumps(command)}\nargs = [{args_toml}]\n"

    escaped_name = re.escape(server_name)
    section_re = re.compile(rf"(?ms)^\[mcp_servers\.{escaped_name}\]\r?\n.*?(?=^\[|\Z)")

    if section_re.search(text):
        new_text = section_re.sub(block + "\n", text, count=1)
        # Avoid runaway trailing blank lines
        new_text = re.sub(r"\n{3,}$", "\n", new_text)
    else:
        sep = "\n" if text and not text.endswith("\n") else ""
        pad = "\n" if text.strip() else ""
        new_text = text + sep + pad + block

    tmp = path.with_suffix(".toml.tmp")
    tmp.write_text(new_text, encoding="utf-8")
    tmp.replace(path)
    return new_text


def default_client_paths(home: Path | None = None) -> dict[str, Path]:
    base = home or Path.home()
    return {
        "antigravity": base / ".gemini" / "config" / "mcp_config.json",
        "claude_desktop": base / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json",
        "claude_code": base / ".claude.json",
        "codex": base / ".codex" / "config.toml",
    }


def configure_clients(
    *,
    executable: str | None = None,
    home: Path | None = None,
    force_all: bool = False,
) -> list[dict[str, Any]]:
    """Register `apple-life-mcp` into Antigravity, Claude Desktop, Claude Code, and Codex."""
    exe = executable or resolve_executable_path()
    entry = {"command": exe, "args": ["mcp"]}
    paths = default_client_paths(home=home)
    results: list[dict[str, Any]] = []

    for client, cfg_path in paths.items():
        detected = cfg_path.exists() or cfg_path.parent.exists()
        if not (force_all or detected):
            results.append(
                {
                    "client": client,
                    "configured": False,
                    "path": str(cfg_path),
                    "reason": "not_detected",
                }
            )
            continue
        try:
            if client == "codex":
                merge_codex_toml(cfg_path, exe, ["mcp"])
            else:
                merge_mcp_json(cfg_path, entry)
            results.append(
                {
                    "client": client,
                    "configured": True,
                    "path": str(cfg_path),
                }
            )
        except Exception as exc:
            results.append(
                {
                    "client": client,
                    "configured": False,
                    "path": str(cfg_path),
                    "error": str(exc),
                }
            )

    return results
