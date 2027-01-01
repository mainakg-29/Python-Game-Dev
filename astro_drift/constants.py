"""Constants, tactical color palette, and 6-chapter campaign definitions for Astro-Drift."""

from __future__ import annotations

# Internal virtual resolution (scaled cleanly to fullscreen or windowed display)
VIRTUAL_W = 1280
VIRTUAL_H = 720
FPS = 60

# Visual Theme: Retro-Industrial Deep-Space Tactical (matte, sharp edges, no glassy neon)
BG_SPACE = (10, 11, 14)
BG_STAR_DIM = (92, 96, 108)
BG_STAR_BRIGHT = (224, 222, 214)

PLATE_DARK = (22, 25, 31)
PLATE_MID = (34, 38, 46)
PLATE_ACTIVE = (52, 46, 32)
PLATE_LOCKED = (18, 20, 24)
BORDER_SLATE = (78, 86, 102)
BORDER_LOCKED = (48, 52, 60)

AMBER = (245, 158, 11)      # Primary tactical accent
AMBER_DIM = (168, 108, 18)
HAZARD_RED = (224, 68, 62)
SHIELD_BLUE = (76, 184, 232)
OK_GREEN = (98, 198, 128)
TEXT_MAIN = (236, 234, 228)
TEXT_MUTED = (146, 150, 160)
TEXT_LOCKED = (82, 86, 94)

# 6-Chapter Campaign (~2 hours total playtime when all waves & bosses are complete)
CHAPTERS: list[dict[str, object]] = [
    {
        "id": 1,
        "code": "CH-01",
        "title": "ASTEROID BELT",
        "waves": 8,
        "boss": "IRON-CLAD CORVETTE",
        "reward": 180,
        "accent": (245, 158, 11),
        "bg": (12, 22, 38),
        "brief": "Dense rock fields and scout drones patrol the outer mining corridor.",
    },
    {
        "id": 2,
        "code": "CH-02",
        "title": "DEBRIS GRAVEYARD",
        "waves": 9,
        "boss": "TWIN-LASER CARRIER",
        "reward": 260,
        "accent": (214, 134, 72),
        "bg": (42, 24, 18),
        "brief": "Splitting wreck fragments and turret barges guard derelict hulls.",
    },
    {
        "id": 3,
        "code": "CH-03",
        "title": "NEBULA DRIFT",
        "waves": 10,
        "boss": "WASP SWARM QUEEN",
        "reward": 350,
        "accent": (176, 146, 98),
        "bg": (46, 36, 16),
        "brief": "Dust clouds mask sniper craft and fast interceptor formations.",
    },
    {
        "id": 4,
        "code": "CH-04",
        "title": "SOLAR FOUNDRY",
        "waves": 10,
        "boss": "CORE CRUSHER",
        "reward": 460,
        "accent": (232, 106, 56),
        "bg": (54, 18, 14),
        "brief": "Heavy shield-bearers and thermal vents protect the orbital forge.",
    },
    {
        "id": 5,
        "code": "CH-05",
        "title": "OUTER ARMADA",
        "waves": 12,
        "boss": "VANGUARD DREADNOUGHT",
        "reward": 600,
        "accent": (224, 68, 62),
        "bg": (48, 12, 24),
        "brief": "Sustained bullet-hell squadrons and kamikaze strike wings.",
    },
    {
        "id": 6,
        "code": "CH-06",
        "title": "SINGULARITY CORE",
        "waves": 12,
        "boss": "EVENT SOVEREIGN",
        "reward": 900,
        "accent": (245, 200, 96),
        "bg": (22, 14, 42),
        "brief": "Final assault against the three-phase command fortress.",
    },
]

# Permanent Hangar upgrades (purchased with banked scrap/credits between chapters)
HANGAR_UPGRADES: list[dict[str, object]] = [
    {"key": "hull", "name": "REINFORCED HULL", "desc": "+20 Max Hull HP per rank", "base_cost": 120, "max_rank": 5},
    {"key": "shield", "name": "SHIELD CAPACITOR", "desc": "+0.12s Dash Shield duration", "base_cost": 140, "max_rank": 5},
    {"key": "thrusters", "name": "THRUSTER TUNE", "desc": "+10% cruise & dash speed", "base_cost": 110, "max_rank": 5},
    {"key": "weapons", "name": "ORDNANCE CORE", "desc": "+15% base weapon damage", "base_cost": 160, "max_rank": 5},
]


def upgrade_cost(base_cost: int, current_rank: int) -> int:
    return int(base_cost * (1 + current_rank * 0.65))
