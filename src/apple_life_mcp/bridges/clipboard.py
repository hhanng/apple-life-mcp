"""macOS Clipboard bridge (`pbpaste` / `pbcopy`) with UNTRUSTED_EXTERNAL_DATA wrapping."""

from __future__ import annotations

import subprocess
from typing import Any

from apple_life_mcp.bridges.runner import BridgeError
from apple_life_mcp.security import wrap_untrusted_text


def read_clipboard(*, max_chars: int = 20000) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            ["/usr/bin/pbpaste"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        raise BridgeError(f"Failed to read clipboard: {exc}") from exc

    if proc.returncode != 0:
        raise BridgeError(f"pbpaste failed: {(proc.stderr or '').strip()}")

    raw = proc.stdout or ""
    truncated = len(raw) > max_chars
    envelope = wrap_untrusted_text(raw[:max_chars], source="macos_clipboard")
    envelope["truncated"] = truncated
    envelope["length"] = len(raw)
    return envelope


def write_clipboard(*, text: str) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            ["/usr/bin/pbcopy"],
            input=text,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        raise BridgeError(f"Failed to write clipboard: {exc}") from exc

    if proc.returncode != 0:
        raise BridgeError(f"pbcopy failed: {(proc.stderr or '').strip()}")

    return {"written": True, "length": len(text)}
