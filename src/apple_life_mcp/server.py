"""FastMCP / MCPServer exposing unified local macOS Apple ecosystem tools."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

try:
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:  # pragma: no cover - fallback for mcp 1.x
    from mcp.server.fastmcp import FastMCP  # type: ignore[no-redef]

from apple_life_mcp.audit import AuditLog
from apple_life_mcp.bridges import calendar, mail, notes, reminders, shortcuts
from apple_life_mcp.bridges.runner import BridgeError
from apple_life_mcp.security import MCP_SECURITY_INSTRUCTIONS


def _to_json(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str)


def _error_payload(exc: Exception) -> dict[str, Any]:
    return {"ok": False, "error": str(exc)}


def build_mcp_server(audit: AuditLog | None = None) -> FastMCP:
    """Construct and configure the `apple-life-mcp` FastMCP server."""
    audit_log_store = audit or AuditLog()
    mcp = FastMCP("apple-life-mcp", instructions=MCP_SECURITY_INSTRUCTIONS)

    def _run_mutating(
        *,
        tool: str,
        action: str,
        target: str,
        parameters: dict[str, Any],
        fn: Any,
    ) -> str:
        try:
            result = fn()
            audit_id = audit_log_store.record(
                tool=tool,
                action=action,
                target=target,
                parameters=parameters,
                status="ok",
                result_summary=json.dumps(result, ensure_ascii=False, default=str)[:500],
            )
            if isinstance(result, dict):
                return _to_json({"ok": True, "audit_id": audit_id, **result})
            return _to_json({"ok": True, "audit_id": audit_id, "result": result})
        except (BridgeError, ValueError) as exc:
            audit_id = audit_log_store.record(
                tool=tool,
                action=action,
                target=target,
                parameters=parameters,
                status="error",
                error=str(exc),
            )
            return _to_json({"ok": False, "audit_id": audit_id, "error": str(exc)})

    # ------------------------------------------------------------------
    # 1. Apple Calendar
    # ------------------------------------------------------------------
    @mcp.tool(
        name="calendar_list_calendars",
        description="List all Apple Calendar calendars on this Mac with writability metadata.",
    )
    def calendar_list_calendars() -> str:
        try:
            cals = calendar.list_calendars()
            return _to_json({"ok": True, "count": len(cals), "calendars": cals})
        except (BridgeError, ValueError) as exc:
            return _to_json(_error_payload(exc))

    @mcp.tool(
        name="calendar_list_events",
        description="List Apple Calendar events in a date window (days_back to days_ahead), optionally filtered by calendar_name.",
    )
    def calendar_list_events(
        days_ahead: int = 7,
        days_back: int = 0,
        calendar_name: str = "",
    ) -> str:
        try:
            events = calendar.list_events(
                days_ahead=days_ahead,
                days_back=days_back,
                calendar_name=calendar_name,
            )
            return _to_json({"ok": True, "count": len(events), "events": events})
        except (BridgeError, ValueError) as exc:
            return _to_json(_error_payload(exc))

    @mcp.tool(
        name="calendar_create_event",
        description="Create a new Apple Calendar event. start_iso and optional end_iso use ISO-8601 format (defaults to 1 hour duration). Logged to audit.db.",
    )
    def calendar_create_event(
        title: str,
        start_iso: str,
        end_iso: str = "",
        calendar_name: str = "",
        location: str = "",
        notes: str = "",
    ) -> str:
        return _run_mutating(
            tool="calendar_create_event",
            action="create",
            target=calendar_name or "default_calendar",
            parameters={
                "title": title,
                "start_iso": start_iso,
                "end_iso": end_iso,
                "calendar_name": calendar_name,
                "location": location,
                "notes": notes,
            },
            fn=lambda: calendar.create_event(
                title=title,
                start_iso=start_iso,
                end_iso=end_iso,
                calendar_name=calendar_name,
                location=location,
                notes=notes,
            ),
        )

    @mcp.tool(
        name="calendar_delete_event",
        description="Delete the first matching Apple Calendar event by exact title (case-insensitive) and optional date_iso (YYYY-MM-DD) and calendar_name. Logged to audit.db.",
    )
    def calendar_delete_event(
        title: str,
        date_iso: str = "",
        calendar_name: str = "",
    ) -> str:
        return _run_mutating(
            tool="calendar_delete_event",
            action="delete",
            target=calendar_name or "any_calendar",
            parameters={
                "title": title,
                "date_iso": date_iso,
                "calendar_name": calendar_name,
            },
            fn=lambda: calendar.delete_event(
                title=title,
                date_iso=date_iso,
                calendar_name=calendar_name,
            ),
        )

    # ------------------------------------------------------------------
    # 2. Apple Reminders
    # ------------------------------------------------------------------
    @mcp.tool(
        name="reminders_list_lists",
        description="List all Apple Reminders lists.",
    )
    def reminders_list_lists() -> str:
        try:
            lists = reminders.list_lists()
            return _to_json({"ok": True, "count": len(lists), "lists": lists})
        except (BridgeError, ValueError) as exc:
            return _to_json(_error_payload(exc))

    @mcp.tool(
        name="reminders_list",
        description="List Apple Reminders items, optionally filtered by list_name and include_completed.",
    )
    def reminders_list(
        list_name: str = "",
        include_completed: bool = False,
        limit: int = 30,
    ) -> str:
        try:
            items = reminders.list_reminders(
                list_name=list_name,
                include_completed=include_completed,
                limit=limit,
            )
            return _to_json({"ok": True, "count": len(items), "reminders": items})
        except (BridgeError, ValueError) as exc:
            return _to_json(_error_payload(exc))

    @mcp.tool(
        name="reminders_add",
        description="Add a new reminder to Apple Reminders with optional list_name, due_iso (ISO-8601), notes, and priority (0-9). Logged to audit.db.",
    )
    def reminders_add(
        title: str,
        list_name: str = "",
        due_iso: str = "",
        notes: str = "",
        priority: int = 0,
    ) -> str:
        return _run_mutating(
            tool="reminders_add",
            action="create",
            target=list_name or "default_list",
            parameters={
                "title": title,
                "list_name": list_name,
                "due_iso": due_iso,
                "notes": notes,
                "priority": priority,
            },
            fn=lambda: reminders.add_reminder(
                title=title,
                list_name=list_name,
                due_iso=due_iso,
                notes=notes,
                priority=priority,
            ),
        )

    @mcp.tool(
        name="reminders_complete",
        description="Mark a matching open Apple Reminder as completed by exact title (case-insensitive) and optional list_name. Logged to audit.db.",
    )
    def reminders_complete(
        title: str,
        list_name: str = "",
    ) -> str:
        return _run_mutating(
            tool="reminders_complete",
            action="complete",
            target=list_name or "any_list",
            parameters={"title": title, "list_name": list_name},
            fn=lambda: reminders.complete_reminder(title=title, list_name=list_name),
        )

    # ------------------------------------------------------------------
    # 3. Apple Notes
    # ------------------------------------------------------------------
    @mcp.tool(
        name="notes_list_folders",
        description="List all Apple Notes folders and their note counts.",
    )
    def notes_list_folders() -> str:
        try:
            folders = notes.list_folders()
            return _to_json({"ok": True, "count": len(folders), "folders": folders})
        except (BridgeError, ValueError) as exc:
            return _to_json(_error_payload(exc))

    @mcp.tool(
        name="notes_search",
        description="Search Apple Notes by title or body text, optionally restricted to a folder.",
    )
    def notes_search(
        query: str = "",
        folder: str = "",
        limit: int = 20,
    ) -> str:
        try:
            found = notes.search_notes(query=query, folder=folder, limit=limit)
            return _to_json({"ok": True, "count": len(found), "notes": found})
        except (BridgeError, ValueError) as exc:
            return _to_json(_error_payload(exc))

    @mcp.tool(
        name="notes_read",
        description="Read the full plaintext content and metadata of an Apple Note by exact title (case-insensitive).",
    )
    def notes_read(
        title: str,
        folder: str = "",
    ) -> str:
        try:
            note = notes.read_note(title=title, folder=folder)
            return _to_json({"ok": bool(note.get("found")), **note})
        except (BridgeError, ValueError) as exc:
            return _to_json(_error_payload(exc))

    @mcp.tool(
        name="notes_create",
        description="Create a new Apple Note with title and body in an optional folder (creates folder if missing). Logged to audit.db.",
    )
    def notes_create(
        title: str,
        body: str,
        folder: str = "",
    ) -> str:
        return _run_mutating(
            tool="notes_create",
            action="create",
            target=folder or "default_folder",
            parameters={"title": title, "body_length": len(body), "folder": folder},
            fn=lambda: notes.create_note(title=title, body=body, folder=folder),
        )

    @mcp.tool(
        name="notes_append",
        description="Append text to an existing Apple Note matched by title (case-insensitive). Logged to audit.db.",
    )
    def notes_append(
        title: str,
        text: str,
        folder: str = "",
    ) -> str:
        return _run_mutating(
            tool="notes_append",
            action="edit",
            target=folder or "any_folder",
            parameters={"title": title, "text_length": len(text), "folder": folder},
            fn=lambda: notes.append_note(title=title, text=text, folder=folder),
        )

    # ------------------------------------------------------------------
    # 4. Apple Mail (UNTRUSTED wrapper + draft-only compose)
    # ------------------------------------------------------------------
    @mcp.tool(
        name="mail_unread",
        description="List unread Apple Mail messages (default INBOX). All email content is wrapped as UNTRUSTED_EXTERNAL_DATA with prompt-injection scanning.",
    )
    def mail_unread(
        limit: int = 15,
        mailbox: str = "INBOX",
    ) -> str:
        try:
            envelope = mail.list_unread(limit=limit, mailbox=mailbox)
            return _to_json({"ok": True, **envelope})
        except (BridgeError, ValueError) as exc:
            return _to_json(_error_payload(exc))

    @mcp.tool(
        name="mail_search",
        description="Search Apple Mail INBOX by subject, sender, or body text. All email content is wrapped as UNTRUSTED_EXTERNAL_DATA with prompt-injection scanning.",
    )
    def mail_search(
        query: str,
        limit: int = 15,
    ) -> str:
        try:
            envelope = mail.search_mail(query=query, limit=limit)
            return _to_json({"ok": True, **envelope})
        except (BridgeError, ValueError) as exc:
            return _to_json(_error_payload(exc))

    @mcp.tool(
        name="mail_create_draft",
        description="Create a visible email draft in Apple Mail. NEVER auto-sends—user must review and send manually. Logged to audit.db.",
    )
    def mail_create_draft(
        to: str,
        subject: str,
        body: str,
    ) -> str:
        return _run_mutating(
            tool="mail_create_draft",
            action="draft",
            target=to,
            parameters={"to": to, "subject": subject, "body_length": len(body)},
            fn=lambda: mail.create_draft(to=to, subject=subject, body=body),
        )

    # ------------------------------------------------------------------
    # 5. Daily Snapshot, Shortcuts & Audit Log
    # ------------------------------------------------------------------
    @mcp.tool(
        name="apple_today_briefing",
        description="Single-call daily snapshot returning today's Apple Calendar events, open/due Apple Reminders, and unread Apple Mail count.",
    )
    def apple_today_briefing() -> str:
        now = datetime.now()
        today_str = now.strftime("%Y-%m-%d")
        briefing: dict[str, Any] = {
            "ok": True,
            "date": today_str,
            "generated_at": now.isoformat(timespec="seconds"),
        }

        try:
            cal_events = calendar.list_events(days_ahead=0, days_back=0)
            briefing["calendar"] = {"ok": True, "count": len(cal_events), "events": cal_events}
        except (BridgeError, ValueError) as exc:
            briefing["calendar"] = {"ok": False, "error": str(exc), "events": []}

        try:
            open_rems = reminders.list_reminders(include_completed=False, limit=50)
            end_of_today = now.replace(hour=23, minute=59, second=59, microsecond=999999)
            due_soon: list[dict[str, Any]] = []
            other_open: list[dict[str, Any]] = []
            for rem in open_rems:
                due_iso = rem.get("due_iso", "")
                if due_iso:
                    try:
                        due_dt = datetime.fromisoformat(due_iso.replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
                        if due_dt <= end_of_today:
                            due_soon.append(rem)
                            continue
                    except ValueError:
                        pass
                other_open.append(rem)
            briefing["reminders"] = {
                "ok": True,
                "open_count": len(open_rems),
                "due_today_or_overdue": due_soon,
                "other_open": other_open[:20],
            }
        except (BridgeError, ValueError) as exc:
            briefing["reminders"] = {"ok": False, "error": str(exc), "open_count": 0}

        try:
            unread = mail.get_unread_count()
            briefing["mail"] = {"ok": True, "unread_count": unread}
        except (BridgeError, ValueError) as exc:
            briefing["mail"] = {"ok": False, "error": str(exc), "unread_count": None}

        return _to_json(briefing)

    @mcp.tool(
        name="shortcuts_list",
        description="List available macOS Shortcuts (e.g., Focus modes, automations).",
    )
    def shortcuts_list() -> str:
        try:
            names = shortcuts.list_shortcuts()
            return _to_json({"ok": True, "count": len(names), "shortcuts": names})
        except (BridgeError, ValueError) as exc:
            return _to_json(_error_payload(exc))

    @mcp.tool(
        name="shortcuts_run",
        description="Trigger a macOS Shortcut by name with optional input_text. Logged to audit.db.",
    )
    def shortcuts_run(
        name: str,
        input_text: str = "",
    ) -> str:
        return _run_mutating(
            tool="shortcuts_run",
            action="run_shortcut",
            target=name,
            parameters={"name": name, "has_input": bool(input_text)},
            fn=lambda: shortcuts.run_shortcut(name=name, input_text=input_text),
        )

    @mcp.tool(
        name="audit_log",
        description="Inspect recent mutating tool calls recorded in ~/.apple-life-mcp/audit.db.",
    )
    def audit_log(limit: int = 20) -> str:
        events = audit_log_store.list_recent(limit=limit)
        return _to_json(
            {
                "ok": True,
                "db_path": str(audit_log_store.db_path),
                "count": len(events),
                "events": events,
            }
        )

    return mcp
