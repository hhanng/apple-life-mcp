"""Apple Voice Memos local recordings reader."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_AUDIO_EXTS = {".m4a", ".mp3", ".wav", ".caf", ".aac"}


def default_voicememos_dirs(home: Path | None = None) -> list[Path]:
    base = home or Path.home()
    return [
        base / "Library" / "Group Containers" / "group.com.apple.VoiceMemos.shared" / "Recordings",
        base / "Library" / "Application Support" / "com.apple.voicememos" / "Recordings",
    ]


def list_voice_memos(
    *,
    limit: int = 15,
    search_dirs: list[Path] | None = None,
) -> dict[str, Any]:
    safe_limit = max(1, min(int(limit), 100))
    dirs = search_dirs if search_dirs is not None else default_voicememos_dirs()

    found_files: list[tuple[float, Path, int]] = []
    permission_denied = False
    scanned_dirs: list[str] = []

    for d in dirs:
        if not d.exists():
            continue
        scanned_dirs.append(str(d))
        try:
            for item in d.iterdir():
                if not item.is_file() or item.suffix.lower() not in _AUDIO_EXTS:
                    continue
                try:
                    st = item.stat()
                    found_files.append((st.st_mtime, item, st.st_size))
                except OSError:
                    continue
        except PermissionError:
            permission_denied = True

    found_files.sort(key=lambda entry: entry[0], reverse=True)
    memos = [
        {
            "filename": p.name,
            "path": str(p),
            "size_bytes": size,
            "modified_utc": datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat(),
        }
        for mtime, p, size in found_files[:safe_limit]
    ]

    result: dict[str, Any] = {
        "count": len(memos),
        "scanned_dirs": scanned_dirs,
        "memos": memos,
    }
    if permission_denied and not memos:
        result["warning"] = (
            "Permission denied reading Voice Memos directory. Grant Full Disk Access in "
            "System Settings -> Privacy & Security -> Full Disk Access if you want Voice Memos indexed."
        )
    return result
