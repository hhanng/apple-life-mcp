"""Low-level subprocess runner for macOS JXA, AppleScript, and `shortcuts` CLI."""

from __future__ import annotations

import json
import subprocess
from typing import Any


class BridgeError(RuntimeError):
    """Raised when a native macOS bridge command fails or lacks permissions."""


def _format_osascript_error(app_name: str, stderr: str) -> str:
    msg = stderr.strip() or "osascript exited with a non-zero status"
    if "-1743" in msg or "Not authorized to send Apple events" in msg:
        return (
            f"macOS Automation permission denied for {app_name}. "
            f"Grant access in System Settings -> Privacy & Security -> Automation, then retry. "
            f"Raw error: {msg}"
        )
    if "-600" in msg or "Application isn’t running" in msg or "Application isn't running" in msg:
        return f"{app_name} is not running or could not be launched. Raw error: {msg}"
    return f"{app_name} bridge error: {msg}"


def run_jxa(
    script: str,
    payload: dict[str, Any] | None = None,
    *,
    app_name: str = "macOS",
    timeout: int = 30,
) -> Any:
    """Execute a JXA script via stdin, passing `payload` safely as JSON in argv[0].

    The script must define `function run(argv)` and return a JSON string.
    """
    cmd = ["/usr/bin/osascript", "-l", "JavaScript", "-", json.dumps(payload or {}, ensure_ascii=False)]
    try:
        proc = subprocess.run(
            cmd,
            input=script,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise BridgeError(
            f"{app_name} timed out after {timeout}s (the app may be waiting for a macOS Automation permission prompt)."
        ) from exc
    except OSError as exc:
        raise BridgeError(f"Failed to invoke /usr/bin/osascript for {app_name}: {exc}") from exc

    if proc.returncode != 0:
        raise BridgeError(_format_osascript_error(app_name, proc.stderr or proc.stdout))

    raw = (proc.stdout or "").strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise BridgeError(f"{app_name} returned non-JSON output: {raw[:300]}") from exc


def run_applescript(
    script: str,
    args: list[str] | None = None,
    *,
    app_name: str = "macOS",
    timeout: int = 30,
) -> str:
    """Execute an AppleScript via stdin, passing user values safely as argv."""
    cmd = ["/usr/bin/osascript", "-"]
    if args:
        cmd.extend(args)
    try:
        proc = subprocess.run(
            cmd,
            input=script,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise BridgeError(
            f"{app_name} timed out after {timeout}s (the app may be waiting for a macOS Automation permission prompt)."
        ) from exc
    except OSError as exc:
        raise BridgeError(f"Failed to invoke /usr/bin/osascript for {app_name}: {exc}") from exc

    if proc.returncode != 0:
        raise BridgeError(_format_osascript_error(app_name, proc.stderr or proc.stdout))

    return (proc.stdout or "").strip()


def run_shortcuts_cli(
    args: list[str],
    *,
    input_text: str | None = None,
    timeout: int = 60,
) -> str:
    """Execute `/usr/bin/shortcuts` safely without a shell."""
    cmd = ["/usr/bin/shortcuts", *args]
    try:
        proc = subprocess.run(
            cmd,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise BridgeError(f"Shortcuts command timed out after {timeout}s.") from exc
    except OSError as exc:
        raise BridgeError(f"Failed to invoke /usr/bin/shortcuts: {exc}") from exc

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        raise BridgeError(f"Shortcuts error: {err}")

    return (proc.stdout or "").strip()
