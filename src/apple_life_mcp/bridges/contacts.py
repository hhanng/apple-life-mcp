"""Apple Contacts bridge using JXA (osascript -l JavaScript)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from apple_life_mcp.bridges.runner import run_jxa

_JXA_SEARCH_CONTACTS = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const query = (payload.query || "").trim().toLowerCase();
    const limit = Math.max(1, Math.min(Number(payload.limit || 20), 100));

    const app = Application("Contacts");
    const people = app.people();
    const out = [];

    for (let i = 0; i < people.length && out.length < limit; i++) {
        const p = people[i];
        try {
            const name = String(p.name() || "").trim();
            const org = String(p.organization() || "").trim();
            const note = String(p.note() || "").trim();

            let emails = [];
            try { emails = p.emails.value().map(String); } catch (e) {}
            let phones = [];
            try { phones = p.phones.value().map(String); } catch (e) {}

            if (query) {
                const hay = [name, org, note, ...emails, ...phones].join(" ").toLowerCase();
                if (!hay.includes(query)) continue;
            }

            let birthdayIso = "";
            try {
                const bd = p.birthDate();
                if (bd) birthdayIso = new Date(bd).toISOString().slice(0, 10);
            } catch (e) {}

            out.push({
                id: String(p.id()),
                name: name || "(Unnamed)",
                organization: org,
                emails: emails,
                phones: phones,
                birthday: birthdayIso,
                note: note.slice(0, 300),
            });
        } catch (err) {
            // Skip unreadable contact
        }
    }
    return JSON.stringify(out);
}
"""

_JXA_ALL_BIRTHDAYS = r"""
function run(argv) {
    const app = Application("Contacts");
    const people = app.people();
    const out = [];

    for (let i = 0; i < people.length; i++) {
        const p = people[i];
        try {
            const bd = p.birthDate();
            if (!bd) continue;
            const d = new Date(bd);
            out.push({
                id: String(p.id()),
                name: String(p.name() || "(Unnamed)"),
                month: d.getMonth() + 1,
                day: d.getDate(),
                year: d.getFullYear(),
            });
        } catch (err) {}
    }
    return JSON.stringify(out);
}
"""


def search_contacts(*, query: str = "", limit: int = 20) -> list[dict[str, Any]]:
    result = run_jxa(
        _JXA_SEARCH_CONTACTS,
        {"query": query.strip(), "limit": max(1, min(int(limit), 100))},
        app_name="Contacts",
        timeout=25,
    )
    return list(result or [])


def compute_upcoming_birthdays(
    records: list[dict[str, Any]],
    *,
    days_ahead: int = 14,
    today: date | None = None,
) -> list[dict[str, Any]]:
    """Pure Python calculation of upcoming birthdays within `days_ahead` days."""
    ref = today or datetime.now().date()
    horizon = max(0, min(int(days_ahead), 366))
    upcoming: list[dict[str, Any]] = []

    for rec in records:
        month = int(rec.get("month") or 0)
        day = int(rec.get("day") or 0)
        if not (1 <= month <= 12 and 1 <= day <= 31):
            continue

        for year_offset in (0, 1):
            target_year = ref.year + year_offset
            try:
                candidate = date(target_year, month, day)
            except ValueError:
                # Handle Feb 29 on non-leap years as Feb 28
                if month == 2 and day == 29:
                    candidate = date(target_year, 2, 28)
                else:
                    continue
            delta = (candidate - ref).days
            if 0 <= delta <= horizon:
                upcoming.append(
                    {
                        "id": rec.get("id", ""),
                        "name": rec.get("name", "(Unnamed)"),
                        "next_birthday": candidate.isoformat(),
                        "days_until": delta,
                    }
                )
                break

    upcoming.sort(key=lambda item: (item["days_until"], item["name"].lower()))
    return upcoming


def upcoming_birthdays(*, days_ahead: int = 14) -> list[dict[str, Any]]:
    records = run_jxa(_JXA_ALL_BIRTHDAYS, app_name="Contacts", timeout=25)
    return compute_upcoming_birthdays(list(records or []), days_ahead=days_ahead)
