"""Core tuning, grid layout, color palette, and level definitions for Neon Snake: Overdrive."""

from __future__ import annotations

# Window & grid dimensions
WINDOW_WIDTH = 960
WINDOW_HEIGHT = 720
FPS = 60

GRID_COLS = 28
GRID_ROWS = 20
CELL_SIZE = 26
BOARD_W = GRID_COLS * CELL_SIZE
BOARD_H = GRID_ROWS * CELL_SIZE
BOARD_X = (WINDOW_WIDTH - BOARD_W) // 2
BOARD_Y = 128

# Game modes
MODE_CAMPAIGN = "campaign"
MODE_ENDLESS = "endless"

# Phase Dash unique mechanic
PHASE_DURATION = 1.6      # seconds you can pass through your own tail
PHASE_COOLDOWN = 6.5      # seconds before you can Phase Dash again
PHASE_SPEED_MULT = 1.35   # slight overdrive speed burst during phase

# Visual theme (Acid Lime & Electric Violet Synth-Grid — distinct from Tetris & Gravity Runner)
BG_TOP = (8, 12, 18)
BG_BOTTOM = (18, 10, 28)
BOARD_BG = (10, 14, 22)
GRID_LINE = (24, 34, 48)
PANEL_BG = (14, 18, 30, 230)
PANEL_BORDER = (80, 220, 140)
TEXT_PRIMARY = (238, 248, 244)
TEXT_MUTED = (146, 174, 166)

ACCENT_LIME = (128, 255, 114)
ACCENT_VIOLET = (186, 98, 255)
ACCENT_CYAN = (64, 228, 255)
ACCENT_GOLD = (255, 212, 72)
ACCENT_RED = (255, 76, 102)

# Level definitions: speed (moves/sec), target food, arena shrink margin, portal walls
LEVELS: list[dict[str, object]] = [
    {"name": "BOOT SECTOR",   "speed": 8.0,  "target": 8,  "shrink": 0, "portals": False, "accent": (128, 255, 114)},
    {"name": "GRID RUN",      "speed": 9.5,  "target": 10, "shrink": 0, "portals": True,  "accent": (64, 228, 255)},
    {"name": "TIGHT CORRIDOR","speed": 10.5, "target": 12, "shrink": 1, "portals": False, "accent": (255, 212, 72)},
    {"name": "WARP MATRIX",   "speed": 11.5, "target": 14, "shrink": 1, "portals": True,  "accent": (186, 98, 255)},
    {"name": "CRUSH ZONE",    "speed": 12.5, "target": 16, "shrink": 2, "portals": False, "accent": (255, 128, 64)},
    {"name": "OVERDRIVE",     "speed": 14.0, "target": 18, "shrink": 2, "portals": True,  "accent": (255, 76, 102)},
]
