"""Constants, dungeon grid tuning, shop items, and relics for Crypt Delver."""

from __future__ import annotations

WINDOW_WIDTH = 1120
WINDOW_HEIGHT = 720
FPS = 60

TILE_SIZE = 40
MAP_COLS = 26
MAP_ROWS = 16
OFFSET_X = (WINDOW_WIDTH - MAP_COLS * TILE_SIZE) // 2
OFFSET_Y = 64

# Warm torchlit pixel-dungeon palette
BG_STONE = (16, 14, 18)
PANEL_BG = (28, 24, 30)
PANEL_ACTIVE = (52, 42, 34)
PANEL_BORDER = (112, 92, 74)
TORCH_GOLD = (242, 184, 72)
BLOOD_RED = (212, 62, 66)
POTION_BLUE = (76, 174, 232)
HEAL_GREEN = (96, 206, 126)
TEXT_MAIN = (242, 236, 224)
TEXT_MUTED = (162, 148, 134)

# Tile types
TILE_WALL = 0
TILE_FLOOR = 1
TILE_STAIRS = 2

# Permanent Shop Upgrades (banked Soul Gold between runs)
SHOP_UPGRADES: list[dict[str, object]] = [
    {"key": "vitality", "name": "VITALITY", "desc": "+20 Max HP per rank", "base_cost": 60, "max_rank": 5},
    {"key": "sharpness", "name": "SHARPNESS", "desc": "+4 Sword Damage per rank", "base_cost": 70, "max_rank": 5},
    {"key": "agility", "name": "AGILITY", "desc": "+8% Move Speed per rank", "base_cost": 55, "max_rank": 5},
    {"key": "greed", "name": "GREED", "desc": "+20% Gold Drops per rank", "base_cost": 80, "max_rank": 5},
]

# Keepable Power-Up / Relic (player can equip ONLY ONE between runs!)
RELICS: list[dict[str, object]] = [
    {"key": "vampiric", "name": "VAMPIRIC FANG", "desc": "Heal +4 HP on every enemy kill", "cost": 150},
    {"key": "aegis", "name": "IRON AEGIS", "desc": "Reduce incoming damage by 25%", "cost": 160},
    {"key": "ember", "name": "EMBER BLADE", "desc": "+35% sword reach and +6 damage", "cost": 180},
    {"key": "boots", "name": "WIND BOOTS", "desc": "+25% speed & faster dodge roll", "cost": 140},
]


def upgrade_cost(base_cost: int, rank: int) -> int:
    return int(base_cost * (1 + rank * 0.6))
