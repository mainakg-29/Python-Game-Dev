"""Headless procedural dungeon roguelike engine for Crypt Delver."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .constants import MAP_COLS, MAP_ROWS, TILE_FLOOR, TILE_SIZE, TILE_STAIRS, TILE_WALL


@dataclass
class Enemy:
    kind: str  # goblin, skeleton, chort, big_zombie, big_demon
    x: float
    y: float
    hp: float
    max_hp: float
    speed: float
    damage: float
    radius: float = 14.0
    hit_cd: float = 0.0
    facing: int = 1


@dataclass
class Loot:
    kind: str  # coin, potion, chest
    x: float
    y: float
    value: int = 0
    opened: bool = False


@dataclass
class Room:
    x: int
    y: int
    w: int
    h: int

    @property
    def center(self) -> tuple[int, int]:
        return (self.x + self.w // 2, self.y + self.h // 2)


@dataclass
class SimEvent:
    kind: str
    text: str = ""
    x: float = 0.0
    y: float = 0.0
    sound: str = ""
    shake: float = 0.0
    color: tuple[int, int, int] = (242, 184, 72)


class DungeonEngine:
    def __init__(
        self,
        upgrades: dict[str, int] | None = None,
        equipped_relic: str | None = None,
        seed: int | None = None,
    ) -> None:
        self.rng = random.Random(seed)
        u = upgrades or {}
        self.relic = equipped_relic

        # Permanent stats from Shop + 1 Keepable Relic
        self.max_hp = 100.0 + int(u.get("vitality", 0)) * 20.0
        self.hp = self.max_hp
        self.base_damage = 18.0 + int(u.get("sharpness", 0)) * 4.0 + (6.0 if self.relic == "ember" else 0.0)
        self.speed_mult = 1.0 + int(u.get("agility", 0)) * 0.08 + (0.25 if self.relic == "boots" else 0.0)
        self.gold_mult = 1.0 + int(u.get("greed", 0)) * 0.20
        self.attack_reach = 56.0 * (1.35 if self.relic == "ember" else 1.0)
        self.dodge_cd_max = 1.15 if self.relic == "boots" else 1.8

        # Temporary in-run upgrades (reset on new run!)
        self.temp_damage = 0.0
        self.temp_speed = 0.0
        self.weapon_tier = 1

        self.floor = 1
        self.score = 0
        self.gold_earned = 0
        self.kills = 0
        self.elapsed = 0.0

        self.grid: list[list[int]] = []
        self.rooms: list[Room] = []
        self.enemies: list[Enemy] = []
        self.loot: list[Loot] = []
        self.events: list[SimEvent] = []
        self.stairs_pos: tuple[int, int] = (0, 0)
        self.stairs_open = False

        self.px = 0.0
        self.py = 0.0
        self.facing = 1
        self.aim_angle = 0.0
        self.attack_timer = 0.0
        self.attack_cd = 0.0
        self.dodge_timer = 0.0
        self.dodge_cd = 0.0
        self.dodge_dir = (1.0, 0.0)
        self.hit_flash = 0.0
        self.game_over = False

        self.generate_floor()

    @property
    def total_damage(self) -> float:
        return self.base_damage + self.temp_damage

    @property
    def move_speed(self) -> float:
        return 210.0 * (self.speed_mult + self.temp_speed)

    def _tile_center(self, col: int, row: int) -> tuple[float, float]:
        return (col * TILE_SIZE + TILE_SIZE / 2.0, row * TILE_SIZE + TILE_SIZE / 2.0)

    def _is_walkable(self, x: float, y: float, radius: float = 12.0) -> bool:
        for ox, oy in ((-radius, -radius), (radius, -radius), (-radius, radius), (radius, radius)):
            c = int((x + ox) // TILE_SIZE)
            r = int((y + oy) // TILE_SIZE)
            if c < 0 or c >= MAP_COLS or r < 0 or r >= MAP_ROWS:
                return False
            if self.grid[r][c] == TILE_WALL:
                return False
        return True

    def generate_floor(self) -> None:
        self.grid = [[TILE_WALL for _ in range(MAP_COLS)] for _ in range(MAP_ROWS)]
        self.rooms.clear()
        self.enemies.clear()
        self.loot.clear()
        self.stairs_open = False

        # Generate 5-7 non-overlapping rooms
        for _ in range(50):
            if len(self.rooms) >= 7:
                break
            rw = self.rng.randint(4, 7)
            rh = self.rng.randint(4, 6)
            rx = self.rng.randint(1, MAP_COLS - rw - 2)
            ry = self.rng.randint(1, MAP_ROWS - rh - 2)
            cand = Room(rx, ry, rw, rh)
            if any(
                cand.x <= r.x + r.w and cand.x + cand.w >= r.x and cand.y <= r.y + r.h and cand.y + cand.h >= r.y
                for r in self.rooms
            ):
                continue
            self.rooms.append(cand)
            for rr in range(ry, ry + rh):
                for cc in range(rx, rx + rw):
                    self.grid[rr][cc] = TILE_FLOOR

        # Connect rooms with L-shaped corridors
        for i in range(1, len(self.rooms)):
            x1, y1 = self.rooms[i - 1].center
            x2, y2 = self.rooms[i].center
            for cc in range(min(x1, x2), max(x1, x2) + 1):
                self.grid[y1][cc] = TILE_FLOOR
            for rr in range(min(y1, y2), max(y1, y2) + 1):
                self.grid[rr][x2] = TILE_FLOOR

        # Place player in room 0
        sc, sr = self.rooms[0].center
        self.px, self.py = self._tile_center(sc, sr)

        # Place stairs in last room (unlocked once floor cleared!)
        ec, er = self.rooms[-1].center
        self.stairs_pos = (ec, er)
        self.grid[er][ec] = TILE_STAIRS

        # Populate enemies & loot in rooms 1..N
        for room in self.rooms[1:]:
            num_enemies = self.rng.randint(1, min(4, 1 + self.floor // 2))
            for _ in range(num_enemies):
                cc = self.rng.randint(room.x, room.x + room.w - 1)
                rr = self.rng.randint(room.y, room.y + room.h - 1)
                ex, ey = self._tile_center(cc, rr)
                self._spawn_enemy(ex, ey)
            if self.rng.random() < 0.55:
                cc = self.rng.randint(room.x, room.x + room.w - 1)
                rr = self.rng.randint(room.y, room.y + room.h - 1)
                lx, ly = self._tile_center(cc, rr)
                self.loot.append(Loot(kind="chest", x=lx, y=ly))
            else:
                cc = self.rng.randint(room.x, room.x + room.w - 1)
                rr = self.rng.randint(room.y, room.y + room.h - 1)
                lx, ly = self._tile_center(cc, rr)
                self.loot.append(Loot(kind="coin", x=lx, y=ly, value=int(8 * self.gold_mult)))

    def _spawn_enemy(self, x: float, y: float) -> None:
        roll = self.rng.random()
        scale = 1.0 + (self.floor - 1) * 0.18
        if self.floor >= 4 and roll < 0.18:
            self.enemies.append(Enemy("big_demon", x, y, 82 * scale, 82 * scale, 82, 20 * scale, radius=18))
        elif self.floor >= 3 and roll < 0.38:
            self.enemies.append(Enemy("big_zombie", x, y, 64 * scale, 64 * scale, 68, 16 * scale, radius=17))
        elif roll < 0.62:
            self.enemies.append(Enemy("chort", x, y, 30 * scale, 30 * scale, 132, 10 * scale, radius=12))
        elif roll < 0.82:
            self.enemies.append(Enemy("skeleton", x, y, 36 * scale, 36 * scale, 102, 11 * scale, radius=13))
        else:
            self.enemies.append(Enemy("goblin", x, y, 28 * scale, 28 * scale, 116, 9 * scale, radius=12))

    def attack(self) -> bool:
        if self.game_over or self.attack_cd > 0.0:
            return False
        self.attack_timer = 0.16
        self.attack_cd = 0.28
        self.events.append(SimEvent(kind="slash", x=self.px, y=self.py, sound="slash"))

        dmg = self.total_damage
        killed_any = False
        for e in self.enemies:
            dx, dy = e.x - self.px, e.y - self.py
            dist = math.hypot(dx, dy)
            if dist <= self.attack_reach + e.radius:
                ang = math.atan2(dy, dx)
                diff = abs((ang - self.aim_angle + math.pi) % math.tau - math.pi)
                if diff <= 1.25 or dist < 32.0:
                    e.hp -= dmg
                    e.hit_cd = 0.18
                    if dist > 1.0:
                        nx, ny = e.x + (dx / dist) * 18.0, e.y + (dy / dist) * 18.0
                        if self._is_walkable(nx, ny, e.radius * 0.7):
                            e.x, e.y = nx, ny
                    self.events.append(SimEvent(kind="hit", text=f"{int(dmg)}", x=e.x, y=e.y - 12, sound="hit"))
                    if e.hp <= 0:
                        killed_any = True
                        self.kills += 1
                        self.score += 50 * self.floor
                        if self.relic == "vampiric":
                            self.hp = min(self.max_hp, self.hp + 4.0)
                        gold = int(self.rng.randint(6, 12) * self.gold_mult)
                        self.loot.append(Loot(kind="coin", x=e.x, y=e.y, value=gold))
                        if self.rng.random() < 0.20:
                            self.loot.append(Loot(kind="potion", x=e.x + 12, y=e.y, value=28))
                        self.events.append(SimEvent(kind="kill", x=e.x, y=e.y, sound="kill", shake=3.5))

        self.enemies = [e for e in self.enemies if e.hp > 0]
        if killed_any and not self.enemies:
            self.stairs_open = True
            sx, sy = self._tile_center(*self.stairs_pos)
            self.events.append(SimEvent(kind="popup", text="STAIRS UNLOCKED!", x=sx, y=sy - 20, sound="clear", color=(96, 206, 126)))
        return True

    def dodge(self, mx: float, my: float) -> bool:
        if self.game_over or self.dodge_cd > 0.0:
            return False
        mag = math.hypot(mx, my)
        if mag > 0.01:
            self.dodge_dir = (mx / mag, my / mag)
        else:
            self.dodge_dir = (math.cos(self.aim_angle), math.sin(self.aim_angle))
        self.dodge_timer = 0.22
        self.dodge_cd = self.dodge_cd_max
        self.events.append(SimEvent(kind="dodge", x=self.px, y=self.py, sound="dodge"))
        return True

    def _open_chest(self, item: Loot) -> None:
        item.opened = True
        choice = self.rng.choice(["dmg", "hp", "speed", "gold"])
        if choice == "dmg":
            self.temp_damage += 5.0
            self.weapon_tier = min(2, self.weapon_tier + 1)
            msg = "+5 TEMP DAMAGE!"
        elif choice == "hp":
            self.max_hp += 15.0
            self.hp = min(self.max_hp, self.hp + 25.0)
            msg = "+15 MAX HP!"
        elif choice == "speed":
            self.temp_speed += 0.10
            msg = "+10% TEMP SPEED!"
        else:
            g = int(28 * self.gold_mult)
            self.gold_earned += g
            self.score += g * 4
            msg = f"+{g} GOLD!"
        self.events.append(SimEvent(kind="popup", text=msg, x=item.x, y=item.y - 16, sound="coin", color=(242, 184, 72)))

    def update(self, dt: float, mx: float, my: float, aim_pos: tuple[float, float] | None) -> None:
        if self.game_over:
            return
        self.elapsed += dt

        if self.attack_timer > 0:
            self.attack_timer = max(0.0, self.attack_timer - dt)
        if self.attack_cd > 0:
            self.attack_cd = max(0.0, self.attack_cd - dt)
        if self.dodge_timer > 0:
            self.dodge_timer = max(0.0, self.dodge_timer - dt)
        if self.dodge_cd > 0:
            self.dodge_cd = max(0.0, self.dodge_cd - dt)
        if self.hit_flash > 0:
            self.hit_flash = max(0.0, self.hit_flash - dt)

        if aim_pos is not None:
            self.aim_angle = math.atan2(aim_pos[1] - self.py, aim_pos[0] - self.px)
            self.facing = 1 if math.cos(self.aim_angle) >= 0 else -1
        elif abs(mx) > 0.05 or abs(my) > 0.05:
            self.aim_angle = math.atan2(my, mx)
            if mx > 0.05:
                self.facing = 1
            elif mx < -0.05:
                self.facing = -1

        # Movement / Dodge roll
        if self.dodge_timer > 0:
            vx, vy = self.dodge_dir[0] * 480.0, self.dodge_dir[1] * 480.0
        else:
            mag = math.hypot(mx, my)
            if mag > 1.0:
                mx, my = mx / mag, my / mag
            vx, vy = mx * self.move_speed, my * self.move_speed

        nx = self.px + vx * dt
        if self._is_walkable(nx, self.py):
            self.px = nx
        ny = self.py + vy * dt
        if self._is_walkable(self.px, ny):
            self.py = ny

        # Enemy AI
        for e in self.enemies:
            if e.hit_cd > 0:
                e.hit_cd = max(0.0, e.hit_cd - dt)
            dx, dy = self.px - e.x, self.py - e.y
            dist = math.hypot(dx, dy)
            if 10.0 < dist < 380.0:
                e.facing = 1 if dx >= 0 else -1
                ex = e.x + (dx / dist) * e.speed * dt
                if self._is_walkable(ex, e.y, e.radius * 0.65):
                    e.x = ex
                ey = e.y + (dy / dist) * e.speed * dt
                if self._is_walkable(e.x, ey, e.radius * 0.65):
                    e.y = ey
            if dist <= e.radius + 14.0 and self.dodge_timer <= 0 and self.hit_flash <= 0:
                dmg = e.damage * (0.75 if self.relic == "aegis" else 1.0)
                self.hp = max(0.0, self.hp - dmg)
                self.hit_flash = 0.65
                self.events.append(SimEvent(kind="hurt", x=self.px, y=self.py, sound="hurt", shake=7.0))
                if self.hp <= 0:
                    self.game_over = True
                    self.events.append(SimEvent(kind="game_over", x=self.px, y=self.py, sound="hurt", shake=10.0))
                    return

        # Loot pickup & chest opening
        kept_loot: list[Loot] = []
        for item in self.loot:
            if math.hypot(item.x - self.px, item.y - self.py) <= 28.0:
                if item.kind == "coin":
                    self.gold_earned += item.value
                    self.score += item.value * 3
                    self.events.append(SimEvent(kind="coin", text=f"+{item.value}G", x=item.x, y=item.y - 10, sound="coin"))
                    continue
                if item.kind == "potion":
                    self.hp = min(self.max_hp, self.hp + item.value)
                    self.events.append(SimEvent(kind="popup", text=f"+{item.value} HP", x=item.x, y=item.y - 10, sound="coin", color=(96, 206, 126)))
                    continue
                if item.kind == "chest" and not item.opened:
                    self._open_chest(item)
            kept_loot.append(item)
        self.loot = kept_loot

        # Stairs to next floor
        if not self.enemies:
            self.stairs_open = True
        if self.stairs_open:
            sx, sy = self._tile_center(*self.stairs_pos)
            if math.hypot(self.px - sx, self.py - sy) <= 24.0:
                self.floor += 1
                self.score += 150 * self.floor
                self.events.append(SimEvent(kind="popup", text=f"FLOOR {self.floor}", x=sx, y=sy - 20, sound="clear", color=(242, 184, 72)))
                self.generate_floor()

    def pop_events(self) -> list[SimEvent]:
        evts = self.events
        self.events = []
        return evts
