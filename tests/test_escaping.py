"""Unit tests for AppleScript/JXA/HTML escaping and ISO-8601 date parsing."""

from __future__ import annotations

import json
from datetime import date, datetime

import pytest

from apple_life_mcp.escaping import (
    datetime_to_applescript_components,
    escape_applescript,
    escape_jxa_string,
    parse_iso_date,
    parse_iso_datetime,
    require_iso_datetime,
    text_to_notes_html,
)


def test_escape_applescript_handles_quotes_backslashes_and_newlines() -> None:
    raw = 'Hello "world" \\ path\r\nLine 2\tindented\x00'
    escaped = escape_applescript(raw)
    assert escaped == 'Hello \\"world\\" \\\\ path\\nLine 2\\tindented'
    assert "\x00" not in escaped


def test_escape_jxa_string_produces_valid_js_literal() -> None:
    raw = 'Quote "here" \\ slash\nline2\u2028sep\u2029para\x00'
    escaped = escape_jxa_string(raw)
    assert escaped.startswith('"') and escaped.endswith('"')
    assert "\\u2028" in escaped
    assert "\\u2029" in escaped
    assert "\x00" not in escaped
    # Round-trips cleanly through JSON
    decoded = json.loads(escaped)
    assert decoded == 'Quote "here" \\ slash\nline2\u2028sep\u2029para'


def test_text_to_notes_html_escapes_script_tags_and_converts_newlines() -> None:
    raw = '<script>alert("xss")</script>\nLine 2 & more'
    result = text_to_notes_html(raw)
    assert "<script>" not in result
    assert "&lt;script&gt;" in result
    assert "<br>Line 2 &amp; more" in result


def test_parse_iso_datetime_variants() -> None:
    assert parse_iso_datetime(None) is None
    assert parse_iso_datetime("   ") is None

    dt_naive = parse_iso_datetime("2026-12-31T14:30:00")
    assert dt_naive == datetime(2026, 12, 31, 14, 30, 0)

    dt_space = parse_iso_datetime("2026-12-31 09:15")
    assert dt_space == datetime(2026, 12, 31, 9, 15, 0)

    dt_date_only = parse_iso_datetime("2026-12-31")
    assert dt_date_only == datetime(2026, 12, 31, 0, 0, 0)

    dt_utc = parse_iso_datetime("2026-12-31T20:00:00Z")
    assert dt_utc is not None
    assert dt_utc.tzinfo is None


def test_parse_iso_datetime_invalid_raises() -> None:
    with pytest.raises(ValueError, match="Invalid ISO-8601"):
        parse_iso_datetime("not-a-date")


def test_require_iso_datetime_missing_raises() -> None:
    with pytest.raises(ValueError, match="Missing required"):
        require_iso_datetime("", "start_iso")


def test_parse_iso_date_and_applescript_components() -> None:
    assert parse_iso_date("2026-12-31T18:45:10") == date(2026, 12, 31)
    assert parse_iso_date("") is None

    comp = datetime_to_applescript_components(datetime(2026, 12, 31, 1, 2, 3))
    assert comp == {"year": 2026, "month": 12, "day": 31, "seconds": 3723}
