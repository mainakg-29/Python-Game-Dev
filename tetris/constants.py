"""Constants, colors, tetromino definitions, and SRS wall-kick tables."""

from __future__ import annotations

# Window & layout
WINDOW_WIDTH = 960
WINDOW_HEIGHT = 760
FPS = 60

# Playfield dimensions (standard 10x20 visible + 2 hidden buffer rows)
BOARD_COLS = 10
BOARD_ROWS = 20
HIDDEN_ROWS = 2
TOTAL_ROWS = BOARD_ROWS + HIDDEN_ROWS

CELL_SIZE = 32
BOARD_PIXEL_WIDTH = BOARD_COLS * CELL_SIZE
BOARD_PIXEL_HEIGHT = BOARD_ROWS * CELL_SIZE
BOARD_X = (WINDOW_WIDTH - BOARD_PIXEL_WIDTH) // 2
BOARD_Y = 72

# Input timings (seconds)
DAS_DELAY = 0.145
ARR_INTERVAL = 0.032
SOFT_DROP_INTERVAL = 0.035
LOCK_DELAY = 0.50
MAX_LOCK_RESETS = 15

# Chrono-Shift unique mechanic
CHRONO_MAX = 100.0
CHRONO_MIN_ACTIVATE = 50.0
CHRONO_DRAIN_PER_SEC = 22.0
CHRONO_GRAVITY_FACTOR = 0.22
CHRONO_SCORE_MULT = 1.5

# Theme palette (Neon Obsidian Synthwave)
BG_TOP = (8, 10, 22)
BG_BOTTOM = (18, 12, 34)
PANEL_BG = (14, 18, 36, 220)
PANEL_BORDER = (72, 98, 165)
BOARD_BG = (10, 12, 24)
GRID_COLOR = (28, 34, 60)
TEXT_PRIMARY = (238, 244, 255)
TEXT_MUTED = (140, 156, 195)
ACCENT_CYAN = (0, 232, 255)
ACCENT_MAGENTA = (255, 64, 180)
ACCENT_GOLD = (255, 208, 72)
ACCENT_GREEN = (64, 245, 148)
ACCENT_RED = (255, 82, 104)

# Piece colors (base RGB)
PIECE_COLORS: dict[str, tuple[int, int, int]] = {
    "I": (0, 225, 255),
    "O": (255, 212, 56),
    "T": (190, 88, 255),
    "S": (58, 238, 138),
    "Z": (255, 74, 106),
    "J": (72, 128, 255),
    "L": (255, 144, 48),
}

PIECE_ORDER = ("I", "O", "T", "S", "Z", "J", "L")

# SRS piece shapes as lists of (col, row) offsets for each rotation 0, 1, 2, 3
SHAPES: dict[str, list[list[tuple[int, int]]]] = {
    "I": [
        [(0, 1), (1, 1), (2, 1), (3, 1)],
        [(2, 0), (2, 1), (2, 2), (2, 3)],
        [(0, 2), (1, 2), (2, 2), (3, 2)],
        [(1, 0), (1, 1), (1, 2), (1, 3)],
    ],
    "O": [
        [(1, 0), (2, 0), (1, 1), (2, 1)],
        [(1, 0), (2, 0), (1, 1), (2, 1)],
        [(1, 0), (2, 0), (1, 1), (2, 1)],
        [(1, 0), (2, 0), (1, 1), (2, 1)],
    ],
    "T": [
        [(1, 0), (0, 1), (1, 1), (2, 1)],
        [(1, 0), (1, 1), (2, 1), (1, 2)],
        [(0, 1), (1, 1), (2, 1), (1, 2)],
        [(1, 0), (0, 1), (1, 1), (1, 2)],
    ],
    "S": [
        [(1, 0), (2, 0), (0, 1), (1, 1)],
        [(1, 0), (1, 1), (2, 1), (2, 2)],
        [(1, 1), (2, 1), (0, 2), (1, 2)],
        [(0, 0), (0, 1), (1, 1), (1, 2)],
    ],
    "Z": [
        [(0, 0), (1, 0), (1, 1), (2, 1)],
        [(2, 0), (1, 1), (2, 1), (1, 2)],
        [(0, 1), (1, 1), (1, 2), (2, 2)],
        [(1, 0), (0, 1), (1, 1), (0, 2)],
    ],
    "J": [
        [(0, 0), (0, 1), (1, 1), (2, 1)],
        [(1, 0), (2, 0), (1, 1), (1, 2)],
        [(0, 1), (1, 1), (2, 1), (2, 2)],
        [(1, 0), (1, 1), (0, 2), (1, 2)],
    ],
    "L": [
        [(2, 0), (0, 1), (1, 1), (2, 1)],
        [(1, 0), (1, 1), (1, 2), (2, 2)],
        [(0, 1), (1, 1), (2, 1), (0, 2)],
        [(0, 0), (1, 0), (1, 1), (1, 2)],
    ],
}

# SRS wall kick offsets: (from_rot, to_rot) -> list of (dx, dy) with +y down
JLSTZ_KICKS: dict[tuple[int, int], list[tuple[int, int]]] = {
    (0, 1): [(0, 0), (-1, 0), (-1, -1), (0, 2), (-1, 2)],
    (1, 0): [(0, 0), (1, 0), (1, 1), (0, -2), (1, -2)],
    (1, 2): [(0, 0), (1, 0), (1, 1), (0, -2), (1, -2)],
    (2, 1): [(0, 0), (-1, 0), (-1, -1), (0, 2), (-1, 2)],
    (2, 3): [(0, 0), (1, 0), (1, -1), (0, 2), (1, 2)],
    (3, 2): [(0, 0), (-1, 0), (-1, 1), (0, -2), (-1, -2)],
    (3, 0): [(0, 0), (-1, 0), (-1, 1), (0, -2), (-1, -2)],
    (0, 3): [(0, 0), (1, 0), (1, -1), (0, 2), (1, 2)],
}

I_KICKS: dict[tuple[int, int], list[tuple[int, int]]] = {
    (0, 1): [(0, 0), (-2, 0), (1, 0), (-2, 1), (1, -2)],
    (1, 0): [(0, 0), (2, 0), (-1, 0), (2, -1), (-1, 2)],
    (1, 2): [(0, 0), (-1, 0), (2, 0), (-1, -2), (2, 1)],
    (2, 1): [(0, 0), (1, 0), (-2, 0), (1, 2), (-2, -1)],
    (2, 3): [(0, 0), (2, 0), (-1, 0), (2, -1), (-1, 2)],
    (3, 2): [(0, 0), (-2, 0), (1, 0), (-2, 1), (1, -2)],
    (3, 0): [(0, 0), (1, 0), (-2, 0), (1, 2), (-2, -1)],
    (0, 3): [(0, 0), (-1, 0), (2, 0), (-1, -2), (2, 1)],
}

# Scoring tables
LINE_SCORES = {1: 100, 2: 300, 3: 500, 4: 800}
TSPIN_SCORES = {0: 400, 1: 800, 2: 1200, 3: 1600}

# Game modes
MODE_MARATHON = "marathon"
MODE_SPRINT = "sprint"
SPRINT_TARGET_LINES = 40


def gravity_interval(level: int) -> float:
    """Seconds per row drop for a given level (guideline-inspired curve)."""
    clamped = max(1, min(level, 20))
    return max(0.03, (0.8 - (clamped - 1) * 0.007) ** (clamped - 1))
