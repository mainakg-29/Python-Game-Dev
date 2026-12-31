"""Headless Gravity Flip Runner simulation engine."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .constants import (
    CEILING_Y,
    DASH_DRAIN_PER_SEC,
    DASH_MAX,
    DASH_MIN_ACTIVATE,
    DASH_SPEED_MULT,
    FLOOR_Y,
    GRAVITY_ACCEL,
    MAX_FALL_SPEED,
    MODE_CAMPAIGN,
    PLAYER_H,
    PLAYER_W,
    PLAYER_X,
    SECTORS,
    WINDOW_WIDTH,
)


@dataclass
class Obstacle:
    kind: str  # "spike_floor", "spike_ceil", "laser", "moving"
    x: float
    y: float
    w: float
    h: float
    base_y: float = 0.0
    phase: float = 0.0
    amp: float = 0.0
    freq: float = 2.0
    alive: bool = True

    def rect_tuple(self) -> tuple[float, float, float, float]:
        return (self.x, self.y, self.w, self.h)


@dataclass
class Orb:
    x: float
    y: float
    radius: float = 11.0
    collected: bool = False


@dataclass
class EngineEvent:
    kind: str
    text: str = ""
    x: float = 0.0
    y: float = 0.0
    sound: str = ""
    shake: float = 0.0
    color: tuple[int, int, int] = (240, 246, 255)


def _rects_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and ax + aw > bx and ay < by + bh and ay + ah > by


class RunnerEngine:
    def __init__(self, mode: str = MODE_CAMPAIGN, start_sector: int = 1, seed: int | None = None) -> None:
        self.mode = mode
        self.start_sector = max(1, min(len(SECTORS), start_sector))
        self.sector_index = self.start_sector - 1
        self.rng = random.Random(seed)

        self.player_x = float(PLAYER_X)
        self.player_y = float(FLOOR_Y - PLAYER_H)
        self.vy = 0.0
        self.gravity_dir = 1  # +1 = down (floor), -1 = up (ceiling)
        self.on_surface = True

        self.distance = 0.0
        self.sector_distance = 0.0
        self.score = 0
        self.orbs_collected = 0
        self.combo = 0
        self.combo_timer = 0.0
        self.max_combo = 0
        self.flips = 0
        self.smashed = 0
        self.elapsed = 0.0

        self.dash_meter = 30.0  # Earn full Phase Dash by collecting orbs
        self.dash_active = False

        self.obstacles: list[Obstacle] = []
        self.orbs: list[Orb] = []
        self.spawn_timer = 0.75
        self.events: list[EngineEvent] = []

        self.game_over = False
        self.sector_clear = False
        self.campaign_complete = False
        self.lives = 1 if self.mode == MODE_CAMPAIGN else 3
        self.invuln_timer = 0.0

    @property
    def sector(self) -> dict[str, object]:
        return SECTORS[min(self.sector_index, len(SECTORS) - 1)]

    @property
    def sector_number(self) -> int:
        return self.sector_index + 1

    def current_speed(self) -> float:
        if self.mode == MODE_CAMPAIGN:
            base = float(self.sector["speed"])
        else:
            base = min(640.0, 320.0 + self.distance * 0.022)
        return base * (DASH_SPEED_MULT if self.dash_active else 1.0)

    def target_distance(self) -> float:
        return float(self.sector["distance"])

    def flip(self) -> bool:
        if self.game_over or self.sector_clear or self.campaign_complete:
            return False
        self.gravity_dir *= -1
        self.vy = 220.0 * self.gravity_dir
        self.on_surface = False
        self.flips += 1
        self.events.append(
            EngineEvent(
                kind="flip",
                x=self.player_x + PLAYER_W / 2,
                y=self.player_y + PLAYER_H / 2,
                sound="flip",
                color=(0, 232, 255),
            )
        )
        return True

    def activate_dash(self) -> bool:
        if self.game_over or self.sector_clear or self.campaign_complete or self.dash_active:
            return False
        if self.dash_meter >= DASH_MIN_ACTIVATE:
            self.dash_active = True
            self.events.append(
                EngineEvent(
                    kind="popup",
                    text="PHASE DASH!",
                    x=self.player_x + 40,
                    y=self.player_y - 18,
                    sound="dash",
                    shake=4.0,
                    color=(0, 232, 255),
                )
            )
            return True
        return False

    def next_sector(self) -> None:
        if self.sector_index + 1 >= len(SECTORS):
            self.campaign_complete = True
            return
        self.sector_index += 1
        self.sector_distance = 0.0
        self.obstacles.clear()
        self.orbs.clear()
        self.spawn_timer = 0.7
        self.sector_clear = False
        self.dash_active = False
        self.dash_meter = max(self.dash_meter, 50.0)
        self.player_y = float(FLOOR_Y - PLAYER_H)
        self.vy = 0.0
        self.gravity_dir = 1
        self.on_surface = True

    def _spawn_wave(self) -> None:
        x = float(WINDOW_WIDTH + 60)
        allow_moving = bool(self.sector["allow_moving"]) or (self.mode != MODE_CAMPAIGN and self.distance > 1800)
        allow_laser = bool(self.sector["allow_laser"]) or (self.mode != MODE_CAMPAIGN and self.distance > 800)

        choices = ["spike_floor", "spike_ceil"]
        if allow_laser:
            choices.append("laser")
        if allow_moving:
            choices.append("moving")
        kind = self.rng.choice(choices)

        if kind == "spike_floor":
            h = self.rng.uniform(76, 142)
            w = self.rng.uniform(36, 58)
            self.obstacles.append(Obstacle(kind=kind, x=x, y=FLOOR_Y - h, w=w, h=h))
            # Reward orbs centered at runner height along the ceiling side
            for i in range(3):
                self.orbs.append(Orb(x=x - 10 + i * 38, y=CEILING_Y + PLAYER_H / 2))
            if self.rng.random() < float(self.sector.get("double_chance", 0.2)):
                ch = self.rng.uniform(72, 128)
                self.obstacles.append(Obstacle(kind="spike_ceil", x=x + 210, y=CEILING_Y, w=40, h=ch))
        elif kind == "spike_ceil":
            h = self.rng.uniform(76, 142)
            w = self.rng.uniform(36, 58)
            self.obstacles.append(Obstacle(kind=kind, x=x, y=CEILING_Y, w=w, h=h))
            for i in range(3):
                self.orbs.append(Orb(x=x - 10 + i * 38, y=FLOOR_Y - PLAYER_H / 2))
            if self.rng.random() < float(self.sector.get("double_chance", 0.2)):
                fh = self.rng.uniform(72, 128)
                self.obstacles.append(Obstacle(kind="spike_floor", x=x + 210, y=FLOOR_Y - fh, w=40, h=fh))
        elif kind == "laser":
            mid = (CEILING_Y + FLOOR_Y) / 2 + self.rng.uniform(-70, 70)
            h = 26.0
            w = self.rng.uniform(96, 150)
            self.obstacles.append(Obstacle(kind=kind, x=x, y=mid - h / 2, w=w, h=h))
            orb_y = CEILING_Y + PLAYER_H / 2 if mid > (CEILING_Y + FLOOR_Y) / 2 else FLOOR_Y - PLAYER_H / 2
            for i in range(3):
                self.orbs.append(Orb(x=x + 20 + i * 38, y=orb_y))
        else:
            h = 74.0
            w = 34.0
            base_y = (CEILING_Y + FLOOR_Y) / 2 - h / 2
            amp = (FLOOR_Y - CEILING_Y) / 2 - h / 2 - 22
            self.obstacles.append(
                Obstacle(
                    kind=kind,
                    x=x,
                    y=base_y,
                    w=w,
                    h=h,
                    base_y=base_y,
                    phase=self.rng.uniform(0, math.tau),
                    amp=amp,
                    freq=self.rng.uniform(2.0, 3.1),
                )
            )
            self.orbs.append(Orb(x=x + 80, y=(CEILING_Y + FLOOR_Y) / 2))

    def update(self, dt: float) -> None:
        if self.game_over or self.sector_clear or self.campaign_complete:
            return

        self.elapsed += dt
        speed = self.current_speed()
        step_dist = speed * dt
        self.distance += step_dist
        self.sector_distance += step_dist
        self.score += int(step_dist * 0.1)

        if self.combo_timer > 0:
            self.combo_timer = max(0.0, self.combo_timer - dt)
            if self.combo_timer == 0:
                self.combo = 0

        if self.invuln_timer > 0:
            self.invuln_timer = max(0.0, self.invuln_timer - dt)

        if self.dash_active:
            self.dash_meter -= DASH_DRAIN_PER_SEC * dt
            if self.dash_meter <= 0:
                self.dash_meter = 0.0
                self.dash_active = False

        # Player gravity physics
        self.vy += GRAVITY_ACCEL * self.gravity_dir * dt
        self.vy = max(-MAX_FALL_SPEED, min(MAX_FALL_SPEED, self.vy))
        self.player_y += self.vy * dt

        if self.player_y <= CEILING_Y:
            self.player_y = float(CEILING_Y)
            self.vy = 0.0
            self.on_surface = self.gravity_dir == -1
        elif self.player_y + PLAYER_H >= FLOOR_Y:
            self.player_y = float(FLOOR_Y - PLAYER_H)
            self.vy = 0.0
            self.on_surface = self.gravity_dir == 1
        else:
            self.on_surface = False

        # Spawn waves
        self.spawn_timer -= dt
        if self.spawn_timer <= 0:
            self._spawn_wave()
            lo, hi = self.sector["spawn_gap"]  # type: ignore[misc]
            self.spawn_timer = self.rng.uniform(float(lo), float(hi))

        # Move obstacles & orbs
        for obs in self.obstacles:
            obs.x -= speed * dt
            if obs.kind == "moving":
                obs.y = obs.base_y + math.sin(self.elapsed * obs.freq + obs.phase) * obs.amp

        for orb in self.orbs:
            orb.x -= speed * dt

        # Forgiving hitbox inset for fair gameplay
        pbox = (self.player_x + 5, self.player_y + 5, PLAYER_W - 10, PLAYER_H - 10)

        for orb in self.orbs:
            if orb.collected:
                continue
            obox = (orb.x - orb.radius, orb.y - orb.radius, orb.radius * 2, orb.radius * 2)
            if _rects_overlap(pbox, obox):
                orb.collected = True
                self.orbs_collected += 1
                self.combo += 1
                self.combo_timer = 2.6
                self.max_combo = max(self.max_combo, self.combo)
                pts = 25 * min(self.combo, 8)
                self.score += pts
                if not self.dash_active:
                    self.dash_meter = min(DASH_MAX, self.dash_meter + 12.0)
                self.events.append(
                    EngineEvent(
                        kind="orb",
                        text=f"+{pts}",
                        x=orb.x,
                        y=orb.y,
                        sound="orb",
                        color=(255, 212, 68),
                    )
                )

        for obs in self.obstacles:
            if not obs.alive:
                continue
            if _rects_overlap(pbox, obs.rect_tuple()):
                if self.dash_active:
                    obs.alive = False
                    self.smashed += 1
                    self.score += 120
                    self.events.append(
                        EngineEvent(
                            kind="smash",
                            text="SMASH +120",
                            x=obs.x + obs.w / 2,
                            y=obs.y + obs.h / 2,
                            sound="smash",
                            shake=5.5,
                            color=(0, 232, 255),
                        )
                    )
                elif self.invuln_timer > 0:
                    continue
                elif self.lives > 1:
                    self.lives -= 1
                    self.invuln_timer = 1.6
                    obs.alive = False
                    self.combo = 0
                    self.combo_timer = 0.0
                    self.events.append(
                        EngineEvent(
                            kind="popup",
                            text=f"HIT! {self.lives} LIVES LEFT" if self.lives > 1 else "LAST LIFE!",
                            x=self.player_x + PLAYER_W / 2,
                            y=self.player_y - 16,
                            sound="crash",
                            shake=8.0,
                            color=(255, 76, 98),
                        )
                    )
                else:
                    self.lives = 0
                    self.game_over = True
                    self.events.append(
                        EngineEvent(
                            kind="game_over",
                            x=self.player_x + PLAYER_W / 2,
                            y=self.player_y + PLAYER_H / 2,
                            sound="crash",
                            shake=10.0,
                            color=(255, 76, 98),
                        )
                    )
                    return

        self.obstacles = [o for o in self.obstacles if o.alive and o.x + o.w > -40]
        self.orbs = [o for o in self.orbs if not o.collected and o.x + o.radius > -40]

        # Sector clear check in Campaign mode
        if self.mode == MODE_CAMPAIGN and self.sector_distance >= self.target_distance():
            if self.sector_index + 1 >= len(SECTORS):
                self.campaign_complete = True
                self.score += 1000
                self.events.append(
                    EngineEvent(kind="campaign_complete", text="CAMPAIGN COMPLETE!", sound="clear", color=(64, 245, 148))
                )
            else:
                self.sector_clear = True
                self.score += 500 * self.sector_number
                self.events.append(
                    EngineEvent(kind="sector_clear", text=f"SECTOR {self.sector_number} CLEAR!", sound="clear", color=(64, 245, 148))
                )

    def pop_events(self) -> list[EngineEvent]:
        evts = self.events
        self.events = []
        return evts
