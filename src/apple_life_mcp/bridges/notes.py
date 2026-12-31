"""Apple Notes bridge using JXA (osascript -l JavaScript)."""

from __future__ import annotations

from typing import Any

from apple_life_mcp.bridges.runner import BridgeError, run_jxa
from apple_life_mcp.escaping import text_to_notes_html

_JXA_LIST_FOLDERS = r"""
function run(argv) {
    const app = Application("Notes");
    const folders = app.folders();
    const out = [];
    for (let i = 0; i < folders.length; i++) {
        const f = folders[i];
        let count = 0;
        try { count = f.notes.length; } catch (e) {}
        out.push({
            id: String(f.id()),
            name: String(f.name()),
            note_count: count,
        });
    }
    return JSON.stringify(out);
}
"""

_JXA_SEARCH_NOTES = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const query = (payload.query || "").trim().toLowerCase();
    const folderFilter = (payload.folder || "").trim().toLowerCase();
    const limit = Math.max(1, Math.min(Number(payload.limit || 20), 100));

    const app = Application("Notes");
    const folders = app.folders();
    const out = [];

    for (let i = 0; i < folders.length; i++) {
        if (out.length >= limit) break;
        const folder = folders[i];
        const folderName = String(folder.name());
        if (folderName === "Recently Deleted" && folderFilter !== "recently deleted") {
            continue;
        }
        if (folderFilter && folderName.toLowerCase() !== folderFilter) {
            continue;
        }
        try {
            const names = folder.notes.name();
            if (!names || names.length === 0) continue;
            const ids = folder.notes.id();
            const modDates = folder.notes.modificationDate();

            for (let j = 0; j < names.length && out.length < limit; j++) {
                const name = names[j] ? String(names[j]) : "(Untitled)";
                if (query && !name.toLowerCase().includes(query)) {
                    continue;
                }
                const mod = modDates[j];
                out.push({
                    id: ids[j] ? String(ids[j]) : "",
                    title: name,
                    folder: folderName,
                    modification_date: mod ? new Date(mod).toISOString() : "",
                });
            }
        } catch (err) {
            // Skip unreadable folders
        }
    }

    // If query was given and we still have room, also search plaintext in matching folders
    if (query && out.length < limit) {
        const seen = new Set(out.map((n) => n.id));
        for (let i = 0; i < folders.length; i++) {
            if (out.length >= limit) break;
            const folder = folders[i];
            const folderName = String(folder.name());
            if (folderName === "Recently Deleted" && folderFilter !== "recently deleted") {
                continue;
            }
            if (folderFilter && folderName.toLowerCase() !== folderFilter) {
                continue;
            }
            try {
                const ids = folder.notes.id();
                const names = folder.notes.name();
                const plains = folder.notes.plaintext();
                const modDates = folder.notes.modificationDate();
                for (let j = 0; j < names.length && out.length < limit; j++) {
                    const id = ids[j] ? String(ids[j]) : "";
                    if (seen.has(id)) continue;
                    const plain = plains[j] ? String(plains[j]) : "";
                    if (plain.toLowerCase().includes(query)) {
                        seen.add(id);
                        const mod = modDates[j];
                        out.push({
                            id: id,
                            title: names[j] ? String(names[j]) : "(Untitled)",
                            folder: folderName,
                            modification_date: mod ? new Date(mod).toISOString() : "",
                            snippet: plain.slice(0, 240),
                        });
                    }
                }
            } catch (err) {
                // Skip unreadable folders
            }
        }
    }

    out.sort((a, b) => (b.modification_date || "").localeCompare(a.modification_date || ""));
    return JSON.stringify(out.slice(0, limit));
}
"""

_JXA_READ_NOTE = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const targetTitle = payload.title.trim().toLowerCase();
    const folderFilter = (payload.folder || "").trim().toLowerCase();

    const app = Application("Notes");
    const folders = app.folders();

    for (let i = 0; i < folders.length; i++) {
        const folder = folders[i];
        const folderName = String(folder.name());
        if (folderName === "Recently Deleted" && folderFilter !== "recently deleted") {
            continue;
        }
        if (folderFilter && folderName.toLowerCase() !== folderFilter) {
            continue;
        }
        try {
            const names = folder.notes.name();
            if (!names) continue;
            for (let j = 0; j < names.length; j++) {
                const name = names[j] ? String(names[j]).trim() : "";
                if (name.toLowerCase() === targetTitle) {
                    const note = folder.notes[j];
                    const cDate = note.creationDate();
                    const mDate = note.modificationDate();
                    return JSON.stringify({
                        found: true,
                        id: String(note.id()),
                        title: name,
                        folder: folderName,
                        creation_date: cDate ? new Date(cDate).toISOString() : "",
                        modification_date: mDate ? new Date(mDate).toISOString() : "",
                        plaintext: String(note.plaintext() || ""),
                    });
                }
            }
        } catch (err) {
            // Continue searching other folders
        }
    }

    return JSON.stringify({
        found: false,
        title: payload.title,
        folder: payload.folder || "",
        error: "Note not found.",
    });
}
"""

