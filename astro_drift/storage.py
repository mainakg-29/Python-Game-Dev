"""Persistent JSON storage for Astro-Drift (PyInstaller-safe)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any


def get_data_path() -> Path:
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        try:
            exe_dir.mkdir(parents=True, exist_ok=True)
            probe = exe_dir / ".write_test"
            probe.touch()
            probe.unlink()
            return exe_dir / "astro_drift_data.json"
        except OSError:
            base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "AstroDrift"
            base.mkdir(parents=True, exist_ok=True)
            return base / "astro_drift_data.json"
    return Path(__file__).resolve().parent / "astro_drift_data.json"


DATA_PATH = get_data_path()

DEFAULT_KEYS: dict[str, int] = {
    "up": 119,       # W
    "down": 115,     # S
    "left": 97,      # A
    "right": 100,    # D
    "fire": 32,      # Space (plus Left Mouse)
    "dash": 1073742049,  # Left Shift
    "weapon": 101,   # E (cycle weapon)
    "pause": 112,    # P
}

DEFAULT_PAD: dict[str, int] = {
    "fire": 5,    # RB
    "dash": 0,    # A
    "weapon": 3,  # Y
    "pause": 7,   # Start
}

DEFAULT_DATA: dict[str, Any] = {
    "settings": {
        "fullscreen": True,
        "sound": True,
        "music": True,
        "sfx_volume": 80,
        "music_volume": 55,
    },
    "controls": dict(DEFAULT_KEYS),
    "pad_controls": dict(DEFAULT_PAD),
    "progress": {
        "unlocked_chapter": 1,
        "completed_chapters": [],
        "credits": 30,  # Balanced starting scrap
        "upgrades": {
            "hull": 0,
            "shield": 0,
            "thrusters": 0,
            "weapons": 0,
        },
    },
    "high_scores": [],
}


def load_data(path: Path = DATA_PATH) -> dict[str, Any]:
    if not path.exists():
        return json.loads(json.dumps(DEFAULT_DATA))
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        data = json.loads(json.dumps(DEFAULT_DATA))
        if isinstance(raw.get("settings"), dict):
            data["settings"].update(raw["settings"])
        if isinstance(raw.get("controls"), dict):
            data["controls"].update({k: int(v) for k, v in raw["controls"].items() if k in DEFAULT_KEYS})
        if isinstance(raw.get("pad_controls"), dict):
            data["pad_controls"].update({k: int(v) for k, v in raw["pad_controls"].items() if k in DEFAULT_PAD})
        if isinstance(raw.get("progress"), dict):
            prog = raw["progress"]
            data["progress"]["unlocked_chapter"] = max(1, min(6, int(prog.get("unlocked_chapter", 1))))
            if isinstance(prog.get("completed_chapters"), list):
                data["progress"]["completed_chapters"] = list(prog["completed_chapters"])
            data["progress"]["credits"] = max(0, int(prog.get("credits", 0)))
            if isinstance(prog.get("upgrades"), dict):
                data["progress"]["upgrades"].update(
                    {k: max(0, int(v)) for k, v in prog["upgrades"].items() if k in data["progress"]["upgrades"]}
                )
        if isinstance(raw.get("high_scores"), list):
            data["high_scores"] = raw["high_scores"][:8]
        return data
    except (OSError, json.JSONDecodeError):
        return json.loads(json.dumps(DEFAULT_DATA))


def save_data(data: dict[str, Any], path: Path = DATA_PATH) -> None:
    try:
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError:
        pass
