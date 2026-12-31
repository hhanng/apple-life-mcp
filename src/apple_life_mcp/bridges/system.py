"""macOS System & Ambient Control bridge (battery, dark mode, volume, notifications, caffeinate)."""

from __future__ import annotations

import re
import subprocess
from typing import Any

from apple_life_mcp.bridges.runner import BridgeError, run_applescript, run_jxa

_JXA_SYSTEM_UI = r"""
function run(argv) {
    const se = Application("System Events");
    let darkMode = false;
    try { darkMode = Boolean(se.appearancePreferences.darkMode()); } catch (e) {}

    const cur = Application.currentApplication();
    cur.includeStandardAdditions = true;
    let vol = null;
    try { vol = cur.getVolumeSettings(); } catch (e) {}

    return JSON.stringify({
        dark_mode: darkMode,
        output_volume: vol ? Number(vol.outputVolume) : null,
        output_muted: vol ? Boolean(vol.outputMuted) : null,
    });
}
"""

_JXA_SET_DARK_MODE = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const se = Application("System Events");
    se.appearancePreferences.darkMode = Boolean(payload.enabled);
    return JSON.stringify({
        dark_mode: Boolean(se.appearancePreferences.darkMode()),
    });
}
"""


def parse_battery_output(raw: str) -> dict[str, Any]:
    """Parse `pmset -g batt` output into structured battery metadata."""
    source = "unknown"
    if "AC Power" in raw:
        source = "AC Power"
    elif "Battery Power" in raw:
        source = "Battery Power"

    percent_match = re.search(r"(\d+)%", raw)
    percent = int(percent_match.group(1)) if percent_match else None

    state = "unknown"
    for candidate in ("charged", "charging", "discharging", "finishing charge", "AC attached"):
        if candidate.lower() in raw.lower():
            state = candidate
            break

    rem_match = re.search(r"(\d+:\d+)\s+remaining", raw)
    remaining = rem_match.group(1) if rem_match else ""

    return {
        "power_source": source,
        "percent": percent,
        "state": state,
        "remaining": remaining,
    }


def system_status() -> dict[str, Any]:
    battery: dict[str, Any] = {}
    try:
        proc = subprocess.run(
            ["/usr/bin/pmset", "-g", "batt"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0:
            battery = parse_battery_output(proc.stdout or "")
    except Exception:
        battery = {"error": "unavailable"}

    ui_state: dict[str, Any] = {}
    try:
        res = run_jxa(_JXA_SYSTEM_UI, app_name="System Events", timeout=10)
        if isinstance(res, dict):
            ui_state = res
    except BridgeError as exc:
        ui_state = {"error": str(exc)}

    return {
        "battery": battery,
        **ui_state,
    }


def notify(*, title: str, message: str, subtitle: str = "") -> dict[str, Any]:
    clean_title = title.strip()
    clean_message = message.strip()
    if not clean_title or not clean_message:
        raise ValueError("Both 'title' and 'message' are required.")

    script = """
on run argv
    set nTitle to item 1 of argv
    set nSub to item 2 of argv
    set nMsg to item 3 of argv
    if nSub is "" then
        display notification nMsg with title nTitle
    else
        display notification nMsg with title nTitle subtitle nSub
    end if
end run
"""
    run_applescript(script, [clean_title[:120], subtitle.strip()[:120], clean_message[:300]], app_name="Notifications", timeout=10)
    return {"notified": True, "title": clean_title, "subtitle": subtitle.strip(), "message": clean_message}


def set_volume(*, level: int) -> dict[str, Any]:
    clamped = max(0, min(int(level), 100))
    if clamped == 0:
        script = "set volume output volume 0 with output muted"
    else:
        script = f"set volume output volume {clamped} without output muted"
    run_applescript(script, app_name="System Volume", timeout=10)
    return {"output_volume": clamped, "output_muted": clamped == 0}


def set_dark_mode(*, enabled: bool) -> dict[str, Any]:
    res = run_jxa(_JXA_SET_DARK_MODE, {"enabled": bool(enabled)}, app_name="System Events", timeout=10)
    if not isinstance(res, dict):
        raise BridgeError("System Events did not return dark mode state.")
    return res


def keep_awake(*, minutes: int = 30) -> dict[str, Any]:
    clamped_min = max(1, min(int(minutes), 480))
    seconds = clamped_min * 60
    try:
        proc = subprocess.Popen(
            ["/usr/bin/caffeinate", "-dims", "-t", str(seconds)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        raise BridgeError(f"Failed to launch caffeinate: {exc}") from exc
    return {
        "keeping_awake": True,
        "minutes": clamped_min,
        "seconds": seconds,
        "pid": proc.pid,
    }
