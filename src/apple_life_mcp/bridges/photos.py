"""Apple Photos bridge using JXA (osascript -l JavaScript)."""

from __future__ import annotations

from typing import Any

from apple_life_mcp.bridges.runner import run_jxa

_JXA_LIST_ALBUMS = r"""
function run(argv) {
    const app = Application("Photos");
    const albums = app.albums();
    const out = [];
    for (let i = 0; i < albums.length; i++) {
        const a = albums[i];
        let count = 0;
        try { count = a.mediaItems.length; } catch (e) {}
        out.push({
            id: String(a.id()),
            name: String(a.name() || "(Untitled)"),
            item_count: count,
        });
    }
    return JSON.stringify(out);
}
"""

_JXA_RECENT_PHOTOS = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const limit = Math.max(1, Math.min(Number(payload.limit || 15), 50));

    const app = Application("Photos");
    const items = app.mediaItems();
    const total = items.length;
    const out = [];

    // Iterate from the end (most recently added) to stay fast on large libraries
    for (let i = total - 1; i >= 0 && out.length < limit; i--) {
        const item = items[i];
        try {
            const dt = item.date();
            out.push({
                id: String(item.id()),
                filename: String(item.filename() || ""),
                name: String(item.name() || ""),
                date_iso: dt ? new Date(dt).toISOString() : "",
                favorite: Boolean(item.favorite()),
                width: Number(item.width() || 0),
                height: Number(item.height() || 0),
            });
        } catch (err) {}
    }

    out.sort((a, b) => (b.date_iso || "").localeCompare(a.date_iso || ""));
    return JSON.stringify(out);
}
"""


def list_albums() -> list[dict[str, Any]]:
    res = run_jxa(_JXA_LIST_ALBUMS, app_name="Photos", timeout=20)
    return list(res or [])


def recent_photos(*, limit: int = 15) -> list[dict[str, Any]]:
    res = run_jxa(
        _JXA_RECENT_PHOTOS,
        {"limit": max(1, min(int(limit), 50))},
        app_name="Photos",
        timeout=25,
    )
    return list(res or [])
