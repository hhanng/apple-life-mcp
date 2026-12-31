"""Unit tests for non-destructive MCP client config merging (JSON & Codex TOML)."""

from __future__ import annotations

import json
from pathlib import Path

from apple_life_mcp.clients import configure_clients, merge_codex_toml, merge_mcp_json


def test_merge_mcp_json_preserves_existing_servers_and_keys(tmp_path: Path) -> None:
    cfg = tmp_path / "mcp_config.json"
    cfg.write_text(
        json.dumps(
            {
                "theme": "dark",
                "mcpServers": {
                    "imessage-hub": {"command": "/usr/local/bin/imessage-hub", "args": ["mcp"]},
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    merge_mcp_json(cfg, {"command": "/opt/apple-life-mcp", "args": ["mcp"]})

    data = json.loads(cfg.read_text(encoding="utf-8"))
    assert data["theme"] == "dark"
    assert "imessage-hub" in data["mcpServers"]
    assert data["mcpServers"]["apple-life-mcp"] == {
        "command": "/opt/apple-life-mcp",
        "args": ["mcp"],
    }


def test_merge_codex_toml_preserves_existing_sections_and_updates_in_place(tmp_path: Path) -> None:
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        'model = "gpt-5"\n\n[mcp_servers.imessage-hub]\ncommand = "/bin/imessage-hub"\nargs = ["mcp"]\n',
        encoding="utf-8",
    )

    merge_codex_toml(cfg, "/old/apple-life-mcp", ["mcp"])
    first = cfg.read_text(encoding="utf-8")
    assert "[mcp_servers.imessage-hub]" in first
    assert '[mcp_servers.apple-life-mcp]\ncommand = "/old/apple-life-mcp"\nargs = ["mcp"]' in first

    # Re-running updates in place without duplicating the section
    merge_codex_toml(cfg, "/new/apple-life-mcp", ["mcp"])
    second = cfg.read_text(encoding="utf-8")
    assert second.count("[mcp_servers.apple-life-mcp]") == 1
    assert 'command = "/new/apple-life-mcp"' in second
    assert "[mcp_servers.imessage-hub]" in second
    assert 'model = "gpt-5"' in second


def test_configure_clients_updates_all_detected_clients(tmp_path: Path) -> None:
    # Seed all 4 client directories under fake home
    (tmp_path / ".gemini" / "config").mkdir(parents=True)
    (tmp_path / "Library" / "Application Support" / "Claude").mkdir(parents=True)
    (tmp_path / ".claude.json").write_text('{"mcpServers": {"other": {"command": "x"}}}', encoding="utf-8")
    (tmp_path / ".codex").mkdir(parents=True)

    results = configure_clients(executable="/fake/apple-life-mcp", home=tmp_path)
    by_client = {r["client"]: r for r in results}

    assert set(by_client.keys()) == {"antigravity", "claude_desktop", "claude_code", "codex"}
    assert all(r["configured"] is True for r in results)

    claude_data = json.loads((tmp_path / ".claude.json").read_text(encoding="utf-8"))
    assert "other" in claude_data["mcpServers"]
    assert claude_data["mcpServers"]["apple-life-mcp"]["command"] == "/fake/apple-life-mcp"

    codex_text = (tmp_path / ".codex" / "config.toml").read_text(encoding="utf-8")
    assert "[mcp_servers.apple-life-mcp]" in codex_text
