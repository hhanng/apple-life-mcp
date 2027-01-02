# apple-life-mcp

A 100% local macOS MCP server that unifies the Apple ecosystem — **Calendar**, **Reminders**, **Notes**, **Mail**, **Contacts**, **Spotlight & Finder**, **Clipboard**, **Safari**, **Apple Music**, **System Controls**, **Apple Maps**, **Voice Memos**, **Apple Photos**, and **Shortcuts/Focus** — behind a single stdio MCP interface (42 tools) shared across Antigravity, Claude Desktop, Claude Code, Codex, and Mochi.

Zero paid APIs. Zero cloud dependencies. Native macOS bridges (`osascript` / JXA / `mdfind` / `pbcopy` / `pbpaste` / `pmset` / `caffeinate` / `shortcuts` CLI), prompt-injection boundaries for external data, and a local SQLite audit log for every mutation.

## Demo

![Animated tutorial: how apple-life-mcp works](demo.gif)

## Security Model

1. **Untrusted Data Boundaries**: External Apple Mail (`mail_unread`, `mail_search`), Clipboard (`clipboard_read`), and Safari tabs (`safari_list_tabs`) are wrapped in explicit `UNTRUSTED_EXTERNAL_DATA` envelopes with a `security_notice`, randomized `data_boundary_id`, invisible-Unicode stripping, and prompt-injection heuristic scoring.
2. **Draft-Only Mail**: `mail_create_draft` only opens a visible draft in Mail.app — it never auto-sends emails.
3. **Zero Script Injection**: JXA and AppleScript bridges pass all user parameters via structured JSON `argv` rather than string interpolation into script source.
4. **Local SQLite Audit Log**: Every mutating tool call is logged to `~/.apple-life-mcp/audit.db` (`0600` permissions) and inspectable via `audit_log()`.
5. **No Secrets Exposure**: Passwords / Keychain are intentionally excluded.

## Available MCP Tools (42)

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

### Apple Contacts
- `contacts_search(query="", limit=20)`
- `contacts_upcoming_birthdays(days_ahead=14)`

### Spotlight & Finder
- `spotlight_search(query="", folder="", kind="", limit=20)`
- `finder_recent_downloads(limit=15)`
- `finder_reveal(path)`

### Clipboard
- `clipboard_read()` — wrapped as `UNTRUSTED_EXTERNAL_DATA`
- `clipboard_write(text)`

### Safari
- `safari_list_tabs()` — wrapped as `UNTRUSTED_EXTERNAL_DATA`
- `safari_open_url(url)` — `http://` and `https://` only

### Apple Music
- `music_now_playing()`
- `music_control(action)` — `play`, `pause`, `playpause`, `next`, `previous`
- `music_play_playlist(name)`

### macOS System & Ambient Control
- `system_status()` — battery, charging state, Dark Mode, output volume
- `system_notify(title, message, subtitle="")`
- `system_volume(level)`
- `system_dark_mode(enabled)`
- `system_keep_awake(minutes=30)` — bounded `caffeinate` (1–480 min)

### Apple Maps
- `maps_open(query)`
- `maps_directions(destination, mode="driving")` — `driving`, `walking`, `transit`, `cycling`

### Voice Memos & Apple Photos
- `voicememos_list(limit=15)`
- `photos_list_albums()`
- `photos_recent(limit=15)`

### Daily Snapshot, Shortcuts & Audit
- `apple_today_briefing()` — today's Calendar events + open/due Reminders + unread Mail count + upcoming birthdays + system status
- `shortcuts_list()` / `shortcuts_run(name, input_text="")`
- `audit_log(limit=20)`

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

## Development & Tests

```bash
.venv/bin/pytest -v
```

## License

MIT
