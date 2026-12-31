"""macOS Spotlight (`mdfind`) and Finder bridge."""

from __future__ import annotations

import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from apple_life_mcp.bridges.runner import BridgeError

_KIND_MAP: dict[str, str] = {
    "pdf": 'kMDItemContentTypeTree == "com.adobe.pdf"',
    "image": 'kMDItemContentTypeTree == "public.image"',
    "audio": 'kMDItemContentTypeTree == "public.audio"',
    "video": 'kMDItemContentTypeTree == "public.movie"',
    "folder": 'kMDItemContentType == "public.folder"',
    "document": 'kMDItemContentTypeTree == "public.text"',
    "presentation": 'kMDItemContentTypeTree == "public.presentation"',
    "spreadsheet": 'kMDItemContentTypeTree == "public.spreadsheet"',
}


def build_mdfind_query(query: str, *, kind: str = "") -> str:
    """Build a safe Spotlight metadata query string."""
    clauses: list[str] = []
    clean_q = query.strip().replace("\\", "\\\\").replace('"', '\\"')
    if clean_q:
        clauses.append(
            f'(kMDItemDisplayName == "*{clean_q}*"cd || kMDItemTextContent == "*{clean_q}*"cd)'
        )
    clean_kind = kind.strip().lower()
    if clean_kind:
        kind_clause = _KIND_MAP.get(clean_kind)
        if not kind_clause:
            supported = ", ".join(sorted(_KIND_MAP))
            raise ValueError(f"Unsupported kind {kind!r}. Choose from: {supported}.")
        clauses.append(kind_clause)
    if not clauses:
        raise ValueError("Provide at least 'query' or 'kind' for spotlight_search.")
    return " && ".join(clauses)


def spotlight_search(
    *,
    query: str = "",
    folder: str = "",
    kind: str = "",
    limit: int = 20,
) -> list[dict[str, Any]]:
    md_query = build_mdfind_query(query, kind=kind)
    safe_limit = max(1, min(int(limit), 100))

    cmd = ["/usr/bin/mdfind"]
    if folder.strip():
        resolved_folder = str(Path(os.path.expanduser(folder.strip())).resolve())
        cmd.extend(["-onlyin", resolved_folder])
    cmd.append(md_query)

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20, check=False)
    except subprocess.TimeoutExpired as exc:
        raise BridgeError("Spotlight search timed out.") from exc
    except OSError as exc:
        raise BridgeError(f"Failed to run mdfind: {exc}") from exc

    if proc.returncode != 0:
        raise BridgeError(f"Spotlight error: {(proc.stderr or proc.stdout).strip()}")

    results: list[dict[str, Any]] = []
    for raw_line in (proc.stdout or "").splitlines():
        if len(results) >= safe_limit:
            break
        path_str = raw_line.strip()
        if not path_str:
            continue
        p = Path(path_str)
        try:
            st = p.stat()
            results.append(
                {
                    "name": p.name,
                    "path": path_str,
                    "is_dir": p.is_dir(),
                    "size_bytes": st.st_size,
                    "modified_utc": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
                }
            )
        except OSError:
            results.append({"name": p.name, "path": path_str})
    return results


def recent_downloads(*, limit: int = 15, downloads_dir: Path | None = None) -> list[dict[str, Any]]:
    target_dir = downloads_dir or (Path.home() / "Downloads")
    if not target_dir.exists():
        return []
    safe_limit = max(1, min(int(limit), 100))
    entries: list[tuple[float, Path, os.stat_result]] = []
    for child in target_dir.iterdir():
        if child.name.startswith("."):
            continue
        try:
            st = child.stat()
            entries.append((st.st_mtime, child, st))
        except OSError:
            continue
    entries.sort(key=lambda item: item[0], reverse=True)
    return [
        {
            "name": child.name,
            "path": str(child),
            "is_dir": child.is_dir(),
            "size_bytes": st.st_size,
            "modified_utc": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
        }
        for _, child, st in entries[:safe_limit]
    ]


def reveal_in_finder(*, path: str) -> dict[str, Any]:
    cleaned = path.strip()
    if not cleaned:
        raise ValueError("Path cannot be empty.")
    resolved = Path(os.path.expanduser(cleaned)).resolve()
    if not resolved.exists():
        raise ValueError(f"Path does not exist: {resolved}")
    proc = subprocess.run(
        ["/usr/bin/open", "-R", str(resolved)],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    if proc.returncode != 0:
        raise BridgeError(f"Failed to reveal in Finder: {(proc.stderr or proc.stdout).strip()}")
    return {"revealed": True, "path": str(resolved)}
