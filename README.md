# apple-life-mcp

A 100% local macOS MCP server that unifies **Apple Calendar**, **Apple Reminders**, **Apple Notes**, **Apple Mail**, and **macOS Shortcuts/Focus** behind a single stdio MCP interface — shared across Antigravity, Claude Desktop, Claude Code, Codex, and Mochi.

Zero paid APIs. Zero cloud dependencies. Native macOS bridges (`osascript` / JXA / `shortcuts` CLI), prompt-injection boundaries for external Mail, and a local SQLite audit log for every mutation.

## Security Model

1. **Untrusted Mail Boundary**: Every message returned by `mail_unread` and `mail_search` is wrapped in an explicit `UNTRUSTED_EXTERNAL_DATA` envelope with a `security_notice`, randomized `data_boundary_id`, invisible-Unicode stripping, and prompt-injection heuristic scoring.
2. **Draft-Only Mail**: `mail_create_draft` only opens a draft in Mail.app — it never auto-sends emails.
3. **Zero Script Injection**: JXA and AppleScript bridges pass all user parameters via structured JSON `argv` rather than string interpolation into script source.
4. **Local SQLite Audit Log**: Every mutating tool call (`calendar_create_event`, `calendar_delete_event`, `reminders_add`, `reminders_complete`, `notes_create`, `notes_append`, `mail_create_draft`, `shortcuts_run`) is logged to `~/.apple-life-mcp/audit.db` (`0600` permissions) and inspectable via `audit_log()`.

## Available MCP Tools

### Apple Calendar
- `calendar_list_calendars()`
- `calendar_list_events(days_ahead=7, days_back=0, calendar_name="")`
- `calendar_create_event(title, start_iso, end_iso="", calendar_name="", location="", notes="")`
- `calendar_delete_event(title, date_iso="", calendar_name="")`

### Apple Reminders
- `reminders_list_lists()`
- `reminders_list(list_name="", include_completed=False, limit=30)`
- `reminders_add(title, list_name="", due_iso="", notes="", priority=0)`
- `reminders_complete(title, list_name="")`

### Apple Notes
- `notes_list_folders()`
- `notes_search(query="", folder="", limit=20)`
- `notes_read(title, folder="")`
- `notes_create(title, body, folder="")`
- `notes_append(title, text, folder="")`

### Apple Mail
- `mail_unread(limit=15, mailbox="INBOX")` — wrapped as `UNTRUSTED_EXTERNAL_DATA`
- `mail_search(query, limit=15)` — wrapped as `UNTRUSTED_EXTERNAL_DATA`
- `mail_create_draft(to, subject, body)` — creates a draft only, never sends

### Daily Snapshot, Shortcuts & Audit
- `apple_today_briefing()` — today's Calendar events + open/due Reminders + unread Mail count
- `shortcuts_list()` — list available macOS Shortcuts
- `shortcuts_run(name, input_text="")` — trigger a macOS Shortcut (e.g., Focus modes)
- `audit_log(limit=20)` — inspect recent mutating tool calls

## Quick Start

```bash
# Install dependencies into .venv
uv sync --extra dev

# Check macOS Automation permissions
.venv/bin/apple-life-mcp doctor

# Register into Antigravity, Claude Desktop, Claude Code, and Codex
.venv/bin/apple-life-mcp configure-clients

# Run stdio MCP server (invoked automatically by your MCP clients)
.venv/bin/apple-life-mcp mcp
```

## macOS Permissions

The first time you run `apple-life-mcp doctor` or invoke a tool, macOS will prompt you to grant **Automation** access under:
**System Settings → Privacy & Security → Automation** for Calendar, Reminders, Notes, and Mail.

## Development & Tests

```bash
.venv/bin/pytest -v
```

## License

MIT
