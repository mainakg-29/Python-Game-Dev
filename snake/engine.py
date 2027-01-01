"""Headless simulation engine for Neon Snake: Overdrive (zero Pygame dependency)."""

from __future__ import annotations

import random
from dataclasses import dataclass

from .constants import (
    GRID_COLS,
    GRID_ROWS,
    LEVELS,
    MODE_CAMPAIGN,
    PHASE_COOLDOWN,
    PHASE_DURATION,
    PHASE_SPEED_MULT,
    get_map_layout,
)

UP = (0, -1)
DOWN = (0, 1)
LEFT = (-1, 0)
RIGHT = (1, 0)


@dataclass
class EngineEvent:
    kind: str
    text: str = ""
    sound: str = ""
    shake: float = 0.0
    color: tuple[int, int, int] = (238, 248, 244)
    cell: tuple[int, int] | None = None


class SnakeEngine:
    def __init__(
        self,
        mode: str = MODE_CAMPAIGN,
        start_level: int = 1,
        seed: int | None = None,
        variant: str = "classic",
    ) -> None:
        self.mode = mode
        self.variant = variant if variant in ("classic", "pillars", "labyrinth") else "classic"
        self.start_level = max(1, min(len(LEVELS), start_level))
        self.level_index = self.start_level - 1
        self.rng = random.Random(seed)

        self.snake: list[tuple[int, int]] = []
        self.direction: tuple[int, int] = RIGHT
        self._dir_queue: list[tuple[int, int]] = []
        self.food: tuple[int, int] = (0, 0)
        self.bonus_food: tuple[int, int] | None = None
        self.bonus_timer = 0.0

        self.score = 0
        self.food_eaten = 0
        self.total_food = 0
        self.obstacles, self.portals = get_map_layout(
            self.variant if mode == MODE_CAMPAIGN else "classic",
            level=self.level_number,
            shrink=self.shrink_margin,
            rng=self.rng,
        )
        self.elapsed = 0.0
        self._move_accum = 0.0

        # Unique mechanic: Phase Dash (pass through own tail on cooldown)
        self.phase_timer = 0.0
        self.phase_cooldown = 0.0
        self.phases_used = 0

        self.game_over = False
        self.level_clear = False
        self.campaign_complete = False
        self.events: list[EngineEvent] = []

        self._reset_snake()
        self._spawn_food()

    @property
    def level(self) -> dict[str, object]:
        return LEVELS[min(self.level_index, len(LEVELS) - 1)]

    @property
    def level_number(self) -> int:
        return self.level_index + 1

    @property
    def shrink_margin(self) -> int:
        if self.mode == MODE_CAMPAIGN:
            return int(self.level["shrink"])
        # Endless mode gradually shrinks after 12 and 26 food eaten
        if self.total_food >= 26:
            return 2
        if self.total_food >= 12:
            return 1
        return 0

    @property
    def portals_enabled(self) -> bool:
        if self.mode == MODE_CAMPAIGN:
            return bool(self.level["portals"])
        # Endless toggles portals on every 10 food eaten
        return (self.total_food // 10) % 2 == 1

    @property
    def phase_active(self) -> bool:
        return self.phase_timer > 0.0

    def arena_bounds(self) -> tuple[int, int, int, int]:
        """Return inclusive (min_col, min_row, max_col, max_row) inside hazard border."""
        m = self.shrink_margin
        return (m, m, GRID_COLS - 1 - m, GRID_ROWS - 1 - m)

    def current_speed(self) -> float:
        if self.mode == MODE_CAMPAIGN:
            base = float(self.level["speed"])
        else:
            base = min(15.5, 8.0 + self.total_food * 0.22)
        return base * (PHASE_SPEED_MULT if self.phase_active else 1.0)

    def _reset_snake(self) -> None:
        cx = GRID_COLS // 2
        cy = GRID_ROWS // 2
        self.snake = [(cx, cy), (cx - 1, cy), (cx - 2, cy)]
        self.direction = RIGHT
        self._dir_queue.clear()
        self._move_accum = 0.0

    def _free_cell(self) -> tuple[int, int]:
        min_c, min_r, max_c, max_r = self.arena_bounds()
        occupied = set(self.snake) | self.obstacles | set(self.portals.keys())
        occupied.add(self.food)
        if self.bonus_food is not None:
            occupied.add(self.bonus_food)
        candidates = [
            (c, r)
            for c in range(min_c, max_c + 1)
            for r in range(min_r, max_r + 1)
            if (c, r) not in occupied
        ]
        if not candidates:
            return (min_c, min_r)
        return self.rng.choice(candidates)

    def _spawn_food(self) -> None:
        self.food = self._free_cell()
        if self.bonus_food is None and self.rng.random() < 0.22:
            self.bonus_food = self._free_cell()
            self.bonus_timer = 7.0

    def set_direction(self, new_dir: tuple[int, int]) -> None:
        """Queue a direction change while blocking direct 180-degree reversals."""
        if self.game_over or self.level_clear or self.campaign_complete:
            return
        last = self._dir_queue[-1] if self._dir_queue else self.direction
        if new_dir == last:
            return
        if new_dir[0] + last[0] == 0 and new_dir[1] + last[1] == 0:
            return
        if len(self._dir_queue) < 2:
            self._dir_queue.append(new_dir)

    def activate_phase(self) -> bool:
        if self.game_over or self.level_clear or self.campaign_complete:
            return False
        if self.phase_active or self.phase_cooldown > 0.0:
            return False
        self.phase_timer = PHASE_DURATION
        self.phase_cooldown = PHASE_COOLDOWN
        self.phases_used += 1
        self.events.append(
            EngineEvent(
                kind="popup",
                text="PHASE DASH!",
                sound="phase",
                shake=3.5,
                color=(64, 228, 255),
                cell=self.snake[0],
            )
        )
        return True

    def next_level(self) -> None:
        if self.level_index + 1 >= len(LEVELS):
            self.campaign_complete = True
            return
        self.level_index += 1
        self.food_eaten = 0
        self.level_clear = False
        self.phase_timer = 0.0
        self.phase_cooldown = 0.0
        self.bonus_food = None
        self.obstacles, self.portals = get_map_layout(
            self.variant if self.mode == MODE_CAMPAIGN else "classic",
            level=self.level_number,
            shrink=self.shrink_margin,
            rng=self.rng,
        )
        self._reset_snake()
        self._spawn_food()

    def _step_snake(self) -> None:
        if self._dir_queue:
            self.direction = self._dir_queue.pop(0)

        hx, hy = self.snake[0]
        dx, dy = self.direction
        nx, ny = hx + dx, hy + dy
        min_c, min_r, max_c, max_r = self.arena_bounds()

        # Wall / Portal handling
        if nx < min_c or nx > max_c or ny < min_r or ny > max_r:
            if self.portals_enabled:
                if nx < min_c:
                    nx = max_c
                elif nx > max_c:
                    nx = min_c
                if ny < min_r:
                    ny = max_r
                elif ny > max_r:
                    ny = min_r
            else:
                self.game_over = True
                self.events.append(EngineEvent(kind="game_over", sound="crash", shake=9.0, cell=(hx, hy)))
                return

        # Inner obstacle collision
        if (nx, ny) in self.obstacles:
            self.game_over = True
            self.events.append(EngineEvent(kind="game_over", sound="crash", shake=9.0, cell=(hx, hy)))
            return

        # Inner portal teleportation
        if (nx, ny) in self.portals:
            nx, ny = self.portals[(nx, ny)]
            self.events.append(EngineEvent(kind="popup", text="WARP!", sound="phase", color=(64, 228, 255), cell=(nx, ny)))

        # Tail collision (ignored while Phase Dash is active!)
        will_grow = (nx, ny) == self.food or (self.bonus_food is not None and (nx, ny) == self.bonus_food)
        check_body = self.snake if will_grow else self.snake[:-1]
        if not self.phase_active and (nx, ny) in check_body:
            self.game_over = True
            self.events.append(EngineEvent(kind="game_over", sound="crash", shake=9.0, cell=(nx, ny)))
            return

        self.snake.insert(0, (nx, ny))

        if (nx, ny) == self.food:
            self.food_eaten += 1
            self.total_food += 1
            pts = 100 * self.level_number
            self.score += pts
            self.events.append(
                EngineEvent(kind="eat", text=f"+{pts}", sound="eat", color=(128, 255, 114), cell=(nx, ny))
            )
            if self.mode == MODE_CAMPAIGN and self.food_eaten >= int(self.level["target"]):
                if self.level_index + 1 >= len(LEVELS):
                    self.campaign_complete = True
                    self.score += 1000
                    self.events.append(EngineEvent(kind="campaign_complete", text="OVERDRIVE CLEAR!", sound="clear", color=(255, 212, 72)))
                else:
                    self.level_clear = True
                    self.score += 400 * self.level_number
                    self.events.append(EngineEvent(kind="level_clear", text=f"LEVEL {self.level_number} CLEAR!", sound="clear", color=(128, 255, 114)))
                return
            self._spawn_food()
        elif self.bonus_food is not None and (nx, ny) == self.bonus_food:
            pts = 250 * self.level_number
            self.score += pts
            self.bonus_food = None
            self.bonus_timer = 0.0
            self.phase_cooldown = max(0.0, self.phase_cooldown - 2.5)
            self.events.append(
                EngineEvent(kind="bonus", text=f"BONUS +{pts}", sound="bonus", shake=4.0, color=(255, 212, 72), cell=(nx, ny))
            )
        else:
            self.snake.pop()

    def update(self, dt: float) -> None:
        if self.game_over or self.level_clear or self.campaign_complete:
            return
        self.elapsed += dt

        if self.phase_timer > 0:
            self.phase_timer = max(0.0, self.phase_timer - dt)
        if self.phase_cooldown > 0:
            self.phase_cooldown = max(0.0, self.phase_cooldown - dt)

        if self.bonus_food is not None:
            self.bonus_timer -= dt
            if self.bonus_timer <= 0:
                self.bonus_food = None

        step_interval = 1.0 / self.current_speed()
        self._move_accum += dt
        while self._move_accum >= step_interval:
            self._move_accum -= step_interval
            self._step_snake()
            if self.game_over or self.level_clear or self.campaign_complete:
                break

    def pop_events(self) -> list[EngineEvent]:
        evts = self.events
        self.events = []
        return evts
