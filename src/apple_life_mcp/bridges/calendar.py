"""Apple Calendar bridge using JXA (osascript -l JavaScript)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from apple_life_mcp.bridges.runner import BridgeError, run_jxa
from apple_life_mcp.escaping import parse_iso_date, parse_iso_datetime, require_iso_datetime

_JXA_LIST_CALENDARS = r"""
function run(argv) {
    const app = Application("Calendar");
    const cals = app.calendars();
    const out = [];
    for (let i = 0; i < cals.length; i++) {
        const c = cals[i];
        let writable = true;
        try { writable = Boolean(c.writable()); } catch (e) {}
        let desc = "";
        try { desc = c.description() || ""; } catch (e) {}
        out.push({
            name: String(c.name()),
            writable: writable,
            description: String(desc),
        });
    }
    return JSON.stringify(out);
}
"""

_JXA_LIST_EVENTS = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const startMs = payload.start_ms;
    const endMs = payload.end_ms;
    const calFilter = (payload.calendar_name || "").trim().toLowerCase();

    const startDate = new Date(startMs);
    const endDate = new Date(endMs);

    const app = Application("Calendar");
    const cals = app.calendars();
    const events = [];

    for (let i = 0; i < cals.length; i++) {
        const cal = cals[i];
        const calName = String(cal.name());
        if (calFilter && calName.toLowerCase() !== calFilter) {
            continue;
        }
        try {
            const matched = cal.events.whose({
                _and: [
                    { startDate: { _greaterThanEquals: startDate } },
                    { startDate: { _lessThanEquals: endDate } },
                ],
            });
            const summaries = matched.summary();
            if (!summaries || summaries.length === 0) {
                continue;
            }
            const starts = matched.startDate();
            const ends = matched.endDate();
            const locations = matched.location();
            const descriptions = matched.description();
            const uids = matched.uid();
            const allDays = matched.alldayEvent();

            for (let j = 0; j < summaries.length; j++) {
                const s = starts[j];
                const e = ends[j];
                events.push({
                    uid: uids[j] ? String(uids[j]) : "",
                    title: summaries[j] ? String(summaries[j]) : "(Untitled)",
                    calendar: calName,
                    start_iso: s ? new Date(s).toISOString() : "",
                    end_iso: e ? new Date(e).toISOString() : "",
                    all_day: Boolean(allDays[j]),
                    location: locations[j] ? String(locations[j]) : "",
                    notes: descriptions[j] ? String(descriptions[j]) : "",
                });
            }
        } catch (err) {
            // Skip unreadable or subscribed calendars that fail Apple Event queries
        }
    }

    events.sort((a, b) => (a.start_iso || "").localeCompare(b.start_iso || ""));
    return JSON.stringify(events);
}
"""

_JXA_CREATE_EVENT = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const app = Application("Calendar");
    const cals = app.calendars();
    let targetCal = null;
    const requested = (payload.calendar_name || "").trim().toLowerCase();

    if (requested) {
        for (let i = 0; i < cals.length; i++) {
            if (String(cals[i].name()).toLowerCase() === requested) {
                targetCal = cals[i];
                break;
            }
        }
        if (!targetCal) {
            throw new Error("Calendar not found: " + payload.calendar_name);
        }
    } else {
        for (let i = 0; i < cals.length; i++) {
            try {
                if (cals[i].writable()) {
                    targetCal = cals[i];
                    break;
                }
            } catch (e) {}
        }
        if (!targetCal && cals.length > 0) {
            targetCal = cals[0];
        }
    }

    if (!targetCal) {
        throw new Error("No writable Calendar found.");
    }

    const startDate = new Date(
        payload.start.year,
        payload.start.month - 1,
        payload.start.day,
        payload.start.hour,
        payload.start.minute,
        payload.start.second
    );
    const endDate = new Date(
        payload.end.year,
        payload.end.month - 1,
        payload.end.day,
        payload.end.hour,
        payload.end.minute,
        payload.end.second
    );

    const props = {
        summary: payload.title,
        startDate: startDate,
        endDate: endDate,
    };
    if (payload.location) props.location = payload.location;
    if (payload.notes) props.description = payload.notes;

    const ev = app.Event(props);
    targetCal.events.push(ev);

    let uid = "";
    try { uid = String(ev.uid()); } catch (e) {}

    return JSON.stringify({
        created: true,
        uid: uid,
        title: payload.title,
        calendar: String(targetCal.name()),
        start_iso: startDate.toISOString(),
        end_iso: endDate.toISOString(),
        location: payload.location || "",
        notes: payload.notes || "",
    });
}
"""

_JXA_DELETE_EVENT = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const targetTitle = payload.title.trim().toLowerCase();
    const calFilter = (payload.calendar_name || "").trim().toLowerCase();
    const dateFilter = payload.date_filter || null; // {year, month, day} or null

    const app = Application("Calendar");
    const cals = app.calendars();

    for (let i = 0; i < cals.length; i++) {
        const cal = cals[i];
        const calName = String(cal.name());
        if (calFilter && calName.toLowerCase() !== calFilter) {
            continue;
        }
        try {
            let candidates;
            if (dateFilter) {
                const dayStart = new Date(dateFilter.year, dateFilter.month - 1, dateFilter.day, 0, 0, 0);
                const dayEnd = new Date(dateFilter.year, dateFilter.month - 1, dateFilter.day, 23, 59, 59);
                candidates = cal.events.whose({
                    _and: [
                        { startDate: { _greaterThanEquals: dayStart } },
                        { startDate: { _lessThanEquals: dayEnd } },
                    ],
                })();
            } else {
                candidates = cal.events.whose({ summary: payload.title.trim() })();
            }

            for (let j = 0; j < candidates.length; j++) {
                const ev = candidates[j];
                const summary = String(ev.summary() || "").trim();
                if (summary.toLowerCase() !== targetTitle) {
                    continue;
                }
                const startIso = ev.startDate() ? new Date(ev.startDate()).toISOString() : "";
                let uid = "";
                try { uid = String(ev.uid()); } catch (e) {}
                ev.delete();
                return JSON.stringify({
                    deleted: true,
                    uid: uid,
                    title: summary,
                    calendar: calName,
                    start_iso: startIso,
                });
            }
        } catch (err) {
            // Continue searching other calendars
        }
    }

    return JSON.stringify({
        deleted: false,
        title: payload.title,
        calendar: payload.calendar_name || "",
        error: "No matching calendar event found.",
    });
}
"""


