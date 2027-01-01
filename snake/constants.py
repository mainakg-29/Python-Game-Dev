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
PHASE_DURATION = 1.6  # seconds you can pass through your own tail
PHASE_COOLDOWN = 6.5  # seconds before you can Phase Dash again
PHASE_SPEED_MULT = 1.35  # slight overdrive speed burst during phase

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

# Campaign map variants (different inner obstacle & inner portal layouts)
CAMPAIGN_VARIANTS = ("classic", "pillars", "labyrinth")
VARIANT_LABELS: dict[str, str] = {
    "classic": "CLASSIC",
    "pillars": "PILLARS",
    "labyrinth": "LABYRINTH",
}


def get_map_layout(
    variant: str,
    level: int = 1,
    shrink: int = 0,
    rng: object | None = None,
) -> tuple[set[tuple[int, int]], dict[tuple[int, int], tuple[int, int]]]:
    """Procedurally generate (inner_obstacles, inner_portal_pairs) scaling with level."""
    import random

    gen = rng if isinstance(rng, random.Random) else random.Random()
    obstacles: set[tuple[int, int]] = set()
    portals: dict[tuple[int, int], tuple[int, int]] = {}

    if variant == "classic":
        return obstacles, portals

    lvl = max(1, min(6, level))
    min_c, min_r = shrink + 2, shrink + 2
    max_c, max_r = GRID_COLS - 3 - shrink, GRID_ROWS - 3 - shrink
    cx, cy = GRID_COLS // 2, GRID_ROWS // 2

    def is_safe(c: int, r: int) -> bool:
        if c < min_c or c > max_c or r < min_r or r > max_r:
            return False
        # Keep the center spawn corridor clear of obstacles & portals
        if abs(r - cy) <= 1 and cx - 5 <= c <= cx + 5:
            return False
        return (c, r) not in obstacles and (c, r) not in portals

    if variant == "pillars":
        num_pillars = min(14, lvl * 2)
        for _ in range(num_pillars * 10):
            if len(obstacles) >= num_pillars * 2:
                break
            c = gen.randint(min_c, max_c)
            r = gen.randint(min_r, max_r)
            if is_safe(c, r):
                obstacles.add((c, r))
                if lvl >= 3 and is_safe(c + 1, r):
                    obstacles.add((c + 1, r))
    elif variant == "labyrinth":
        num_walls = 1 + lvl // 2
        for _ in range(num_walls * 15):
            if num_walls <= 0:
                break
            horizontal = gen.random() < 0.5
            length = gen.randint(2, min(5, 2 + lvl // 2))
            sc = gen.randint(min_c, max_c)
            sr = gen.randint(min_r, max_r)
            cells = [(sc + i, sr) if horizontal else (sc, sr + i) for i in range(length)]
            if all(is_safe(c, r) for c, r in cells):
                obstacles.update(cells)
                num_walls -= 1

        # Add scaling paired inner warp portals (1 pair at L1-2, 2 at L3-4, 3 at L5-6)
        num_pairs = min(3, 1 + (lvl - 1) // 2)
        portal_spots: list[tuple[int, int]] = []
        for _ in range(200):
            if len(portal_spots) >= num_pairs * 2:
                break
            c = gen.randint(min_c, max_c)
            r = gen.randint(min_r, max_r)
            if is_safe(c, r) and (c, r) not in portal_spots:
                portal_spots.append((c, r))
        for i in range(0, len(portal_spots) - 1, 2):
            p1, p2 = portal_spots[i], portal_spots[i + 1]
            portals[p1] = p2
            portals[p2] = p1

    return obstacles, portals


# Level definitions: speed (moves/sec), target food, arena shrink margin, portal walls
LEVELS: list[dict[str, object]] = [
    {
        "name": "BOOT SECTOR",
        "speed": 6.0,
        "target": 15,
        "shrink": 0,
        "portals": False,
        "accent": (128, 255, 114),
    },
    {
        "name": "GRID RUN",
        "speed": 7.5,
        "target": 18,
        "shrink": 0,
        "portals": True,
        "accent": (64, 228, 255),
    },
    {
        "name": "TIGHT CORRIDOR",
        "speed": 8.5,
        "target": 22,
        "shrink": 1,
        "portals": False,
        "accent": (255, 212, 72),
    },
    {
        "name": "WARP MATRIX",
        "speed": 9.5,
        "target": 26,
        "shrink": 1,
        "portals": True,
        "accent": (186, 98, 255),
    },
    {
        "name": "CRUSH ZONE",
        "speed": 10.5,
        "target": 30,
        "shrink": 2,
        "portals": False,
        "accent": (255, 128, 64),
    },
    {
        "name": "OVERDRIVE",
        "speed": 12.0,
        "target": 35,
        "shrink": 2,
        "portals": True,
        "accent": (255, 76, 102),
    },
]
