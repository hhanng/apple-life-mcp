"""macOS Shortcuts CLI bridge (`/usr/bin/shortcuts`)."""

from __future__ import annotations

from typing import Any

from apple_life_mcp.bridges.runner import run_shortcuts_cli


def list_shortcuts() -> list[str]:
    output = run_shortcuts_cli(["list"], timeout=15)
    return [line.strip() for line in output.splitlines() if line.strip()]


def run_shortcut(*, name: str, input_text: str = "") -> dict[str, Any]:
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Shortcut name cannot be empty.")

    args = ["run", clean_name]
    output = run_shortcuts_cli(
        args,
        input_text=input_text if input_text else None,
        timeout=60,
    )
    return {
        "ran": True,
        "name": clean_name,
        "output": output,
    }