def list_calendars() -> list[dict[str, Any]]:
    result = run_jxa(_JXA_LIST_CALENDARS, app_name="Calendar", timeout=20)
    return list(result or [])


def list_events(
    *,
    days_ahead: int = 7,
    days_back: int = 0,
    calendar_name: str = "",
) -> list[dict[str, Any]]:
    now = datetime.now()
    start_dt = (now - timedelta(days=max(0, int(days_back)))).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    end_dt = (now + timedelta(days=max(0, int(days_ahead)))).replace(
        hour=23, minute=59, second=59, microsecond=999000
    )
    result = run_jxa(
        _JXA_LIST_EVENTS,
        {
            "start_ms": int(start_dt.timestamp() * 1000),
            "end_ms": int(end_dt.timestamp() * 1000),
            "calendar_name": calendar_name.strip(),
        },
        app_name="Calendar",
        timeout=30,
    )
    return list(result or [])


def create_event(
    *,
    title: str,
    start_iso: str,
    end_iso: str = "",
    calendar_name: str = "",
    location: str = "",
    notes: str = "",
) -> dict[str, Any]:
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("Event title cannot be empty.")

    start_dt = require_iso_datetime(start_iso, "start_iso")
    end_dt = parse_iso_datetime(end_iso) if end_iso.strip() else (start_dt + timedelta(hours=1))
    assert end_dt is not None
    if end_dt <= start_dt:
        raise ValueError("end_iso must be after start_iso.")

    result = run_jxa(
        _JXA_CREATE_EVENT,
        {
            "title": clean_title,
            "calendar_name": calendar_name.strip(),
            "location": location.strip(),
            "notes": notes.strip(),
            "start": {
                "year": start_dt.year,
                "month": start_dt.month,
                "day": start_dt.day,
                "hour": start_dt.hour,
                "minute": start_dt.minute,
                "second": start_dt.second,
            },
            "end": {
                "year": end_dt.year,
                "month": end_dt.month,
                "day": end_dt.day,
                "hour": end_dt.hour,
                "minute": end_dt.minute,
                "second": end_dt.second,
            },
        },
        app_name="Calendar",
        timeout=25,
    )
    if not isinstance(result, dict):
        raise BridgeError("Calendar did not return event creation confirmation.")
    return result


def delete_event(
    *,
    title: str,
    date_iso: str = "",
    calendar_name: str = "",
) -> dict[str, Any]:
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("Event title cannot be empty.")

    parsed_date = parse_iso_date(date_iso) if date_iso.strip() else None
    date_filter = (
        {"year": parsed_date.year, "month": parsed_date.month, "day": parsed_date.day}
        if parsed_date
        else None
    )
    result = run_jxa(
        _JXA_DELETE_EVENT,
        {
            "title": clean_title,
            "calendar_name": calendar_name.strip(),
            "date_filter": date_filter,
        },
        app_name="Calendar",
        timeout=25,
    )
    if not isinstance(result, dict):
        raise BridgeError("Calendar did not return event deletion confirmation.")
    return result
