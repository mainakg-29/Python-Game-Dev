"""Headless, SRS-compliant Tetris game engine with Chrono-Shift mechanic."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from .constants import (
    BOARD_COLS,
    CHRONO_DRAIN_PER_SEC,
    CHRONO_GRAVITY_FACTOR,
    CHRONO_MAX,
    CHRONO_MIN_ACTIVATE,
    CHRONO_SCORE_MULT,
    HIDDEN_ROWS,
    I_KICKS,
    JLSTZ_KICKS,
    LINE_SCORES,
    LOCK_DELAY,
    MAX_LOCK_RESETS,
    MODE_MARATHON,
    MODE_SPRINT,
    PIECE_ORDER,
    SHAPES,
    SPRINT_TARGET_LINES,
    TOTAL_ROWS,
    TSPIN_SCORES,
    gravity_interval,
)


@dataclass
class Piece:
    kind: str
    rotation: int = 0
    x: int = 3
    y: int = 0

    def cells(self, rot: int | None = None, x: int | None = None, y: int | None = None) -> list[tuple[int, int]]:
        r = self.rotation if rot is None else rot
        px = self.x if x is None else x
        py = self.y if y is None else y
        return [(px + cx, py + cy) for cx, cy in SHAPES[self.kind][r]]


@dataclass
class EngineEvent:
    kind: str
    text: str = ""
    rows: list[int] = field(default_factory=list)
    sound: str = ""
    shake: float = 0.0
    color: tuple[int, int, int] = (238, 244, 255)


class TetrisEngine:
    """Core Tetris logic separated from rendering and input polling."""

    def __init__(self, mode: str = MODE_MARATHON, start_level: int = 1, seed: int | None = None) -> None:
        self.mode = mode
        self.start_level = max(1, min(10, start_level))
        self.rng = random.Random(seed)

        self.board: list[list[str | None]] = [[None for _ in range(BOARD_COLS)] for _ in range(TOTAL_ROWS)]
        self._bag: list[str] = []
        self.queue: list[str] = []
        self.hold_kind: str | None = None
        self.hold_used = False
        self.active: Piece | None = None

        self.score = 0
        self.level = self.start_level
        self.lines = 0
        self.combo = -1
        self.max_combo = 0
        self.b2b = False
        self.tspins = 0
        self.tetrises = 0
        self.elapsed = 0.0

        self.game_over = False
        self.victory = False
        self.last_action_rotate = False
        self.last_kick_used = False

        self.gravity_timer = 0.0
        self.lock_timer = 0.0
        self.lock_resets = 0
        self.is_grounded = False

        # Chrono-Shift unique mechanic
        self.chrono_meter = 50.0  # Start with 1 ready charge for players to discover
        self.chrono_active = False

        # Transient events consumed by the UI layer
        self.events: list[EngineEvent] = []

        self._refill_queue()
        self.spawn_next()

    def _refill_queue(self) -> None:
        while len(self.queue) < 6:
            if not self._bag:
                bag = list(PIECE_ORDER)
                self.rng.shuffle(bag)
                self._bag = bag
            self.queue.append(self._bag.pop())

    def spawn_next(self) -> bool:
        self._refill_queue()
        kind = self.queue.pop(0)
        self._refill_queue()
        self.active = Piece(kind=kind, rotation=0, x=3, y=0)
        self.hold_used = False
        self.last_action_rotate = False
        self.last_kick_used = False
        self.lock_timer = 0.0
        self.lock_resets = 0
        self.gravity_timer = 0.0

        if not self._is_valid(self.active):
            self.game_over = True
            self.events.append(EngineEvent(kind="game_over", sound="game_over"))
            return False

        self.is_grounded = self._is_on_ground()
        return True

    def _is_valid(self, piece: Piece, rot: int | None = None, x: int | None = None, y: int | None = None) -> bool:
        for cx, cy in piece.cells(rot=rot, x=x, y=y):
            if cx < 0 or cx >= BOARD_COLS or cy >= TOTAL_ROWS:
                return False
            if cy >= 0 and self.board[cy][cx] is not None:
                return False
        return True

    def _is_on_ground(self) -> bool:
        if self.active is None:
            return False
        return not self._is_valid(self.active, y=self.active.y + 1)

    def _reset_lock_if_needed(self) -> None:
        if self._is_on_ground():
            self.is_grounded = True
            if self.lock_resets < MAX_LOCK_RESETS:
                self.lock_timer = 0.0
                self.lock_resets += 1
        else:
            self.is_grounded = False
            self.lock_timer = 0.0

    def move(self, dx: int, dy: int = 0) -> bool:
        if self.active is None or self.game_over or self.victory:
            return False
        if self._is_valid(self.active, x=self.active.x + dx, y=self.active.y + dy):
            self.active.x += dx
            self.active.y += dy
            self.last_action_rotate = False
            self.last_kick_used = False
            if dx != 0:
                self._reset_lock_if_needed()
                self.events.append(EngineEvent(kind="move", sound="move"))
            else:
                self.is_grounded = self._is_on_ground()
            return True
        return False

    def soft_drop(self) -> bool:
        moved = self.move(0, 1)
        if moved:
            self.score += 1
            self.gravity_timer = 0.0
            self.events.append(EngineEvent(kind="soft_drop", sound="soft_drop"))
        return moved

    def rotate(self, direction: int) -> bool:
        """Rotate active piece using SRS kicks. direction: +1 for CW, -1 for CCW."""
        if self.active is None or self.game_over or self.victory:
            return False
        if self.active.kind == "O":
            return True

        old_rot = self.active.rotation
        new_rot = (old_rot + direction) % 4
        kicks = I_KICKS if self.active.kind == "I" else JLSTZ_KICKS
        offsets = kicks.get((old_rot, new_rot), [(0, 0)])

        for idx, (dx, dy) in enumerate(offsets):
            if self._is_valid(self.active, rot=new_rot, x=self.active.x + dx, y=self.active.y + dy):
                self.active.rotation = new_rot
                self.active.x += dx
                self.active.y += dy
                self.last_action_rotate = True
                self.last_kick_used = idx > 0
                self._reset_lock_if_needed()
                self.events.append(EngineEvent(kind="rotate", sound="rotate"))
                return True
        return False

    def hold(self) -> bool:
        if self.active is None or self.hold_used or self.game_over or self.victory:
            return False
        current = self.active.kind
        if self.hold_kind is None:
            self.hold_kind = current
            self.spawn_next()
        else:
            swap = self.hold_kind
            self.hold_kind = current
            self.active = Piece(kind=swap, rotation=0, x=3, y=0)
            self.last_action_rotate = False
            self.last_kick_used = False
            self.lock_timer = 0.0
            self.lock_resets = 0
            self.gravity_timer = 0.0
            self.is_grounded = self._is_on_ground()
        self.hold_used = True
        self.events.append(EngineEvent(kind="hold", sound="hold"))
        return True

    def ghost_y(self) -> int:
        if self.active is None:
            return 0
        gy = self.active.y
        while self._is_valid(self.active, y=gy + 1):
            gy += 1
        return gy

    def hard_drop(self) -> int:
        if self.active is None or self.game_over or self.victory:
            return 0
        dist = 0
        while self._is_valid(self.active, y=self.active.y + 1):
            self.active.y += 1
            dist += 1
        self.score += dist * 2
        if dist > 0:
            self.last_action_rotate = False
        self.events.append(EngineEvent(kind="hard_drop", sound="hard_drop", shake=min(6.0, 2.0 + dist * 0.2)))
        self._lock_piece()
        return dist

    def activate_chrono(self) -> bool:
        if self.game_over or self.victory or self.chrono_active:
            return False
        if self.chrono_meter >= CHRONO_MIN_ACTIVATE:
            self.chrono_active = True
            self.events.append(
                EngineEvent(
                    kind="popup",
                    text="CHRONO SHIFT!",
                    sound="chrono_on",
                    color=(0, 232, 255),
                    shake=3.5,
                )
            )
            return True
        return False

    def _detect_tspin(self, piece: Piece) -> bool:
        if piece.kind != "T" or not self.last_action_rotate:
            return False
        cx, cy = piece.x + 1, piece.y + 1
        corners = [(cx - 1, cy - 1), (cx + 1, cy - 1), (cx - 1, cy + 1), (cx + 1, cy + 1)]
        occupied = 0
        for x, y in corners:
            if x < 0 or x >= BOARD_COLS or y >= TOTAL_ROWS or y >= 0 and self.board[y][x] is not None:
                occupied += 1
        return occupied >= 3

    def _lock_piece(self) -> None:
        if self.active is None:
            return
        piece = self.active
        is_tspin = self._detect_tspin(piece)

        for cx, cy in piece.cells():
            if 0 <= cy < TOTAL_ROWS and 0 <= cx < BOARD_COLS:
                self.board[cy][cx] = piece.kind

        cleared_rows = [r for r in range(TOTAL_ROWS) if all(self.board[r][c] is not None for c in range(BOARD_COLS))]
        num_cleared = len(cleared_rows)

        if cleared_rows:
            for r in sorted(cleared_rows):
                del self.board[r]
                self.board.insert(0, [None for _ in range(BOARD_COLS)])
            self.lines += num_cleared
            self.combo += 1
            self.max_combo = max(self.max_combo, self.combo)
        else:
            self.combo = -1

        self._apply_scoring(num_cleared, is_tspin, cleared_rows)

        # Level up check
        if self.mode == MODE_MARATHON:
            new_level = self.start_level + (self.lines // 10)
            if new_level > self.level:
                self.level = new_level
                self.events.append(
                    EngineEvent(
                        kind="popup",
                        text=f"LEVEL {self.level}!",
                        sound="level_up",
                        color=(255, 208, 72),
                        shake=4.0,
                    )
                )
        elif self.mode == MODE_SPRINT and self.lines >= SPRINT_TARGET_LINES:
            self.victory = True
            self.events.append(EngineEvent(kind="victory", text="SPRINT COMPLETE!", sound="tetris", color=(64, 245, 148)))
            return

        self.spawn_next()

    def _apply_scoring(self, num_cleared: int, is_tspin: bool, cleared_rows: list[int]) -> None:
        base = 0
        difficult = False
        label = ""
        sound = ""
        color = (238, 244, 255)
        shake = 0.0

        if is_tspin:
            self.tspins += 1
            base = TSPIN_SCORES.get(num_cleared, 400)
            difficult = num_cleared > 0
            names = {0: "T-SPIN", 1: "T-SPIN SINGLE", 2: "T-SPIN DOUBLE", 3: "T-SPIN TRIPLE"}
            label = names.get(num_cleared, "T-SPIN")
            sound = "tspin"
            color = (190, 88, 255)
            shake = 4.0 + num_cleared * 1.5
        elif num_cleared > 0:
            base = LINE_SCORES.get(num_cleared, 0)
            difficult = num_cleared == 4
            if num_cleared == 4:
                self.tetrises += 1
                label = "TETRIS!"
                sound = "tetris"
                color = (0, 232, 255)
                shake = 8.0
            else:
                names = {1: "SINGLE", 2: "DOUBLE", 3: "TRIPLE"}
                label = names[num_cleared]
                sound = f"clear_{num_cleared}"
                color = (64, 245, 148) if num_cleared == 3 else (238, 244, 255)
                shake = 2.0 + num_cleared

        if base > 0:
            mult = 1.0
            if difficult and self.b2b:
                mult *= 1.5
                label = f"B2B {label}"
            if self.chrono_active:
                mult *= CHRONO_SCORE_MULT
            pts = int(base * self.level * mult)
            if self.combo > 0:
                pts += 50 * self.combo * self.level
            self.score += pts

            # Charge Chrono Meter on line clears (unless currently active)
            if num_cleared > 0 and not self.chrono_active:
                charge = num_cleared * 12.0 + (10.0 if difficult else 0.0)
                self.chrono_meter = min(CHRONO_MAX, self.chrono_meter + charge)

            if num_cleared > 0:
                self.b2b = difficult

            visible_rows = [r - HIDDEN_ROWS for r in cleared_rows if r >= HIDDEN_ROWS]
            self.events.append(
                EngineEvent(
                    kind="line_clear" if num_cleared > 0 else "popup",
                    text=f"{label} +{pts}",
                    rows=visible_rows,
                    sound=sound,
                    shake=shake,
                    color=color,
                )
            )
            if self.combo >= 2:
                self.events.append(
                    EngineEvent(
                        kind="popup",
                        text=f"{self.combo}x COMBO",
                        color=(255, 208, 72),
                    )
                )

    def update(self, dt: float) -> None:
        if self.game_over or self.victory or self.active is None:
            return
        self.elapsed += dt

        # Update Chrono-Shift timer
        if self.chrono_active:
            self.chrono_meter -= CHRONO_DRAIN_PER_SEC * dt
            if self.chrono_meter <= 0:
                self.chrono_meter = 0.0
                self.chrono_active = False
                self.events.append(EngineEvent(kind="popup", text="CHRONO END", sound="chrono_off", color=(140, 156, 195)))

        # Gravity step
        interval = gravity_interval(self.level)
        if self.chrono_active:
            interval /= CHRONO_GRAVITY_FACTOR

        self.gravity_timer += dt
        while self.gravity_timer >= interval:
            self.gravity_timer -= interval
            if self._is_valid(self.active, y=self.active.y + 1):
                self.active.y += 1
                self.last_action_rotate = False
                self.is_grounded = self._is_on_ground()
            else:
                self.is_grounded = True
                break

        # Lock delay
        if self._is_on_ground():
            self.is_grounded = True
            self.lock_timer += dt
            if self.lock_timer >= LOCK_DELAY:
                self._lock_piece()
        else:
            self.is_grounded = False
            self.lock_timer = 0.0

    def pop_events(self) -> list[EngineEvent]:
        evts = self.events
        self.events = []
        return evts
