"""PyInstaller-safe JSON persistence for Crypt Delver."""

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
            return exe_dir / "dungeon_data.json"
        except OSError:
            base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "CryptDelver"
            base.mkdir(parents=True, exist_ok=True)
            return base / "dungeon_data.json"
    return Path(__file__).resolve().parent / "dungeon_data.json"


DATA_PATH = get_data_path()

DEFAULT_KEYS: dict[str, int] = {
    "up": 119,           # W
    "down": 115,         # S
    "left": 97,          # A
    "right": 100,        # D
    "attack": 32,        # Space (or Left Click)
    "dodge": 1073742049, # Left Shift
    "pause": 112,        # P
}

DEFAULT_PAD: dict[str, int] = {
    "attack": 5,  # RB
    "dodge": 0,   # A
    "pause": 7,   # Start
}

DEFAULT_DATA: dict[str, Any] = {
    "settings": {
        "sound": True,
        "music": True,
        "sfx_volume": 80,
        "music_volume": 55,
    },
    "controls": dict(DEFAULT_KEYS),
    "pad_controls": dict(DEFAULT_PAD),
    "progress": {
        "gold": 40,
        "best_floor": 1,
        "best_score": 0,
        "upgrades": {
            "vitality": 0,
            "sharpness": 0,
            "agility": 0,
            "greed": 0,
        },
        "owned_relics": [],
        "equipped_relic": None,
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
        if isinstance(raw.get("progress"), dict):
            p = raw["progress"]
            data["progress"]["gold"] = max(0, int(p.get("gold", 0)))
            data["progress"]["best_floor"] = max(1, int(p.get("best_floor", 1)))
            data["progress"]["best_score"] = max(0, int(p.get("best_score", 0)))
            if isinstance(p.get("upgrades"), dict):
                data["progress"]["upgrades"].update(
                    {k: max(0, int(v)) for k, v in p["upgrades"].items() if k in data["progress"]["upgrades"]}
                )
            if isinstance(p.get("owned_relics"), list):
                data["progress"]["owned_relics"] = list(p["owned_relics"])
            data["progress"]["equipped_relic"] = p.get("equipped_relic")
        return data
    except (OSError, json.JSONDecodeError):
        return json.loads(json.dumps(DEFAULT_DATA))


def save_data(data: dict[str, Any], path: Path = DATA_PATH) -> None:
    try:
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError:
        pass
