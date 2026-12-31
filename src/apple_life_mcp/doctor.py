"""macOS Automation & CLI readiness checks (`apple-life-mcp doctor`)."""

from __future__ import annotations

import platform
from typing import Any, Callable

from apple_life_mcp.audit import AuditLog
from apple_life_mcp.bridges import calendar, mail, notes, reminders, shortcuts


def _probe(name: str, fn: Callable[[], str]) -> dict[str, Any]:
    try:
        detail = fn()
        return {"service": name, "ok": True, "detail": detail}
    except Exception as exc:
        return {
            "service": name,
            "ok": False,
            "error": str(exc),
            "fix": (
                f"Grant macOS Automation permission for {name} in "
                "System Settings -> Privacy & Security -> Automation."
            ),
        }


def run_doctor() -> dict[str, Any]:
    """Run read-only probes against Calendar, Reminders, Notes, Mail, Shortcuts, and audit.db."""
    checks = [
        _probe(
            "Apple Calendar",
            lambda: f"{len(calendar.list_calendars())} calendar(s) accessible",
        ),
        _probe(
            "Apple Reminders",
            lambda: f"{len(reminders.list_lists())} list(s) accessible",
        ),
        _probe(
            "Apple Notes",
            lambda: f"{len(notes.list_folders())} folder(s) accessible",
        ),
        _probe(
            "Apple Mail",
            lambda: f"INBOX accessible ({mail.get_unread_count()} unread)",
        ),
        _probe(
            "macOS Shortcuts",
            lambda: f"{len(shortcuts.list_shortcuts())} shortcut(s) available",
        ),
        _probe(
            "SQLite Audit Log",
            lambda: f"writable at {AuditLog().db_path}",
        ),
    ]
    all_ok = all(c["ok"] for c in checks)
    return {
        "ok": all_ok,
        "platform": platform.platform(),
        "checks": checks,
    }
