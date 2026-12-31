"""Constants, color palettes, sector definitions, and tuning for Gravity Flip Runner."""

from __future__ import annotations

WINDOW_WIDTH = 960
WINDOW_HEIGHT = 600
FPS = 60

# Arena vertical bounds (floor & ceiling energy rails)
CEILING_Y = 92
FLOOR_Y = 508
ARENA_HEIGHT = FLOOR_Y - CEILING_Y

# Player tuning
PLAYER_X = 190
PLAYER_W = 34
PLAYER_H = 42
GRAVITY_ACCEL = 2900.0
MAX_FALL_SPEED = 1150.0

# Unique mechanic: Phase Dash (charge via energy orbs)
DASH_MAX = 100.0
DASH_MIN_ACTIVATE = 50.0
DASH_DRAIN_PER_SEC = 40.0
DASH_SPEED_MULT = 1.45

# Modes
MODE_CAMPAIGN = "campaign"
MODE_ENDLESS = "endless"

# Theme base colors (Deep Space Cyber)
BG_TOP = (8, 12, 24)
BG_BOTTOM = (16, 10, 32)
PANEL_BG = (14, 18, 36, 224)
PANEL_BORDER = (72, 104, 170)
TEXT_PRIMARY = (240, 246, 255)
TEXT_MUTED = (144, 162, 200)
ACCENT_CYAN = (0, 232, 255)
ACCENT_GOLD = (255, 212, 68)
ACCENT_MAGENTA = (255, 68, 176)
ACCENT_GREEN = (64, 245, 148)
ACCENT_RED = (255, 76, 98)

# 10 handcrafted Campaign Sectors with distinct themes and escalating difficulty
SECTORS: list[dict[str, object]] = [
    {
        "name": "NEON DOCKS",
        "accent": (0, 228, 255),
        "bg_top": (8, 12, 26),
        "bg_bottom": (14, 18, 42),
        "speed": 400.0,
        "distance": 3600.0,
        "spawn_gap": (0.85, 1.18),
        "allow_moving": False,
        "allow_laser": False,
        "double_chance": 0.15,
    },
    {
        "name": "SOLAR RIDGE",
        "accent": (255, 186, 52),
        "bg_top": (28, 14, 18),
        "bg_bottom": (48, 20, 14),
        "speed": 450.0,
        "distance": 4200.0,
        "spawn_gap": (0.76, 1.08),
        "allow_moving": False,
        "allow_laser": True,
        "double_chance": 0.25,
    },
    {
        "name": "PULSE TUNNEL",
        "accent": (255, 68, 176),
        "bg_top": (20, 8, 28),
        "bg_bottom": (40, 10, 44),
        "speed": 495.0,
        "distance": 4800.0,
        "spawn_gap": (0.68, 0.96),
        "allow_moving": True,
        "allow_laser": True,
        "double_chance": 0.35,
    },
    {
        "name": "VOID SPIRE",
        "accent": (166, 92, 255),
        "bg_top": (12, 8, 28),
        "bg_bottom": (28, 12, 52),
        "speed": 540.0,
        "distance": 5400.0,
        "spawn_gap": (0.62, 0.88),
        "allow_moving": True,
        "allow_laser": True,
        "double_chance": 0.42,
    },
    {
        "name": "OVERDRIVE CORE",
        "accent": (64, 245, 148),
        "bg_top": (6, 20, 16),
        "bg_bottom": (10, 38, 28),
        "speed": 580.0,
        "distance": 6000.0,
        "spawn_gap": (0.56, 0.82),
        "allow_moving": True,
        "allow_laser": True,
        "double_chance": 0.48,
    },
    {
        "name": "CRYSTAL CAVERNS",
        "accent": (110, 232, 255),
        "bg_top": (8, 22, 34),
        "bg_bottom": (16, 42, 62),
        "speed": 615.0,
        "distance": 6600.0,
        "spawn_gap": (0.52, 0.76),
        "allow_moving": True,
        "allow_laser": True,
        "double_chance": 0.54,
    },
    {
        "name": "MAGMA FORGE",
        "accent": (255, 110, 56),
        "bg_top": (32, 10, 8),
        "bg_bottom": (58, 16, 10),
        "speed": 650.0,
        "distance": 7200.0,
        "spawn_gap": (0.48, 0.72),
        "allow_moving": True,
        "allow_laser": True,
        "double_chance": 0.58,
    },
    {
        "name": "QUANTUM DRIFT",
        "accent": (48, 240, 212),
        "bg_top": (6, 16, 26),
        "bg_bottom": (12, 30, 50),
        "speed": 685.0,
        "distance": 7800.0,
        "spawn_gap": (0.44, 0.68),
        "allow_moving": True,
        "allow_laser": True,
        "double_chance": 0.62,
    },
    {
        "name": "STORM CITADEL",
        "accent": (255, 224, 72),
        "bg_top": (12, 16, 28),
        "bg_bottom": (22, 30, 48),
        "speed": 720.0,
        "distance": 8400.0,
        "spawn_gap": (0.42, 0.64),
        "allow_moving": True,
        "allow_laser": True,
        "double_chance": 0.66,
    },
    {
        "name": "EVENT HORIZON",
        "accent": (255, 68, 96),
        "bg_top": (16, 4, 12),
        "bg_bottom": (36, 6, 18),
        "speed": 760.0,
        "distance": 9200.0,
        "spawn_gap": (0.38, 0.58),
        "allow_moving": True,
        "allow_laser": True,
        "double_chance": 0.72,
    },
]
