"""Headless combat simulation engine for Astro-Drift (Milestone 2)."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from .constants import CHAPTERS, VIRTUAL_H, VIRTUAL_W


@dataclass
class Bullet:
    x: float
    y: float
    vx: float
    vy: float
    damage: float
    life: float = 1.6
    radius: float = 4.0
    kind: str = "pulse"  # pulse, spread, laser, homing
    pierce: bool = False
    hit_ids: set[int] = field(default_factory=set)


@dataclass
class EnemyBullet:
    x: float
    y: float
    vx: float
    vy: float
    damage: float = 12.0
    life: float = 4.0
    radius: float = 5.0


@dataclass
class Enemy:
    kind: str  # scout, turret, interceptor
    x: float
    y: float
    vx: float
    vy: float
    hp: float
    max_hp: float
    angle: float = 0.0
    fire_cd: float = 1.2
    radius: float = 18.0


@dataclass
class Boss:
    name: str
    x: float
    y: float
    hp: float
    max_hp: float
    radius: float = 52.0
    phase_timer: float = 0.0
    fire_cd: float = 1.4
    pattern: int = 0


@dataclass
class PowerUp:
    kind: str  # repair, overcharge
    x: float
    y: float
    life: float = 11.0


WEAPON_ORDER = ("pulse", "spread")


@dataclass
class Asteroid:
    x: float
    y: float
    vx: float
    vy: float
    size: int  # 3=large, 2=medium, 1=small
    angle: float
    rot_speed: float
    hp: float
    max_hp: float
    points: list[tuple[float, float]] = field(default_factory=list)

    @property
    def radius(self) -> float:
        return {3: 42.0, 2: 26.0, 1: 14.0}.get(self.size, 20.0)


@dataclass
class ScrapPickup:
    x: float
    y: float
    vx: float
    vy: float
    value: int = 5
    life: float = 12.0


@dataclass
class SimEvent:
    kind: str
    x: float = 0.0
    y: float = 0.0
    sound: str = ""
    shake: float = 0.0
    color: tuple[int, int, int] = (245, 158, 11)
    size: float = 12.0


def _make_rock_shape(radius: float, rng: random.Random) -> list[tuple[float, float]]:
    verts = 9
    pts = []
    for i in range(verts):
        ang = (i / verts) * math.tau
        r = radius * rng.uniform(0.76, 1.12)
        pts.append((math.cos(ang) * r, math.sin(ang) * r))
    return pts


class AstroEngine:
    def __init__(
        self,
        chapter_id: int = 1,
        upgrades: dict[str, int] | None = None,
        seed: int | None = None,
        endless: bool = False,
    ) -> None:
        self.chapter_id = max(1, min(len(CHAPTERS), chapter_id))
        self.endless = endless
        self.chapter_info = CHAPTERS[self.chapter_id - 1]
        self.target_waves = int(self.chapter_info["waves"])
        self.rng = random.Random(seed)
        u = upgrades or {}

        # Hangar upgrade stats
        self.max_hp = 100.0 + int(u.get("hull", 0)) * 20.0
        self.hp = self.max_hp
        self.shield_duration = 1.00 + int(u.get("shield", 0)) * 0.18
        self.dash_cooldown_max = 10.0
        self.speed_mult = 1.0 + int(u.get("thrusters", 0)) * 0.10
        self.damage_mult = 1.0 + int(u.get("weapons", 0)) * 0.15

        # Ship state
        self.px = VIRTUAL_W / 2.0
        self.py = VIRTUAL_H / 2.0
        self.vx = 0.0
        self.vy = 0.0
        self.angle = -math.pi / 2.0
        self.ship_radius = 18.0

        self.fire_cooldown = 0.0
        self.shield_timer = 0.0
        self.dash_cooldown = 0.0
        self.hit_flash = 0.0

        self.weapon = "pulse"
        self.overcharge_timer = 0.0
        self.wave = 1
        self.wave_kills = 0
        self.wave_target = 6
        self.enemy_spawn_timer = 1.5

        self.bullets: list[Bullet] = []
        self.enemy_bullets: list[EnemyBullet] = []
        self.enemies: list[Enemy] = []
        self.boss: Boss | None = None
        self.chapter_clear = False
        self.powerups: list[PowerUp] = []
        self.asteroids: list[Asteroid] = []
        self.scraps: list[ScrapPickup] = []
        self.events: list[SimEvent] = []

        self.score = 0
        self.scrap_earned = 0
        self.kills = 0
        self.elapsed = 0.0
        self.spawn_timer = 0.4
        self.game_over = False

        # Spawn a few initial asteroids away from the player
        for _ in range(3):
            self._spawn_asteroid(size=3)

    @property
    def shield_active(self) -> bool:
        return self.shield_timer > 0.0

    def _spawn_asteroid(self, size: int = 3, x: float | None = None, y: float | None = None) -> None:
        if x is None or y is None:
            edge = self.rng.choice(["top", "bottom", "left", "right"])
            if edge == "top":
                x, y = self.rng.uniform(0, VIRTUAL_W), -50.0
            elif edge == "bottom":
                x, y = self.rng.uniform(0, VIRTUAL_W), VIRTUAL_H + 50.0
            elif edge == "left":
                x, y = -50.0, self.rng.uniform(0, VIRTUAL_H)
            else:
                x, y = VIRTUAL_W + 50.0, self.rng.uniform(0, VIRTUAL_H)
        ang = math.atan2(VIRTUAL_H / 2 - y + self.rng.uniform(-180, 180), VIRTUAL_W / 2 - x + self.rng.uniform(-180, 180))
        spd = {3: self.rng.uniform(65, 115), 2: self.rng.uniform(100, 160), 1: self.rng.uniform(135, 200)}[size]
        hp = {3: 45.0, 2: 24.0, 1: 12.0}[size]
        radius = {3: 42.0, 2: 26.0, 1: 14.0}[size]
        self.asteroids.append(
            Asteroid(
                x=x,
                y=y,
                vx=math.cos(ang) * spd,
                vy=math.sin(ang) * spd,
                size=size,
                angle=self.rng.uniform(0, math.tau),
                rot_speed=self.rng.uniform(-1.6, 1.6),
                hp=hp,
                max_hp=hp,
                points=_make_rock_shape(radius, self.rng),
            )
        )

    def dash(self, move_x: float, move_y: float) -> bool:
        if self.game_over or self.dash_cooldown > 0.0:
            return False
        dx, dy = move_x, move_y
        mag = math.hypot(dx, dy)
        if mag < 0.01:
            dx, dy = math.cos(self.angle), math.sin(self.angle)
        else:
            dx, dy = dx / mag, dy / mag
        burst = 680.0 * self.speed_mult
        self.vx = dx * burst
        self.vy = dy * burst
        self.shield_timer = self.shield_duration
        self.dash_cooldown = self.dash_cooldown_max
        self.events.append(SimEvent(kind="dash", x=self.px, y=self.py, sound="dash", shake=3.0, color=(76, 184, 232)))
        return True

    def cycle_weapon(self) -> str:
        idx = WEAPON_ORDER.index(self.weapon)
        self.weapon = WEAPON_ORDER[(idx + 1) % len(WEAPON_ORDER)]
        self.events.append(SimEvent(kind="weapon", x=self.px, y=self.py, sound="nav"))
        return self.weapon

    def _spawn_boss(self) -> None:
        hp = 340.0 + self.chapter_id * 160.0 + (self.wave * 20.0 if self.endless else 0.0)
        bname = str(self.chapter_info["boss"]) if not self.endless else f"SECTOR BOSS (W{self.wave})"
        self.boss = Boss(name=bname, x=VIRTUAL_W / 2.0, y=-70.0, hp=hp, max_hp=hp)
        self.events.append(SimEvent(kind="boss_spawn", x=VIRTUAL_W / 2.0, y=120.0, sound="dash", shake=8.0))

    def _on_wave_advance(self) -> None:
        self.wave += 1
        self.wave_kills = 0
        self.wave_target = 6 + self.wave * 2
        if self.endless:
            if self.wave % 5 == 0 and self.boss is None:
                self._spawn_boss()
        elif self.wave > self.target_waves and self.boss is None:
            self._spawn_boss()

    def _spawn_enemy(self) -> None:
        edge = self.rng.choice(["top", "bottom", "left", "right"])
        if edge == "top":
            x, y = self.rng.uniform(40, VIRTUAL_W - 40), -36.0
        elif edge == "bottom":
            x, y = self.rng.uniform(40, VIRTUAL_W - 40), VIRTUAL_H + 36.0
        elif edge == "left":
            x, y = -36.0, self.rng.uniform(40, VIRTUAL_H - 40)
        else:
            x, y = VIRTUAL_W + 36.0, self.rng.uniform(40, VIRTUAL_H - 40)

        roll = self.rng.random()
        if self.wave >= 2 and roll < 0.28:
            kind, hp, rad = "turret", 110.0 + self.wave * 18.0, 24.0
        elif self.wave >= 2 and roll < 0.56:
            kind, hp, rad = "interceptor", 28.0 + self.wave * 4.0, 15.0
        else:
            kind, hp, rad = "scout", 42.0 + self.wave * 7.0, 18.0
        self.enemies.append(Enemy(kind=kind, x=x, y=y, vx=0.0, vy=0.0, hp=hp, max_hp=hp, fire_cd=self.rng.uniform(0.9, 1.8), radius=rad))

    def fire(self) -> bool:
        if self.game_over or self.fire_cooldown > 0.0:
            return False
        nx = self.px + math.cos(self.angle) * 22.0
        ny = self.py + math.sin(self.angle) * 22.0
        rate_mult = 0.65 if self.overcharge_timer > 0 else 1.0

        if self.weapon == "pulse":
            spd = 780.0
            self.bullets.append(
                Bullet(nx, ny, math.cos(self.angle) * spd, math.sin(self.angle) * spd, 16.0 * self.damage_mult, kind="pulse")
            )
            self.fire_cooldown = 0.12 * rate_mult
        else:  # spread
            spd = 680.0
            for off in (-0.28, -0.14, 0.0, 0.14, 0.28):
                ang = self.angle + off
                self.bullets.append(
                    Bullet(nx, ny, math.cos(ang) * spd, math.sin(ang) * spd, 10.0 * self.damage_mult, life=0.95, radius=3.5, kind="spread")
                )
            self.fire_cooldown = 0.42 * rate_mult

        self.events.append(SimEvent(kind="fire", x=nx, y=ny, sound="fire"))
        return True

    def update(self, dt: float, move_x: float, move_y: float, aim_pos: tuple[float, float] | None, firing: bool) -> None:
        if self.game_over:
            return
        self.elapsed += dt

        if self.fire_cooldown > 0:
            self.fire_cooldown = max(0.0, self.fire_cooldown - dt)
        if self.shield_timer > 0:
            self.shield_timer = max(0.0, self.shield_timer - dt)
        if self.dash_cooldown > 0:
            self.dash_cooldown = max(0.0, self.dash_cooldown - dt)
        if self.hit_flash > 0:
            self.hit_flash = max(0.0, self.hit_flash - dt)
        if self.overcharge_timer > 0:
            self.overcharge_timer = max(0.0, self.overcharge_timer - dt)

        # Aim toward mouse cursor (or movement direction if using keyboard/pad only)
        if aim_pos is not None:
            self.angle = math.atan2(aim_pos[1] - self.py, aim_pos[0] - self.px)
        elif abs(move_x) > 0.05 or abs(move_y) > 0.05:
            self.angle = math.atan2(move_y, move_x)

        # Smooth inertial flight
        accel = 1350.0 * self.speed_mult
        mag = math.hypot(move_x, move_y)
        if mag > 1.0:
            move_x /= mag
            move_y /= mag
        self.vx += move_x * accel * dt
        self.vy += move_y * accel * dt
        drag = 0.89 ** (dt * 60.0)
        self.vx *= drag
        self.vy *= drag

        self.px = max(24.0, min(VIRTUAL_W - 24.0, self.px + self.vx * dt))
        self.py = max(24.0, min(VIRTUAL_H - 24.0, self.py + self.vy * dt))

        if firing:
            self.fire()

        # Spawn asteroids periodically (balanced to leave room for enemy waves)
        self.spawn_timer -= dt
        if self.spawn_timer <= 0 and len(self.asteroids) < 8:
            self._spawn_asteroid(size=self.rng.choice([3, 3, 2]))
            self.spawn_timer = max(2.2, 3.6 - self.elapsed * 0.015)

        # Spawn enemy ships in waves
        self.enemy_spawn_timer -= dt
        max_enemies = min(10, 3 + self.wave)
        if self.enemy_spawn_timer <= 0 and len(self.enemies) < max_enemies:
            self._spawn_enemy()
            self.enemy_spawn_timer = max(1.1, 2.6 - self.wave * 0.15)

        # Update bullets
        for b in self.bullets:
            b.x += b.vx * dt
            b.y += b.vy * dt
            b.life -= dt
        self.bullets = [
            b for b in self.bullets
            if b.life > 0 and -20 <= b.x <= VIRTUAL_W + 20 and -20 <= b.y <= VIRTUAL_H + 20
        ]

        # Update asteroids (wrap gently across screen edges)
        for a in self.asteroids:
            a.x += a.vx * dt
            a.y += a.vy * dt
            a.angle += a.rot_speed * dt
            if a.x < -70:
                a.x = VIRTUAL_W + 65
            elif a.x > VIRTUAL_W + 70:
                a.x = -65
            if a.y < -70:
                a.y = VIRTUAL_H + 65
            elif a.y > VIRTUAL_H + 70:
                a.y = -65

        # Bullet -> Asteroid collisions
        new_rocks: list[tuple[int, float, float]] = []
        dead_bullets: set[int] = set()
        dead_rocks: set[int] = set()
        for bi, b in enumerate(self.bullets):
            for ai, a in enumerate(self.asteroids):
                if ai in dead_rocks:
                    continue
                if math.hypot(b.x - a.x, b.y - a.y) <= a.radius + b.radius:
                    dead_bullets.add(bi)
                    a.hp -= b.damage
                    if a.hp <= 0:
                        dead_rocks.add(ai)
                        self.kills += 1
                        self.score += a.size * 15
                        self.events.append(SimEvent(kind="explode", x=a.x, y=a.y, sound="explode", shake=2.5 + a.size * 1.4, size=a.radius))
                        # Only some asteroids drop scrap
                        if self.rng.random() < 0.40:
                            ang = self.rng.uniform(0, math.tau)
                            self.scraps.append(
                                ScrapPickup(x=a.x, y=a.y, vx=math.cos(ang) * 70, vy=math.sin(ang) * 70, value=2)
                            )
                        if a.size > 1:
                            new_rocks.append((a.size - 1, a.x, a.y))
                            new_rocks.append((a.size - 1, a.x, a.y))
                    break

        self.bullets = [b for i, b in enumerate(self.bullets) if i not in dead_bullets]
        self.asteroids = [a for i, a in enumerate(self.asteroids) if i not in dead_rocks]
        for sz, rx, ry in new_rocks:
            self._spawn_asteroid(size=sz, x=rx, y=ry)

        # Asteroid -> Player collision (absorbed by Dash Shield!)
        for a in self.asteroids:
            if math.hypot(self.px - a.x, self.py - a.y) <= a.radius + self.ship_radius:
                if self.shield_active:
                    # Bounce rock gently off the shield
                    ang = math.atan2(a.y - self.py, a.x - self.px)
                    a.vx = math.cos(ang) * 240.0
                    a.vy = math.sin(ang) * 240.0
                    self.events.append(SimEvent(kind="shield_hit", x=(self.px + a.x) / 2, y=(self.py + a.y) / 2, sound="shield"))
                elif self.hit_flash <= 0:
                    dmg = a.size * 10.0
                    self.hp = max(0.0, self.hp - dmg)
                    self.hit_flash = 0.75
                    ang = math.atan2(a.y - self.py, a.x - self.px)
                    a.vx = math.cos(ang) * 200.0
                    a.vy = math.sin(ang) * 200.0
                    self.events.append(SimEvent(kind="hit", x=self.px, y=self.py, sound="hit", shake=8.0, color=(224, 68, 62)))
                    if self.hp <= 0:
                        self.game_over = True
                        self.events.append(SimEvent(kind="game_over", x=self.px, y=self.py, sound="explode", shake=14.0))
                        return

        # Update enemies & enemy firing
        for e in self.enemies:
            ang = math.atan2(self.py - e.y, self.px - e.x)
            e.angle = ang
            dist = math.hypot(self.px - e.x, self.py - e.y)
            if e.kind == "interceptor":
                e.vx = math.cos(ang) * 235.0
                e.vy = math.sin(ang) * 235.0
            elif e.kind == "turret":
                spd = 52.0 if dist > 220 else 0.0
                e.vx = math.cos(ang) * spd
                e.vy = math.sin(ang) * spd
                e.fire_cd -= dt
                if e.fire_cd <= 0:
                    e.fire_cd = 2.1
                    for i in range(4):
                        sa = ang + i * (math.pi / 2.0)
                        self.enemy_bullets.append(EnemyBullet(e.x, e.y, math.cos(sa) * 210.0, math.sin(sa) * 210.0))
            else:  # scout
                spd = 135.0 if dist > 260 else 20.0
                strafe = ang + math.pi / 2.0
                e.vx = math.cos(ang) * spd + math.cos(strafe) * 65.0
                e.vy = math.sin(ang) * spd + math.sin(strafe) * 65.0
                e.fire_cd -= dt
                if e.fire_cd <= 0:
                    e.fire_cd = 1.65
                    self.enemy_bullets.append(EnemyBullet(e.x, e.y, math.cos(ang) * 280.0, math.sin(ang) * 280.0))
            e.x += e.vx * dt
            e.y += e.vy * dt

        # Update enemy bullets & check player hits
        kept_eb: list[EnemyBullet] = []
        for eb in self.enemy_bullets:
            eb.x += eb.vx * dt
            eb.y += eb.vy * dt
            eb.life -= dt
            if math.hypot(eb.x - self.px, eb.y - self.py) <= eb.radius + self.ship_radius:
                if self.shield_active:
                    self.events.append(SimEvent(kind="shield_hit", x=eb.x, y=eb.y, sound="shield"))
                elif self.hit_flash <= 0:
                    self.hp = max(0.0, self.hp - eb.damage)
                    self.hit_flash = 0.65
                    self.events.append(SimEvent(kind="hit", x=self.px, y=self.py, sound="hit", shake=6.0))
                    if self.hp <= 0:
                        self.game_over = True
                        self.events.append(SimEvent(kind="game_over", x=self.px, y=self.py, sound="explode", shake=14.0))
                        return
                continue
            if eb.life > 0 and -20 <= eb.x <= VIRTUAL_W + 20 and -20 <= eb.y <= VIRTUAL_H + 20:
                kept_eb.append(eb)
        self.enemy_bullets = kept_eb

        # Player bullets -> Enemies
        dead_enemies: set[int] = set()
        for bi, b in enumerate(self.bullets):
            for ei, e in enumerate(self.enemies):
                if ei in dead_enemies or id(e) in b.hit_ids:
                    continue
                if math.hypot(b.x - e.x, b.y - e.y) <= e.radius + b.radius:
                    e.hp -= b.damage
                    b.hit_ids.add(id(e))
                    if not b.pierce:
                        b.life = 0.0
                    if e.hp <= 0:
                        dead_enemies.add(ei)
                        self.kills += 1
                        self.wave_kills += 1
                        self.score += 60 if e.kind == "scout" else (110 if e.kind == "turret" else 80)
                        self.events.append(SimEvent(kind="explode", x=e.x, y=e.y, sound="explode", shake=4.5, size=e.radius))
                        if self.rng.random() < 0.65:
                            self.scraps.append(ScrapPickup(e.x, e.y, 0.0, 0.0, value=4))
                        if self.rng.random() < 0.32:
                            pk = "repair" if self.rng.random() < 0.70 else "overcharge"
                            self.powerups.append(PowerUp(kind=pk, x=e.x, y=e.y))
                        if self.wave_kills >= self.wave_target:
                            self._on_wave_advance()
                    if not b.pierce:
                        break
        self.enemies = [e for i, e in enumerate(self.enemies) if i not in dead_enemies]
        self.bullets = [b for b in self.bullets if b.life > 0]

        # Update Boss AI & attacks
        if self.boss is not None:
            b = self.boss
            b.phase_timer += dt
            target_y = 140.0
            if b.y < target_y:
                b.y = min(target_y, b.y + 110.0 * dt)
            else:
                b.x = VIRTUAL_W / 2.0 + math.sin(b.phase_timer * 0.85) * 320.0
            b.fire_cd -= dt
            if b.fire_cd <= 0:
                b.pattern = (b.pattern + 1) % 2
                if b.pattern == 0:
                    # Radial bullet-hell ring
                    n = 8 + self.chapter_id
                    for i in range(n):
                        ang = (i / n) * math.tau + b.phase_timer * 0.4
                        self.enemy_bullets.append(EnemyBullet(b.x, b.y, math.cos(ang) * 200.0, math.sin(ang) * 200.0, damage=12.0))
                    b.fire_cd = 1.65
                else:
                    # Aimed 5-way burst
                    aim = math.atan2(self.py - b.y, self.px - b.x)
                    for off in (-0.36, -0.18, 0.0, 0.18, 0.36):
                        self.enemy_bullets.append(EnemyBullet(b.x, b.y, math.cos(aim + off) * 270.0, math.sin(aim + off) * 270.0, damage=13.0))
                    b.fire_cd = 1.45

            # Player bullets -> Boss
            for bullet in self.bullets:
                if bullet.life > 0 and math.hypot(bullet.x - b.x, bullet.y - b.y) <= b.radius + bullet.radius:
                    b.hp -= bullet.damage
                    bullet.life = 0.0
                    if b.hp <= 0:
                        self.score += 500 * self.chapter_id
                        reward = int(self.chapter_info["reward"]) if not self.endless else 150
                        self.scrap_earned += reward
                        self.events.append(SimEvent(kind="explode", x=b.x, y=b.y, sound="explode", shake=14.0, size=64.0))
                        self.boss = None
                        if not self.endless:
                            self.chapter_clear = True
                            self.events.append(SimEvent(kind="chapter_clear", x=b.x, y=b.y, sound="buy", shake=10.0))
                        break
            self.bullets = [bl for bl in self.bullets if bl.life > 0]

        # Temporary mid-run powerups
        kept_pu: list[PowerUp] = []
        for pu in self.powerups:
            pu.life -= dt
            if math.hypot(pu.x - self.px, pu.y - self.py) <= 28.0:
                if pu.kind == "repair":
                    self.hp = min(self.max_hp, self.hp + 25.0)
                else:
                    self.overcharge_timer = 8.0
                self.events.append(SimEvent(kind="scrap", x=pu.x, y=pu.y, sound="buy"))
            elif pu.life > 0:
                kept_pu.append(pu)
        self.powerups = kept_pu

        # Enemy body -> Player collision
        for e in self.enemies:
            if math.hypot(self.px - e.x, self.py - e.y) <= e.radius + self.ship_radius:
                if self.shield_active:
                    e.hp = 0
                    self.events.append(SimEvent(kind="shield_hit", x=e.x, y=e.y, sound="shield"))
                elif e.kind == "interceptor":
                    # Interceptors detonate on impact for big single-hit damage
                    e.hp = 0
                    self.hp = max(0.0, self.hp - 24.0)
                    self.hit_flash = 0.75
                    self.events.append(SimEvent(kind="explode", x=e.x, y=e.y, sound="explode", shake=10.0, size=36.0))
                    if self.hp <= 0:
                        self.game_over = True
                        self.events.append(SimEvent(kind="game_over", x=self.px, y=self.py, sound="explode", shake=14.0))
                        return
                elif self.hit_flash <= 0:
                    self.hp = max(0.0, self.hp - 18.0)
                    self.hit_flash = 0.75
                    self.events.append(SimEvent(kind="hit", x=self.px, y=self.py, sound="hit", shake=8.0))
                    if self.hp <= 0:
                        self.game_over = True
                        self.events.append(SimEvent(kind="game_over", x=self.px, y=self.py, sound="explode", shake=14.0))
                        return
        self.enemies = [e for e in self.enemies if e.hp > 0]

        # Scrap magnet pickup
        kept_scraps: list[ScrapPickup] = []
        for s in self.scraps:
            s.life -= dt
            s.x += s.vx * dt
            s.y += s.vy * dt
            s.vx *= 0.94
            s.vy *= 0.94
            d = math.hypot(self.px - s.x, self.py - s.y)
            if d < 140.0 and d > 1.0:
                s.x += (self.px - s.x) / d * 340.0 * dt
                s.y += (self.py - s.y) / d * 340.0 * dt
            if d < 24.0:
                self.scrap_earned += s.value
                self.score += s.value * 2
                self.events.append(SimEvent(kind="scrap", x=s.x, y=s.y, sound="scrap"))
            elif s.life > 0:
                kept_scraps.append(s)
        self.scraps = kept_scraps

    def pop_events(self) -> list[SimEvent]:
        evts = self.events
        self.events = []
        return evts
