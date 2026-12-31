"""Unit tests for SQLite audit logging and MCP server tool registration."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from apple_life_mcp.audit import AuditLog
from apple_life_mcp.server import build_mcp_server


def test_audit_log_records_and_lists_in_reverse_chronological_order(tmp_path: Path) -> None:
    db_path = tmp_path / "audit.db"
    audit = AuditLog(db_path)

    id1 = audit.record(
        tool="calendar_create_event",
        action="create",
        target="Work",
        parameters={"title": "Standup", "start_iso": "2026-12-31T09:00:00"},
        status="ok",
        result_summary='{"created": true}',
    )
    id2 = audit.record(
        tool="mail_create_draft",
        action="draft",
        target="bob@example.com",
        parameters={"subject": "Hello"},
        status="error",
        error="Mail permission denied",
    )

    assert id1 > 0
    assert id2 > id1

    recent = audit.list_recent(limit=10)
    assert len(recent) == 2
    assert recent[0]["id"] == id2
    assert recent[0]["tool"] == "mail_create_draft"
    assert recent[0]["status"] == "error"
    assert recent[0]["error"] == "Mail permission denied"

    assert recent[1]["id"] == id1
    assert recent[1]["parameters"]["title"] == "Standup"


def test_mcp_server_registers_all_required_tools(tmp_path: Path) -> None:
    audit = AuditLog(tmp_path / "audit.db")
    mcp = build_mcp_server(audit=audit)

    # Support both mcp 2.x (_tool_manager.list_tools) and future APIs
    tool_names = {t.name for t in mcp._tool_manager.list_tools()}
    expected = {
        "calendar_list_calendars",
        "calendar_list_events",
        "calendar_create_event",
        "calendar_delete_event",
        "reminders_list_lists",
        "reminders_list",
        "reminders_add",
        "reminders_complete",
        "notes_list_folders",
        "notes_search",
        "notes_read",
        "notes_create",
        "notes_append",
        "mail_unread",
        "mail_search",
        "mail_create_draft",
        "apple_today_briefing",
        "shortcuts_list",
        "shortcuts_run",
        "audit_log",
        "contacts_search",
        "contacts_upcoming_birthdays",
        "spotlight_search",
        "finder_recent_downloads",
        "finder_reveal",
        "clipboard_read",
        "clipboard_write",
        "safari_list_tabs",
        "safari_open_url",
        "music_now_playing",
        "music_control",
        "music_play_playlist",
        "system_status",
        "system_notify",
        "system_volume",
        "system_dark_mode",
        "system_keep_awake",
        "maps_open",
        "maps_directions",
        "voicememos_list",
        "photos_list_albums",
        "photos_recent",
    }
    assert expected == tool_names


def test_mutating_tool_writes_audit_entry(tmp_path: Path) -> None:
    audit = AuditLog(tmp_path / "audit.db")
    mcp = build_mcp_server(audit=audit)
    tools_by_name = {t.name: t.fn for t in mcp._tool_manager.list_tools()}

    with patch(
        "apple_life_mcp.bridges.mail.create_draft",
        return_value={"draft_created": True, "sent": False, "to": ["a@b.com"], "subject": "Hi"},
    ):
        raw = tools_by_name["mail_create_draft"](to="a@b.com", subject="Hi", body="Test body")

    parsed = json.loads(raw)
    assert parsed["ok"] is True
    assert parsed["sent"] is False
    assert parsed["audit_id"] == 1

    log_raw = tools_by_name["audit_log"](limit=5)
    log_data = json.loads(log_raw)
    assert log_data["count"] == 1
    assert log_data["events"][0]["tool"] == "mail_create_draft"
    assert log_data["events"][0]["action"] == "draft"
