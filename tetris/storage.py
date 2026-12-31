"""Persistent JSON storage for high scores and player settings."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any


def get_data_path() -> Path:
    """Return a persistent path for settings and high scores (works in PyInstaller --onefile)."""
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        candidate = exe_dir / "tetris_data.json"
        try:
            exe_dir.mkdir(parents=True, exist_ok=True)
            test_file = exe_dir / ".write_test"
            test_file.touch()
            test_file.unlink()
            return candidate
        except OSError:
            base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ChronoTetris"
            base.mkdir(parents=True, exist_ok=True)
            return base / "tetris_data.json"
    return Path(__file__).resolve().parent / "tetris_data.json"


DATA_PATH = get_data_path()

DEFAULT_KEYS: dict[str, int] = {
    "left": 97,        # pygame.K_a
    "right": 100,      # pygame.K_d
    "down": 115,       # pygame.K_s
    "rotate_cw": 119,  # pygame.K_w
    "rotate_ccw": 122, # pygame.K_z
    "hard_drop": 32,   # pygame.K_SPACE
    "hold": 99,        # pygame.K_c
    "chrono": 101,     # pygame.K_e
    "pause": 112,      # pygame.K_p
}

DEFAULT_PAD: dict[str, int] = {
    "rotate_cw": 0,   # A / Cross
    "rotate_ccw": 1,  # B / Circle
    "hard_drop": 2,   # X / Square
    "hold": 3,        # Y / Triangle
    "chrono": 5,      # RB
    "pause": 7,       # Start
}

DEFAULT_DATA: dict[str, Any] = {
    "settings": {
        "sound": True,
        "music": True,
        "sfx_volume": 80,
        "music_volume": 60,
        "ghost": True,
        "grid": True,
        "shake": True,
        "start_level": 1,
    },
    "controls": dict(DEFAULT_KEYS),
    "pad_controls": dict(DEFAULT_PAD),
    "high_scores": {
        "marathon": [],
        "sprint": [],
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
            for mode in ("marathon", "sprint"):
                if isinstance(raw["high_scores"].get(mode), list):
                    data["high_scores"][mode] = raw["high_scores"][mode][:10]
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
    level: int,
    lines: int,
    elapsed: float,
) -> bool:
    """Insert a score entry and return True if it became the new #1."""
    board = data.setdefault("high_scores", {}).setdefault(mode, [])
    prev_best = board[0] if board else None
    entry = {
        "score": int(score),
        "level": int(level),
        "lines": int(lines),
        "time": round(float(elapsed), 2),
    }
    board.append(entry)
    if mode == "sprint":
        # Lower time is better for Sprint
        board.sort(key=lambda e: (e.get("time", 9999.0), -e.get("score", 0)))
        is_new_best = prev_best is None or entry["time"] < prev_best.get("time", 9999.0)
    else:
        board.sort(key=lambda e: (-e.get("score", 0), -e.get("lines", 0)))
        is_new_best = prev_best is None or entry["score"] > prev_best.get("score", -1)
    data["high_scores"][mode] = board[:8]
    return is_new_best
