"""Safe escaping helpers for AppleScript, JXA, HTML (Notes), and ISO-8601 date parsing."""

from __future__ import annotations

import html
import json
from datetime import date, datetime


def escape_applescript(value: str) -> str:
    """Escape a string for safe inclusion inside an AppleScript double-quoted literal."""
    cleaned = value.replace("\x00", "")
    return (
        cleaned.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\n", "\\n")
        .replace("\t", "\\t")
    )


def escape_jxa_string(value: str) -> str:
    """Return a double-quoted JavaScript/JXA string literal with safe escaping."""
    cleaned = value.replace("\x00", "")
    encoded = json.dumps(cleaned, ensure_ascii=False)
    # Escape JS line/paragraph separators that can break older JS parsers
    return encoded.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def text_to_notes_html(text: str) -> str:
    """Convert plain text to safe HTML for Apple Notes."""
    escaped = html.escape(text.replace("\x00", ""), quote=True)
    return escaped.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")


def parse_iso_datetime(value: str | None) -> datetime | None:
    """Parse an ISO-8601 datetime or date string into a local naive datetime.

    Accepts:
    - ``2026-12-31T14:30:00``
    - ``2026-12-31T14:30:00Z``
    - ``2026-12-31T14:30:00-06:00``
    - ``2026-12-31 14:30``
    - ``2026-12-31`` (interpreted as 09:00 local time? No, midnight 00:00:00)

    Timezone-aware inputs are converted to the local system timezone and stripped of tzinfo
    so macOS Calendar/Reminders receive the expected local wall-clock components.
    """
    if value is None:
        return None
    raw = value.strip()
    if not raw:
        return None
    normalized = raw[:-1] + "+00:00" if raw.endswith(("Z", "z")) else raw
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(
            f"Invalid ISO-8601 datetime {value!r}. Expected format like '2026-12-31T14:30:00' or '2026-12-31'."
        ) from exc

    if dt.tzinfo is not None:
        dt = dt.astimezone().replace(tzinfo=None)
    return dt


def require_iso_datetime(value: str, field_name: str = "datetime") -> datetime:
    """Parse a required ISO-8601 datetime, raising ValueError if missing or invalid."""
    dt = parse_iso_datetime(value)
    if dt is None:
        raise ValueError(f"Missing required ISO-8601 {field_name}.")
    return dt


def parse_iso_date(value: str | None) -> date | None:
    """Parse an ISO-8601 date or datetime string into a ``datetime.date``."""
    dt = parse_iso_datetime(value)
    return dt.date() if dt is not None else None


def datetime_to_applescript_components(dt: datetime) -> dict[str, int]:
    """Return local calendar components suitable for constructing an AppleScript date."""
    return {
        "year": dt.year,
        "month": dt.month,
        "day": dt.day,
        "seconds": dt.hour * 3600 + dt.minute * 60 + dt.second,
    }
