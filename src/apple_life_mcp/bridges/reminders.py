"""Apple Reminders bridge using JXA (osascript -l JavaScript)."""

from __future__ import annotations

from typing import Any

from apple_life_mcp.bridges.runner import BridgeError, run_jxa
from apple_life_mcp.escaping import parse_iso_datetime

_JXA_LIST_LISTS = r"""
function run(argv) {
    const app = Application("Reminders");
    const lists = app.lists();
    const out = [];
    for (let i = 0; i < lists.length; i++) {
        out.push({
            id: String(lists[i].id()),
            name: String(lists[i].name()),
        });
    }
    return JSON.stringify(out);
}
"""

_JXA_LIST_REMINDERS = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const listFilter = (payload.list_name || "").trim().toLowerCase();
    const includeCompleted = Boolean(payload.include_completed);
    const limit = Math.max(1, Math.min(Number(payload.limit || 30), 200));

    const app = Application("Reminders");
    const lists = app.lists();
    const out = [];

    for (let i = 0; i < lists.length; i++) {
        if (out.length >= limit) break;
        const lst = lists[i];
        const lstName = String(lst.name());
        if (listFilter && lstName.toLowerCase() !== listFilter) {
            continue;
        }
        try {
            const target = includeCompleted ? lst.reminders : lst.reminders.whose({ completed: false });
            const names = target.name();
            if (!names || names.length === 0) continue;
            const ids = target.id();
            const dueDates = target.dueDate();
            const bodies = target.body();
            const priorities = target.priority();
            const completedFlags = target.completed();

            for (let j = 0; j < names.length && out.length < limit; j++) {
                const due = dueDates[j];
                out.push({
                    id: ids[j] ? String(ids[j]) : "",
                    title: names[j] ? String(names[j]) : "(Untitled)",
                    list: lstName,
                    due_iso: due ? new Date(due).toISOString() : "",
                    notes: bodies[j] ? String(bodies[j]) : "",
                    priority: Number(priorities[j] || 0),
                    completed: Boolean(completedFlags[j]),
                });
            }
        } catch (err) {
            // Skip lists that cannot be queried
        }
    }

    return JSON.stringify(out);
}
"""

_JXA_ADD_REMINDER = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const app = Application("Reminders");
    let targetList = null;
    const requested = (payload.list_name || "").trim().toLowerCase();

    if (requested) {
        const lists = app.lists();
        for (let i = 0; i < lists.length; i++) {
            if (String(lists[i].name()).toLowerCase() === requested) {
                targetList = lists[i];
                break;
            }
        }
        if (!targetList) {
            throw new Error("Reminders list not found: " + payload.list_name);
        }
    } else {
        targetList = app.defaultList();
    }

    const props = {
        name: payload.title,
        priority: payload.priority,
    };
    if (payload.notes) props.body = payload.notes;
    if (payload.due) {
        props.dueDate = new Date(
            payload.due.year,
            payload.due.month - 1,
            payload.due.day,
            payload.due.hour,
            payload.due.minute,
            payload.due.second
        );
    }

    const rem = app.Reminder(props);
    targetList.reminders.push(rem);

    let remId = "";
    try { remId = String(rem.id()); } catch (e) {}

    return JSON.stringify({
        created: true,
        id: remId,
        title: payload.title,
        list: String(targetList.name()),
        due_iso: props.dueDate ? props.dueDate.toISOString() : "",
        priority: payload.priority,
        notes: payload.notes || "",
    });
}
"""

_JXA_COMPLETE_REMINDER = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const targetTitle = payload.title.trim().toLowerCase();
    const listFilter = (payload.list_name || "").trim().toLowerCase();

    const app = Application("Reminders");
    const lists = app.lists();

    for (let i = 0; i < lists.length; i++) {
        const lst = lists[i];
        const lstName = String(lst.name());
        if (listFilter && lstName.toLowerCase() !== listFilter) {
            continue;
        }
        try {
            const openRems = lst.reminders.whose({ completed: false })();
            for (let j = 0; j < openRems.length; j++) {
                const rem = openRems[j];
                const name = String(rem.name() || "").trim();
                if (name.toLowerCase() === targetTitle) {
                    rem.completed = true;
                    return JSON.stringify({
                        completed: true,
                        id: String(rem.id()),
                        title: name,
                        list: lstName,
                    });
                }
            }
        } catch (err) {
            // Continue searching other lists
        }
    }

    return JSON.stringify({
        completed: false,
        title: payload.title,
        list: payload.list_name || "",
        error: "No matching open reminder found.",
    });
}
"""


def list_lists() -> list[dict[str, Any]]:
    result = run_jxa(_JXA_LIST_LISTS, app_name="Reminders", timeout=20)
    return list(result or [])


def list_reminders(
    *,
    list_name: str = "",
    include_completed: bool = False,
    limit: int = 30,
) -> list[dict[str, Any]]:
    result = run_jxa(
        _JXA_LIST_REMINDERS,
        {
            "list_name": list_name.strip(),
            "include_completed": bool(include_completed),
            "limit": max(1, min(int(limit), 200)),
        },
        app_name="Reminders",
        timeout=25,
    )
    return list(result or [])


def add_reminder(
    *,
    title: str,
    list_name: str = "",
    due_iso: str = "",
    notes: str = "",
    priority: int = 0,
) -> dict[str, Any]:
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("Reminder title cannot be empty.")

    due_dt = parse_iso_datetime(due_iso) if due_iso.strip() else None
    due_payload = (
        {
            "year": due_dt.year,
            "month": due_dt.month,
            "day": due_dt.day,
            "hour": due_dt.hour,
            "minute": due_dt.minute,
            "second": due_dt.second,
        }
        if due_dt
        else None
    )
    safe_priority = max(0, min(int(priority), 9))

    result = run_jxa(
        _JXA_ADD_REMINDER,
        {
            "title": clean_title,
            "list_name": list_name.strip(),
            "due": due_payload,
            "notes": notes.strip(),
            "priority": safe_priority,
        },
        app_name="Reminders",
        timeout=25,
    )
    if not isinstance(result, dict):
        raise BridgeError("Reminders did not return creation confirmation.")
    return result


def complete_reminder(
    *,
    title: str,
    list_name: str = "",
) -> dict[str, Any]:
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("Reminder title cannot be empty.")

    result = run_jxa(
        _JXA_COMPLETE_REMINDER,
        {
            "title": clean_title,
            "list_name": list_name.strip(),
        },
        app_name="Reminders",
        timeout=25,
    )
    if not isinstance(result, dict):
        raise BridgeError("Reminders did not return completion confirmation.")
    return result