_JXA_CREATE_NOTE = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const app = Application("Notes");
    let targetFolder = null;
    const requested = (payload.folder || "").trim();

    if (requested) {
        const folders = app.folders();
        for (let i = 0; i < folders.length; i++) {
            if (String(folders[i].name()).toLowerCase() === requested.toLowerCase()) {
                targetFolder = folders[i];
                break;
            }
        }
        if (!targetFolder) {
            targetFolder = app.Folder({ name: requested });
            app.defaultAccount().folders.push(targetFolder);
        }
    } else {
        targetFolder = app.defaultAccount().defaultFolder();
    }

    const note = app.Note({ body: payload.html_body });
    targetFolder.notes.push(note);

    let noteId = "";
    try { noteId = String(note.id()); } catch (e) {}

    return JSON.stringify({
        created: true,
        id: noteId,
        title: payload.title,
        folder: String(targetFolder.name()),
    });
}
"""

_JXA_APPEND_NOTE = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const targetTitle = payload.title.trim().toLowerCase();
    const folderFilter = (payload.folder || "").trim().toLowerCase();

    const app = Application("Notes");
    const folders = app.folders();

    for (let i = 0; i < folders.length; i++) {
        const folder = folders[i];
        const folderName = String(folder.name());
        if (folderName === "Recently Deleted" && folderFilter !== "recently deleted") {
            continue;
        }
        if (folderFilter && folderName.toLowerCase() !== folderFilter) {
            continue;
        }
        try {
            const names = folder.notes.name();
            if (!names) continue;
            for (let j = 0; j < names.length; j++) {
                const name = names[j] ? String(names[j]).trim() : "";
                if (name.toLowerCase() === targetTitle) {
                    const note = folder.notes[j];
                    const existingBody = String(note.body() || "");
                    note.body = existingBody + "<div><br></div><div>" + payload.append_html + "</div>";
                    return JSON.stringify({
                        appended: true,
                        id: String(note.id()),
                        title: name,
                        folder: folderName,
                    });
                }
            }
        } catch (err) {
            // Continue searching
        }
    }

    return JSON.stringify({
        appended: false,
        title: payload.title,
        folder: payload.folder || "",
        error: "Note not found.",
    });
}
"""


def list_folders() -> list[dict[str, Any]]:
    result = run_jxa(_JXA_LIST_FOLDERS, app_name="Notes", timeout=20)
    return list(result or [])


def search_notes(
    *,
    query: str = "",
    folder: str = "",
    limit: int = 20,
) -> list[dict[str, Any]]:
    result = run_jxa(
        _JXA_SEARCH_NOTES,
        {
            "query": query.strip(),
            "folder": folder.strip(),
            "limit": max(1, min(int(limit), 100)),
        },
        app_name="Notes",
        timeout=30,
    )
    return list(result or [])


def read_note(*, title: str, folder: str = "") -> dict[str, Any]:
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("Note title cannot be empty.")

    result = run_jxa(
        _JXA_READ_NOTE,
        {"title": clean_title, "folder": folder.strip()},
        app_name="Notes",
        timeout=25,
    )
    if not isinstance(result, dict):
        raise BridgeError("Notes did not return note content.")
    return result


def create_note(*, title: str, body: str, folder: str = "") -> dict[str, Any]:
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("Note title cannot be empty.")

    title_html = text_to_notes_html(clean_title)
    body_html = text_to_notes_html(body)
    html_body = f"<h1>{title_html}</h1><div>{body_html}</div>"

    result = run_jxa(
        _JXA_CREATE_NOTE,
        {
            "title": clean_title,
            "folder": folder.strip(),
            "html_body": html_body,
        },
        app_name="Notes",
        timeout=25,
    )
    if not isinstance(result, dict):
        raise BridgeError("Notes did not return creation confirmation.")
    return result


def append_note(*, title: str, text: str, folder: str = "") -> dict[str, Any]:
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("Note title cannot be empty.")
    if not text:
        raise ValueError("Append text cannot be empty.")

    result = run_jxa(
        _JXA_APPEND_NOTE,
        {
            "title": clean_title,
            "folder": folder.strip(),
            "append_html": text_to_notes_html(text),
        },
        app_name="Notes",
        timeout=25,
    )
    if not isinstance(result, dict):
        raise BridgeError("Notes did not return append confirmation.")
    return result
