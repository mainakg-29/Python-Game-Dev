"""PyInstaller-safe JSON storage for Gravity Flip Runner."""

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
            return exe_dir / "gravity_data.json"
        except OSError:
            base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "GravityFlipRunner"
            base.mkdir(parents=True, exist_ok=True)
            return base / "gravity_data.json"
    return Path(__file__).resolve().parent / "gravity_data.json"


DATA_PATH = get_data_path()

DEFAULT_KEYS: dict[str, int] = {
    "flip": 119,   # pygame.K_w
    "dash": 101,   # pygame.K_e
    "pause": 112,  # pygame.K_p
}

DEFAULT_PAD: dict[str, int] = {
    "flip": 0,   # A / Cross
    "dash": 1,   # B / Circle
    "pause": 7,  # Start
}

DEFAULT_DATA: dict[str, Any] = {
    "settings": {
        "sound": True,
        "music": True,
        "sfx_volume": 80,
        "music_volume": 60,
        "shake": True,
        "start_sector": 1,
    },
    "controls": dict(DEFAULT_KEYS),
    "pad_controls": dict(DEFAULT_PAD),
    "high_scores": {
        "campaign": [],
        "endless": [],
    },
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
        if isinstance(raw.get("high_scores"), dict):
            for mode in ("campaign", "endless"):
                if isinstance(raw["high_scores"].get(mode), list):
                    data["high_scores"][mode] = raw["high_scores"][mode][:8]
        return data
    except (OSError, json.JSONDecodeError):
        return json.loads(json.dumps(DEFAULT_DATA))


def save_data(data: dict[str, Any], path: Path = DATA_PATH) -> None:
    try:
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError:
        pass


def record_score(
    data: dict[str, Any],
    mode: str,
    score: int,
    sector: int,
    distance: int,
    orbs: int,
) -> bool:
    board = data.setdefault("high_scores", {}).setdefault(mode, [])
    prev_best = board[0]["score"] if board else -1
    entry = {
        "score": int(score),
        "sector": int(sector),
        "distance": int(distance),
        "orbs": int(orbs),
    }
    board.append(entry)
    board.sort(key=lambda e: (-e.get("score", 0), -e.get("distance", 0)))
    data["high_scores"][mode] = board[:8]
    return int(score) > prev_best
