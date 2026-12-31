"""Apple Music bridge using JXA (osascript -l JavaScript)."""

from __future__ import annotations

from typing import Any

from apple_life_mcp.bridges.runner import BridgeError, run_jxa

_JXA_NOW_PLAYING = r"""
function run(argv) {
    const app = Application("Music");
    if (!app.running()) {
        return JSON.stringify({ running: false, state: "stopped" });
    }
    const state = String(app.playerState());
    if (state === "stopped") {
        return JSON.stringify({ running: true, state: "stopped" });
    }
    try {
        const track = app.currentTrack;
        return JSON.stringify({
            running: true,
            state: state,
            track: String(track.name() || ""),
            artist: String(track.artist() || ""),
            album: String(track.album() || ""),
            position_seconds: Math.round(Number(app.playerPosition() || 0)),
            duration_seconds: Math.round(Number(track.duration() || 0)),
        });
    } catch (e) {
        return JSON.stringify({ running: true, state: state });
    }
}
"""

_JXA_CONTROL = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const action = payload.action;
    const app = Application("Music");

    if (action === "play") app.play();
    else if (action === "pause") app.pause();
    else if (action === "playpause") app.playpause();
    else if (action === "next") app.nextTrack();
    else if (action === "previous") app.previousTrack();
    else throw new Error("Unsupported action: " + action);

    return JSON.stringify({
        ok: true,
        action: action,
        state: String(app.playerState()),
    });
}
"""

_JXA_PLAY_PLAYLIST = r"""
function run(argv) {
    const payload = JSON.parse(argv[0]);
    const target = payload.name.trim().toLowerCase();
    const app = Application("Music");
    const playlists = app.userPlaylists();

    for (let i = 0; i < playlists.length; i++) {
        const pl = playlists[i];
        const plName = String(pl.name() || "");
        if (plName.toLowerCase() === target) {
            pl.play();
            return JSON.stringify({
                playing: true,
                playlist: plName,
                state: String(app.playerState()),
            });
        }
    }
    return JSON.stringify({
        playing: false,
        playlist: payload.name,
        error: "Playlist not found.",
    });
}
"""

_VALID_ACTIONS = {"play", "pause", "playpause", "next", "previous"}


def now_playing() -> dict[str, Any]:
    res = run_jxa(_JXA_NOW_PLAYING, app_name="Music", timeout=15)
    return dict(res or {"running": False, "state": "stopped"})


def control(*, action: str) -> dict[str, Any]:
    clean = action.strip().lower()
    if clean not in _VALID_ACTIONS:
        raise ValueError(f"Invalid Music action {action!r}. Choose from: {', '.join(sorted(_VALID_ACTIONS))}.")
    res = run_jxa(_JXA_CONTROL, {"action": clean}, app_name="Music", timeout=15)
    if not isinstance(res, dict):
        raise BridgeError("Music did not return control confirmation.")
    return res


def play_playlist(*, name: str) -> dict[str, Any]:
    clean = name.strip()
    if not clean:
        raise ValueError("Playlist name cannot be empty.")
    res = run_jxa(_JXA_PLAY_PLAYLIST, {"name": clean}, app_name="Music", timeout=15)
    if not isinstance(res, dict):
        raise BridgeError("Music did not return playlist confirmation.")
    return res
