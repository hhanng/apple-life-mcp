"""Apple Maps bridge using native `maps://` URL schemes."""

from __future__ import annotations

import subprocess
from typing import Any
from urllib.parse import urlencode

from apple_life_mcp.bridges.runner import BridgeError

_MODE_FLAGS: dict[str, str] = {
    "driving": "d",
    "walking": "w",
    "transit": "r",
    "cycling": "c",
}


def build_maps_search_url(query: str) -> str:
    clean = query.strip()
    if not clean:
        raise ValueError("Maps search query cannot be empty.")
    return "maps://?" + urlencode({"q": clean})


def build_maps_directions_url(destination: str, *, mode: str = "driving") -> str:
    clean_dest = destination.strip()
    if not clean_dest:
        raise ValueError("Destination cannot be empty.")
    clean_mode = mode.strip().lower() or "driving"
    flag = _MODE_FLAGS.get(clean_mode)
    if not flag:
        raise ValueError(f"Unsupported travel mode {mode!r}. Choose from: {', '.join(sorted(_MODE_FLAGS))}.")
    return "maps://?" + urlencode({"daddr": clean_dest, "dirflg": flag})


def open_maps(*, query: str) -> dict[str, Any]:
    url = build_maps_search_url(query)
    proc = subprocess.run(["/usr/bin/open", url], capture_output=True, text=True, timeout=10, check=False)
    if proc.returncode != 0:
        raise BridgeError(f"Failed to open Apple Maps: {(proc.stderr or proc.stdout).strip()}")
    return {"opened": True, "query": query.strip(), "url": url}


def open_directions(*, destination: str, mode: str = "driving") -> dict[str, Any]:
    url = build_maps_directions_url(destination, mode=mode)
    proc = subprocess.run(["/usr/bin/open", url], capture_output=True, text=True, timeout=10, check=False)
    if proc.returncode != 0:
        raise BridgeError(f"Failed to open Apple Maps directions: {(proc.stderr or proc.stdout).strip()}")
    return {"opened": True, "destination": destination.strip(), "mode": mode.strip().lower() or "driving", "url": url}
