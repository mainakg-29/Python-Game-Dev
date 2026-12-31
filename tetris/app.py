"""Full Pygame UI, neon synthwave renderer, menus, and main loop for Chrono-Tetris."""

from __future__ import annotations

import math
import random
import sys
from dataclasses import dataclass

import pygame

from .audio import SoundManager
from .constants import (
    ACCENT_CYAN,
    ACCENT_GOLD,
    ACCENT_GREEN,
    ACCENT_MAGENTA,
    ACCENT_RED,
    ARR_INTERVAL,
    BG_BOTTOM,
    BG_TOP,
    BOARD_BG,
    BOARD_COLS,
    BOARD_PIXEL_HEIGHT,
    BOARD_PIXEL_WIDTH,
    BOARD_ROWS,
    BOARD_X,
    BOARD_Y,
    CELL_SIZE,
    CHRONO_MAX,
    CHRONO_MIN_ACTIVATE,
    DAS_DELAY,
    FPS,
    GRID_COLOR,
    HIDDEN_ROWS,
    MODE_MARATHON,
    MODE_SPRINT,
    PANEL_BG,
    PANEL_BORDER,
    PIECE_COLORS,
    PIECE_ORDER,
    SHAPES,
    SOFT_DROP_INTERVAL,
    SPRINT_TARGET_LINES,
    TEXT_MUTED,
    TEXT_PRIMARY,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from .engine import TetrisEngine
from .storage import DEFAULT_KEYS, DEFAULT_PAD, load_data, record_score, save_data


def _assign_binding(mapping: dict[str, int], action: str, new_value: int) -> None:
    """Assign new_value to action, swapping with any other action that already uses it."""
    old_value = mapping[action]
    for other, val in mapping.items():
        if other != action and val == new_value:
            mapping[other] = old_value
            break
    mapping[action] = new_value


def _pad_name(btn: int) -> str:
    return {0: "A", 1: "B", 2: "X", 3: "Y", 4: "LB", 5: "RB", 6: "BACK", 7: "START"}.get(btn, f"BTN {btn}")


@dataclass
class FloatingText:
    text: str
    x: float
    y: float
    color: tuple[int, int, int]
    life: float = 1.2
    max_life: float = 1.2


@dataclass
class LineFlash:
    row: int
    life: float = 0.28
    max_life: float = 0.28


@dataclass
class BgPiece:
    kind: str
    x: float
    y: float
    speed: float
    size: int
    alpha: int
    rot: int


def _fmt_time(seconds: float) -> str:
    mins = int(seconds) // 60
    secs = seconds - mins * 60
    return f"{mins:02d}:{secs:05.2f}"


class ChronoTetrisApp:
    def __init__(self, headless: bool = False) -> None:
        self.headless = headless
        pygame.init()
        pygame.display.set_caption("CHRONO-TETRIS")
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        self.clock = pygame.time.Clock()

        self.data = load_data()
        self.settings = self.data["settings"]
        self.controls: dict[str, int] = dict(DEFAULT_KEYS)
        self.controls.update(self.data.get("controls", {}))
        self.pad_controls: dict[str, int] = dict(DEFAULT_PAD)
        self.pad_controls.update(self.data.get("pad_controls", {}))
        self.controls_index = 0
        self.rebinding_action: str | None = None
        self.rebinding_pad_action: str | None = None
        self.sound = SoundManager(
            enabled=bool(self.settings.get("sound", True)),
            music_enabled=bool(self.settings.get("music", True)),
            sfx_volume=int(self.settings.get("sfx_volume", 80)),
            music_volume=int(self.settings.get("music_volume", 60)),
        )

        # Fonts (clean system fallbacks)
        self.font_title = self._load_font(56, bold=True)
        self.font_heading = self._load_font(28, bold=True)
        self.font_ui = self._load_font(20, bold=True)
        self.font_body = self._load_font(17, bold=False)
        self.font_small = self._load_font(14, bold=True)
        self.font_popup = self._load_font(22, bold=True)

        # Pre-rendered vertical gradient background
        self.bg_surface = self._make_gradient(WINDOW_WIDTH, WINDOW_HEIGHT, BG_TOP, BG_BOTTOM)
        self.bg_pieces = [
            BgPiece(
                kind=random.choice(PIECE_ORDER),
                x=random.uniform(20, WINDOW_WIDTH - 100),
                y=random.uniform(-WINDOW_HEIGHT, WINDOW_HEIGHT),
                speed=random.uniform(18, 52),
                size=random.choice([16, 20, 24]),
                alpha=random.randint(24, 52),
                rot=random.randint(0, 3),
            )
            for _ in range(14)
        ]

        # App state
        self.state = "menu"  # menu, playing, paused, gameover, controls, highscores, settings
        self.menu_index = 0
        self.pause_index = 0
        self.settings_index = 0
        self.gameover_index = 0
        self.active_mode = MODE_MARATHON
        self.new_best = False
        self.score_saved = False

        self.engine = TetrisEngine(mode=MODE_MARATHON, start_level=int(self.settings.get("start_level", 1)))
        self.popups: list[FloatingText] = []
        self.flashes: list[LineFlash] = []
        self.shake_timer = 0.0
        self.shake_mag = 0.0
        self.anim_time = 0.0

        # DAS/ARR input state
        self.left_held = False
        self.right_held = False
        self.down_held = False
        self.das_timer = 0.0
        self.arr_timer = 0.0
        self.soft_drop_timer = 0.0
        self.move_dir = 0  # -1, 0, +1

        self.running = True
        self._button_rects: list[tuple[pygame.Rect, int]] = []
        self._init_joysticks()

    def _init_joysticks(self) -> None:
        pygame.joystick.init()
        self.joysticks: list[pygame.joystick.Joystick] = [
            pygame.joystick.Joystick(i) for i in range(pygame.joystick.get_count())
        ]

    def _handle_joybutton(self, button: int) -> None:
        if self.state == "controls" and self.rebinding_pad_action is not None:
            _assign_binding(self.pad_controls, self.rebinding_pad_action, button)
            self.data["pad_controls"] = dict(self.pad_controls)
            save_data(self.data)
            self.rebinding_pad_action = None
            self.sound.play("menu_select")
            return
        if button == self.pad_controls["pause"] or button == 6:  # Start / Back
            if self.state == "playing":
                self.pause_index = 0
                self.state = "paused"
                self.sound.play("menu_select")
            elif self.state == "paused":
                self.state = "playing"
                self.sound.play("menu_select")
            else:
                self._handle_keydown(pygame.K_ESCAPE)
        elif self.state == "playing":
            if button == self.pad_controls["rotate_cw"]:
                self.engine.rotate(1)
            elif button == self.pad_controls["rotate_ccw"]:
                self.engine.rotate(-1)
            elif button == self.pad_controls["hard_drop"]:
                self.engine.hard_drop()
            elif button == self.pad_controls["hold"]:
                self.engine.hold()
            elif button == self.pad_controls["chrono"]:
                self.engine.activate_chrono()
            self._consume_engine_events()
        else:
            if button == 0:
                if self.state == "controls":
                    actions = ["left", "right", "down", "rotate_cw", "rotate_ccw", "hard_drop", "hold", "chrono", "pause"]
                    if 0 <= self.controls_index < len(actions) and actions[self.controls_index] in self.pad_controls:
                        self.rebinding_action = None
                        self.rebinding_pad_action = actions[self.controls_index]
                        self.sound.play("menu_move")
                        return
                self._handle_keydown(pygame.K_RETURN)
            elif button == 1:
                self._handle_keydown(pygame.K_ESCAPE)

    def _handle_joyhat(self, value: tuple[int, int]) -> None:
        hx, hy = value
        if self.state == "playing":
            if hx < 0:
                self.left_held = True
                self.move_dir = -1
                self.das_timer = 0.0
                self.arr_timer = 0.0
                self.engine.move(-1, 0)
            elif hx > 0:
                self.right_held = True
                self.move_dir = 1
                self.das_timer = 0.0
                self.arr_timer = 0.0
                self.engine.move(1, 0)
            else:
                self.left_held = self.right_held = False
                self.move_dir = 0
                self.das_timer = 0.0
            if hy > 0:
                self.engine.rotate(1)
            elif hy < 0:
                self.down_held = True
                self.soft_drop_timer = 0.0
                self.engine.soft_drop()
            else:
                self.down_held = False
            self._consume_engine_events()
        else:
            if hx < 0:
                self._handle_keydown(pygame.K_LEFT)
            elif hx > 0:
                self._handle_keydown(pygame.K_RIGHT)
            if hy > 0:
                self._handle_keydown(pygame.K_UP)
            elif hy < 0:
                self._handle_keydown(pygame.K_DOWN)

    def _load_font(self, size: int, bold: bool = False) -> pygame.font.Font:
        for name in ("consolas", "segoeui", "bahnschrift", "arial", "dejavusans"):
            path = pygame.font.match_font(name, bold=bold)
            if path:
                return pygame.font.Font(path, size)
        return pygame.font.Font(None, size)

    def _make_gradient(
        self,
        w: int,
        h: int,
        top: tuple[int, int, int],
        bottom: tuple[int, int, int],
    ) -> pygame.Surface:
        surf = pygame.Surface((w, h))
        for y in range(h):
            t = y / max(1, h - 1)
            r = int(top[0] + (bottom[0] - top[0]) * t)
            g = int(top[1] + (bottom[1] - top[1]) * t)
            b = int(top[2] + (bottom[2] - top[2]) * t)
            pygame.draw.line(surf, (r, g, b), (0, y), (w, y))
        return surf

    def _menu_items(self) -> list[str]:
        lvl = int(self.settings.get("start_level", 1))
        return [
            "PLAY MARATHON",
            "PLAY SPRINT (40L)",
            f"START LEVEL:  <  {lvl}  >",
            "CONTROLS",
            "HIGH SCORES",
            "SETTINGS",
            "QUIT",
        ]

    def _start_game(self, mode: str) -> None:
        self.active_mode = mode
        start_level = int(self.settings.get("start_level", 1))
        self.engine = TetrisEngine(mode=mode, start_level=start_level)
        self.popups.clear()
        self.flashes.clear()
        self.shake_timer = 0.0
        self.new_best = False
        self.score_saved = False
        self.left_held = self.right_held = self.down_held = False
        self.move_dir = 0
        self.state = "playing"
        self.sound.play("menu_select")

    def _consume_engine_events(self) -> None:
        for evt in self.engine.pop_events():
            if evt.sound:
                self.sound.play(evt.sound)
            if evt.shake > 0 and self.settings.get("shake", True):
                self.shake_mag = max(self.shake_mag, evt.shake)
                self.shake_timer = 0.16
            if evt.kind == "line_clear":
                for row in evt.rows:
                    self.flashes.append(LineFlash(row=row))
                if evt.text:
                    self.popups.append(
                        FloatingText(
                            text=evt.text,
                            x=BOARD_X + BOARD_PIXEL_WIDTH / 2,
                            y=BOARD_Y + BOARD_PIXEL_HEIGHT * 0.42,
                            color=evt.color,
                        )
                    )
            elif evt.kind == "popup" and evt.text:
                offset_y = len(self.popups) * 26
                self.popups.append(
                    FloatingText(
                        text=evt.text,
                        x=BOARD_X + BOARD_PIXEL_WIDTH / 2,
                        y=BOARD_Y + BOARD_PIXEL_HEIGHT * 0.34 - offset_y,
                        color=evt.color,
                    )
                )
            elif evt.kind in ("game_over", "victory"):
                if not self.score_saved:
                    self.new_best = record_score(
                        self.data,
                        self.active_mode,
                        self.engine.score,
                        self.engine.level,
                        self.engine.lines,
                        self.engine.elapsed,
                    )
                    save_data(self.data)
                    self.score_saved = True
                self.gameover_index = 0
                self.state = "gameover"

    def _update_bg(self, dt: float) -> None:
        for p in self.bg_pieces:
            p.y += p.speed * dt
            if p.y > WINDOW_HEIGHT + 80:
                p.y = -100
                p.x = random.uniform(20, WINDOW_WIDTH - 100)
                p.kind = random.choice(PIECE_ORDER)
                p.rot = random.randint(0, 3)

    def _handle_das(self, dt: float) -> None:
        if self.move_dir == 0:
            self.das_timer = 0.0
            self.arr_timer = 0.0
        else:
            self.das_timer += dt
            if self.das_timer >= DAS_DELAY:
                self.arr_timer += dt
                while self.arr_timer >= ARR_INTERVAL:
                    self.arr_timer -= ARR_INTERVAL
                    self.engine.move(self.move_dir, 0)

        if self.down_held:
            self.soft_drop_timer += dt
            while self.soft_drop_timer >= SOFT_DROP_INTERVAL:
                self.soft_drop_timer -= SOFT_DROP_INTERVAL
                self.engine.soft_drop()
        else:
            self.soft_drop_timer = 0.0

    def _update(self, dt: float) -> None:
        self.anim_time += dt
        self._update_bg(dt)

        if self.state == "playing":
            self._handle_das(dt)
            self.engine.update(dt)
            self._consume_engine_events()

        # Update transient FX
        self.popups = [p for p in self.popups if p.life > dt]
        for p in self.popups:
            p.life -= dt
            p.y -= 36 * dt

        self.flashes = [f for f in self.flashes if f.life > dt]
        for f in self.flashes:
            f.life -= dt

        if self.shake_timer > 0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            if self.shake_timer == 0:
                self.shake_mag = 0.0

    def _step_start_level(self, delta: int) -> None:
        lvl = int(self.settings.get("start_level", 1))
        new_lvl = ((lvl - 1 + delta) % 10) + 1
        self.settings["start_level"] = new_lvl
        save_data(self.data)
        self.sound.play("menu_move")

    def _activate_menu_item(self, idx: int, delta: int = 1) -> None:
        if idx == 0:
            self._start_game(MODE_MARATHON)
        elif idx == 1:
            self._start_game(MODE_SPRINT)
        elif idx == 2:
            self._step_start_level(delta)
        elif idx == 3:
            self.state = "controls"
            self.sound.play("menu_select")
        elif idx == 4:
            self.state = "highscores"
            self.sound.play("menu_select")
        elif idx == 5:
            self.settings_index = 0
            self.state = "settings"
            self.sound.play("menu_select")
        elif idx == 6:
            self.running = False

    def _step_volume(self, key: str, delta: int) -> None:
        cur = int(self.settings.get(key, 80 if key == "sfx_volume" else 60))
        new_val = max(0, min(100, cur + delta * 10))
        self.settings[key] = new_val
        if key == "sfx_volume":
            self.sound.set_sfx_volume(new_val)
        else:
            self.sound.set_music_volume(new_val)
        save_data(self.data)
        self.sound.play("menu_move")

    def _toggle_setting(self, idx: int, delta: int = 1) -> None:
        if idx == 0:
            self.settings["sound"] = not bool(self.settings.get("sound", True))
            self.sound.set_enabled(bool(self.settings["sound"]))
            save_data(self.data)
            self.sound.play("menu_move")
        elif idx == 1:
            self._step_volume("sfx_volume", delta)
        elif idx == 2:
            self.settings["music"] = not bool(self.settings.get("music", True))
            self.sound.set_music_enabled(bool(self.settings["music"]))
            save_data(self.data)
            self.sound.play("menu_move")
        elif idx == 3:
            self._step_volume("music_volume", delta)
        elif idx in (4, 5, 6):
            k = {4: "ghost", 5: "grid", 6: "shake"}[idx]
            self.settings[k] = not bool(self.settings.get(k, True))
            save_data(self.data)
            self.sound.play("menu_move")
        else:
            self.state = "menu"
            self.sound.play("menu_select")

    def _handle_keydown(self, key: int) -> None:
        if self.state == "menu":
            n = len(self._menu_items())
            if key in (pygame.K_UP, pygame.K_w):
                self.menu_index = (self.menu_index - 1) % n
                self.sound.play("menu_move")
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.menu_index = (self.menu_index + 1) % n
                self.sound.play("menu_move")
            elif key in (pygame.K_LEFT, pygame.K_a) and self.menu_index == 2:
                lvl = int(self.settings.get("start_level", 1))
                self.settings["start_level"] = 10 if lvl <= 1 else lvl - 1
                save_data(self.data)
                self.sound.play("menu_move")
            elif key in (pygame.K_RIGHT, pygame.K_d) and self.menu_index == 2:
                lvl = int(self.settings.get("start_level", 1))
                self.settings["start_level"] = 1 if lvl >= 10 else lvl + 1
                save_data(self.data)
                self.sound.play("menu_move")
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                self._activate_menu_item(self.menu_index)
            elif key == pygame.K_ESCAPE:
                self.running = False

        elif self.state == "controls":
            actions = ["left", "right", "down", "rotate_cw", "rotate_ccw", "hard_drop", "hold", "chrono", "pause"]
            if self.rebinding_action is not None:
                if key != pygame.K_ESCAPE:
                    _assign_binding(self.controls, self.rebinding_action, key)
                    self.data["controls"] = dict(self.controls)
                    save_data(self.data)
                    self.sound.play("menu_select")
                self.rebinding_action = None
                return
            n = len(actions) + 2
            if key in (pygame.K_UP, pygame.K_w):
                self.controls_index = (self.controls_index - 1) % n
                self.sound.play("menu_move")
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.controls_index = (self.controls_index + 1) % n
                self.sound.play("menu_move")
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                self._activate_controls_item(self.controls_index)
            elif key == pygame.K_ESCAPE:
                self.state = "menu"
                self.sound.play("menu_select")
        elif self.state == "highscores":
            if key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
                self.state = "menu"
                self.sound.play("menu_select")

        elif self.state == "settings":
            n = 8
            if key in (pygame.K_UP, pygame.K_w):
                self.settings_index = (self.settings_index - 1) % n
                self.sound.play("menu_move")
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.settings_index = (self.settings_index + 1) % n
                self.sound.play("menu_move")
            elif key in (pygame.K_LEFT, pygame.K_a):
                self._toggle_setting(self.settings_index, delta=-1)
            elif key in (pygame.K_RIGHT, pygame.K_d, pygame.K_RETURN, pygame.K_SPACE):
                self._toggle_setting(self.settings_index, delta=1)
            elif key == pygame.K_ESCAPE:
                self.state = "menu"
                self.sound.play("menu_select")

        elif self.state == "playing":
            if key == self.controls["left"]:
                self.left_held = True
                self.move_dir = -1
                self.das_timer = 0.0
                self.arr_timer = 0.0
                self.engine.move(-1, 0)
            elif key == self.controls["right"]:
                self.right_held = True
                self.move_dir = 1
                self.das_timer = 0.0
                self.arr_timer = 0.0
                self.engine.move(1, 0)
            elif key == self.controls["down"]:
                self.down_held = True
                self.soft_drop_timer = 0.0
                self.engine.soft_drop()
            elif key == self.controls["rotate_cw"]:
                self.engine.rotate(1)
            elif key == self.controls["rotate_ccw"]:
                self.engine.rotate(-1)
            elif key == self.controls["hard_drop"]:
                self.engine.hard_drop()
            elif key == self.controls["hold"]:
                self.engine.hold()
            elif key == self.controls["chrono"]:
                self.engine.activate_chrono()
            elif key in (self.controls["pause"], pygame.K_ESCAPE):
                self.pause_index = 0
                self.state = "paused"
                self.sound.play("menu_select")
            self._consume_engine_events()

        elif self.state == "paused":
            if key in (pygame.K_UP, pygame.K_w):
                self.pause_index = (self.pause_index - 1) % 3
                self.sound.play("menu_move")
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.pause_index = (self.pause_index + 1) % 3
                self.sound.play("menu_move")
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.pause_index == 0:
                    self.state = "playing"
                    self.sound.play("menu_select")
                elif self.pause_index == 1:
                    self._start_game(self.active_mode)
                else:
                    self.state = "menu"
                    self.sound.play("menu_select")
            elif key in (pygame.K_p, pygame.K_ESCAPE):
                self.state = "playing"
                self.sound.play("menu_select")

        elif self.state == "gameover":
            if key in (pygame.K_UP, pygame.K_w, pygame.K_LEFT, pygame.K_a):
                self.gameover_index = (self.gameover_index - 1) % 2
                self.sound.play("menu_move")
            elif key in (pygame.K_DOWN, pygame.K_s, pygame.K_RIGHT, pygame.K_d):
                self.gameover_index = (self.gameover_index + 1) % 2
                self.sound.play("menu_move")
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.gameover_index == 0:
                    self._start_game(self.active_mode)
                else:
                    self.state = "menu"
                    self.sound.play("menu_select")
            elif key == pygame.K_ESCAPE:
                self.state = "menu"
                self.sound.play("menu_select")

    def _handle_keyup(self, key: int) -> None:
        if key in (pygame.K_LEFT, pygame.K_a):
            self.left_held = False
            self.move_dir = 1 if self.right_held else 0
            self.das_timer = 0.0
        elif key in (pygame.K_RIGHT, pygame.K_d):
            self.right_held = False
            self.move_dir = -1 if self.left_held else 0
            self.das_timer = 0.0
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.down_held = False

    def _handle_mouse_click(self, pos: tuple[int, int], button: int = 1) -> None:
        for rect, idx in self._button_rects:
            if rect.collidepoint(pos):
                if self.state == "menu":
                    if idx == 2:
                        if button == 3 or pos[0] < rect.centerx:
                            self._step_start_level(-1)
                        else:
                            self._step_start_level(1)
                    else:
                        self._activate_menu_item(idx)
                elif self.state == "settings":
                    delta = -1 if (idx in (1, 3) and (button == 3 or pos[0] < rect.centerx)) else 1
                    self._toggle_setting(idx, delta=delta)
                elif self.state == "paused":
                    if idx == 0:
                        self.state = "playing"
                    elif idx == 1:
                        self._start_game(self.active_mode)
                    else:
                        self.state = "menu"
                    self.sound.play("menu_select")
                elif self.state == "gameover":
                    if idx == 0:
                        self._start_game(self.active_mode)
                    else:
                        self.state = "menu"
                    self.sound.play("menu_select")
                elif self.state == "controls":
                    actions = ["left", "right", "down", "rotate_cw", "rotate_ccw", "hard_drop", "hold", "chrono", "pause"]
                    if 0 <= idx < len(actions) and actions[idx] in self.pad_controls and pos[0] >= WINDOW_WIDTH // 2 + 100:
                        self.rebinding_action = None
                        self.rebinding_pad_action = actions[idx]
                        self.sound.play("menu_move")
                    else:
                        self._activate_controls_item(idx)
                elif self.state == "highscores":
                    self.state = "menu"
                    self.sound.play("menu_select")
                break

    def _draw_block(
        self,
        surf: pygame.Surface,
        x: int,
        y: int,
        size: int,
        color: tuple[int, int, int],
        ghost: bool = False,
    ) -> None:
        rect = pygame.Rect(x + 1, y + 1, size - 2, size - 2)
        if ghost:
            pygame.draw.rect(surf, color, rect, width=2, border_radius=4)
            return
        pygame.draw.rect(surf, color, rect, border_radius=4)
        # Bevel highlight
        hi = tuple(min(255, c + 65) for c in color)
        lo = tuple(max(0, c - 70) for c in color)
        pygame.draw.line(surf, hi, (rect.left + 2, rect.top + 2), (rect.right - 3, rect.top + 2), 2)
        pygame.draw.line(surf, hi, (rect.left + 2, rect.top + 2), (rect.left + 2, rect.bottom - 3), 2)
        pygame.draw.line(surf, lo, (rect.left + 2, rect.bottom - 2), (rect.right - 2, rect.bottom - 2), 2)
        pygame.draw.line(surf, lo, (rect.right - 2, rect.top + 2), (rect.right - 2, rect.bottom - 2), 2)
        # Inner core sheen
        inner = rect.inflate(-10, -10)
        if inner.width > 2 and inner.height > 2:
            sheen = tuple(min(255, c + 30) for c in color)
            pygame.draw.rect(surf, sheen, inner, border_radius=2)

    def _draw_panel(self, surf: pygame.Surface, rect: pygame.Rect, border_color: tuple[int, int, int] = PANEL_BORDER) -> None:
        panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        panel.fill(PANEL_BG)
        surf.blit(panel, rect.topleft)
        pygame.draw.rect(surf, border_color, rect, width=2, border_radius=10)

    def _draw_mini_piece(self, surf: pygame.Surface, kind: str, cx: int, cy: int, cell: int = 20) -> None:
        cells = SHAPES[kind][0]
        min_x = min(x for x, _ in cells)
        max_x = max(x for x, _ in cells)
        min_y = min(y for _, y in cells)
        max_y = max(y for _, y in cells)
        pw = (max_x - min_x + 1) * cell
        ph = (max_y - min_y + 1) * cell
        ox = cx - pw // 2
        oy = cy - ph // 2
        color = PIECE_COLORS[kind]
        for x, y in cells:
            self._draw_block(surf, ox + (x - min_x) * cell, oy + (y - min_y) * cell, cell, color)

    def _draw_bg(self) -> None:
        self.screen.blit(self.bg_surface, (0, 0))
        # Subtle horizon grid lines
        for x in range(0, WINDOW_WIDTH, 64):
            pygame.draw.line(self.screen, (18, 22, 42), (x, 0), (x, WINDOW_HEIGHT), 1)
        for y in range(0, WINDOW_HEIGHT, 64):
            pygame.draw.line(self.screen, (18, 22, 42), (0, y), (WINDOW_WIDTH, y), 1)
        # Floating decorative tetrominoes
        for p in self.bg_pieces:
            color = PIECE_COLORS[p.kind]
            s = pygame.Surface((p.size * 4, p.size * 4), pygame.SRCALPHA)
            for cx, cy in SHAPES[p.kind][p.rot]:
                r = pygame.Rect(cx * p.size + 1, cy * p.size + 1, p.size - 2, p.size - 2)
                pygame.draw.rect(s, (*color, p.alpha), r, border_radius=3)
            self.screen.blit(s, (int(p.x), int(p.y)))

    def _draw_board(self, ox: int, oy: int) -> None:
        bx = BOARD_X + ox
        by = BOARD_Y + oy

        # Chrono-Shift pulsing glow border
        border_col = ACCENT_CYAN if self.engine.chrono_active else PANEL_BORDER
        if self.engine.chrono_active:
            pulse = int(120 + 80 * math.sin(self.anim_time * 8.0))
            glow = pygame.Rect(bx - 6, by - 6, BOARD_PIXEL_WIDTH + 12, BOARD_PIXEL_HEIGHT + 12)
            pygame.draw.rect(self.screen, (0, pulse, 255), glow, width=3, border_radius=12)

        board_rect = pygame.Rect(bx, by, BOARD_PIXEL_WIDTH, BOARD_PIXEL_HEIGHT)
        pygame.draw.rect(self.screen, BOARD_BG, board_rect, border_radius=4)

        if self.settings.get("grid", True):
            for c in range(1, BOARD_COLS):
                pygame.draw.line(self.screen, GRID_COLOR, (bx + c * CELL_SIZE, by), (bx + c * CELL_SIZE, by + BOARD_PIXEL_HEIGHT))
            for r in range(1, BOARD_ROWS):
                pygame.draw.line(self.screen, GRID_COLOR, (bx, by + r * CELL_SIZE), (bx + BOARD_PIXEL_WIDTH, by + r * CELL_SIZE))

        # Placed blocks
        for r in range(HIDDEN_ROWS, HIDDEN_ROWS + BOARD_ROWS):
            for c in range(BOARD_COLS):
                kind = self.engine.board[r][c]
                if kind is not None:
                    self._draw_block(
                        self.screen,
                        bx + c * CELL_SIZE,
                        by + (r - HIDDEN_ROWS) * CELL_SIZE,
                        CELL_SIZE,
                        PIECE_COLORS[kind],
                    )

        # Ghost piece
        if self.engine.active is not None and self.settings.get("ghost", True):
            gy = self.engine.ghost_y()
            color = PIECE_COLORS[self.engine.active.kind]
            for cx, cy in self.engine.active.cells(y=gy):
                if cy >= HIDDEN_ROWS:
                    self._draw_block(
                        self.screen,
                        bx + cx * CELL_SIZE,
                        by + (cy - HIDDEN_ROWS) * CELL_SIZE,
                        CELL_SIZE,
                        color,
                        ghost=True,
                    )

        # Active piece
        if self.engine.active is not None:
            color = PIECE_COLORS[self.engine.active.kind]
            for cx, cy in self.engine.active.cells():
                if cy >= HIDDEN_ROWS:
                    self._draw_block(
                        self.screen,
                        bx + cx * CELL_SIZE,
                        by + (cy - HIDDEN_ROWS) * CELL_SIZE,
                        CELL_SIZE,
                        color,
                    )

        # Line clear flash overlay
        for f in self.flashes:
            alpha = int(255 * (f.life / f.max_life))
            flash_surf = pygame.Surface((BOARD_PIXEL_WIDTH, CELL_SIZE), pygame.SRCALPHA)
            flash_surf.fill((255, 255, 255, alpha))
            self.screen.blit(flash_surf, (bx, by + f.row * CELL_SIZE))

        pygame.draw.rect(self.screen, border_col, board_rect, width=3, border_radius=4)

    def _draw_hud(self) -> None:
        # Left column: HOLD + STATS + CHRONO
        left_x = 64
        hold_rect = pygame.Rect(left_x, BOARD_Y, 200, 128)
        self._draw_panel(self.screen, hold_rect)
        self.screen.blit(self.font_small.render("HOLD  [C]", True, TEXT_MUTED), (hold_rect.x + 16, hold_rect.y + 12))
        if self.engine.hold_kind is not None:
            self._draw_mini_piece(self.screen, self.engine.hold_kind, hold_rect.centerx, hold_rect.centery + 12, cell=22)

        stats_rect = pygame.Rect(left_x, BOARD_Y + 148, 200, 260)
        self._draw_panel(self.screen, stats_rect)
        sy = stats_rect.y + 18
        mode_label = "MARATHON" if self.active_mode == MODE_MARATHON else "SPRINT 40L"
        self.screen.blit(self.font_small.render(mode_label, True, ACCENT_MAGENTA), (stats_rect.x + 16, sy))
        sy += 28
        for label, value, col in [
            ("SCORE", f"{self.engine.score:,}", TEXT_PRIMARY),
            ("LEVEL", str(self.engine.level), ACCENT_GOLD),
            (
                "LINES",
                f"{self.engine.lines}/{SPRINT_TARGET_LINES}" if self.active_mode == MODE_SPRINT else str(self.engine.lines),
                ACCENT_GREEN,
            ),
            ("TIME", _fmt_time(self.engine.elapsed), TEXT_PRIMARY),
        ]:
            self.screen.blit(self.font_small.render(label, True, TEXT_MUTED), (stats_rect.x + 16, sy))
            self.screen.blit(self.font_ui.render(value, True, col), (stats_rect.x + 16, sy + 18))
            sy += 52

        # Chrono-Shift meter
        chrono_rect = pygame.Rect(left_x, BOARD_Y + 428, 200, 118)
        ready = self.engine.chrono_meter >= CHRONO_MIN_ACTIVATE
        c_border = ACCENT_CYAN if (ready or self.engine.chrono_active) else PANEL_BORDER
        self._draw_panel(self.screen, chrono_rect, border_color=c_border)
        status = "ACTIVE!" if self.engine.chrono_active else ("READY [E]" if ready else "CHARGING")
        s_col = ACCENT_CYAN if (ready or self.engine.chrono_active) else TEXT_MUTED
        self.screen.blit(self.font_small.render("CHRONO-SHIFT", True, TEXT_PRIMARY), (chrono_rect.x + 16, chrono_rect.y + 14))
        self.screen.blit(self.font_small.render(status, True, s_col), (chrono_rect.x + 16, chrono_rect.y + 38))
        bar_bg = pygame.Rect(chrono_rect.x + 16, chrono_rect.y + 68, chrono_rect.width - 32, 22)
        pygame.draw.rect(self.screen, (24, 30, 52), bar_bg, border_radius=6)
        fill_w = int(bar_bg.width * max(0.0, min(1.0, self.engine.chrono_meter / CHRONO_MAX)))
        if fill_w > 0:
            fill_col = ACCENT_CYAN if not self.engine.chrono_active else ACCENT_MAGENTA
            pygame.draw.rect(self.screen, fill_col, pygame.Rect(bar_bg.x, bar_bg.y, fill_w, bar_bg.height), border_radius=6)
        # 50% threshold tick
        mid_x = bar_bg.x + bar_bg.width // 2
        pygame.draw.line(self.screen, TEXT_PRIMARY, (mid_x, bar_bg.y - 2), (mid_x, bar_bg.bottom + 2), 2)

        # Right column: NEXT queue + mini key hints
        right_x = BOARD_X + BOARD_PIXEL_WIDTH + 56
        next_rect = pygame.Rect(right_x, BOARD_Y, 200, 444)
        self._draw_panel(self.screen, next_rect)
        self.screen.blit(self.font_small.render("NEXT", True, TEXT_MUTED), (next_rect.x + 16, next_rect.y + 12))
        for i, kind in enumerate(self.engine.queue[:5]):
            self._draw_mini_piece(self.screen, kind, next_rect.centerx, next_rect.y + 72 + i * 78, cell=20)

        hint_rect = pygame.Rect(right_x, BOARD_Y + 462, 200, 84)
        self._draw_panel(self.screen, hint_rect)
        for i, line in enumerate(["P / ESC : Pause", "SPACE   : Hard Drop", "E       : Chrono-Shift"]):
            self.screen.blit(self.font_small.render(line, True, TEXT_MUTED), (hint_rect.x + 14, hint_rect.y + 12 + i * 22))

        # Top title bar
        title_surf = self.font_heading.render("CHRONO-TETRIS", True, ACCENT_CYAN)
        self.screen.blit(title_surf, (BOARD_X + (BOARD_PIXEL_WIDTH - title_surf.get_width()) // 2, 20))

        # Floating popups
        for p in self.popups:
            surf = self.font_popup.render(p.text, True, p.color)
            alpha = int(255 * max(0.0, min(1.0, p.life / p.max_life)))
            surf.set_alpha(alpha)
            self.screen.blit(surf, (int(p.x - surf.get_width() // 2), int(p.y)))

    def _draw_button(self, label: str, rect: pygame.Rect, selected: bool, idx: int) -> None:
        self._button_rects.append((rect, idx))
        mouse_hover = rect.collidepoint(pygame.mouse.get_pos())
        active = selected or mouse_hover
        bg = (28, 42, 82, 240) if active else (16, 22, 44, 210)
        border = ACCENT_CYAN if active else PANEL_BORDER
        panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        panel.fill(bg)
        self.screen.blit(panel, rect.topleft)
        pygame.draw.rect(self.screen, border, rect, width=2, border_radius=8)
        col = ACCENT_CYAN if active else TEXT_PRIMARY
        surf = self.font_ui.render(label, True, col)
        self.screen.blit(surf, (rect.centerx - surf.get_width() // 2, rect.centery - surf.get_height() // 2))

    def _draw_menu(self) -> None:
        # Title glow
        title = self.font_title.render("CHRONO-TETRIS", True, ACCENT_CYAN)
        shadow = self.font_title.render("CHRONO-TETRIS", True, ACCENT_MAGENTA)
        tx = WINDOW_WIDTH // 2 - title.get_width() // 2
        self.screen.blit(shadow, (tx + 3, 93))
        self.screen.blit(title, (tx, 90))

        sub = self.font_body.render("SRS  •  MARATHON  •  SPRINT 40L  •  TIME DILATION", True, TEXT_MUTED)
        self.screen.blit(sub, (WINDOW_WIDTH // 2 - sub.get_width() // 2, 162))

        items = self._menu_items()
        bw, bh = 320, 48
        bx = WINDOW_WIDTH // 2 - bw // 2
        start_y = 228
        for i, label in enumerate(items):
            rect = pygame.Rect(bx, start_y + i * 62, bw, bh)
            self._draw_button(label, rect, i == self.menu_index, i)

        foot = self.font_small.render("Arrow Keys / Mouse to Navigate   •   Enter to Select", True, TEXT_MUTED)
        self.screen.blit(foot, (WINDOW_WIDTH // 2 - foot.get_width() // 2, WINDOW_HEIGHT - 44))

    def _activate_controls_item(self, idx: int) -> None:
        actions = ["left", "right", "down", "rotate_cw", "rotate_ccw", "hard_drop", "hold", "chrono", "pause"]
        if 0 <= idx < len(actions):
            self.rebinding_pad_action = None
            self.rebinding_action = actions[idx]
            self.sound.play("menu_move")
        elif idx == len(actions):
            self.controls = dict(DEFAULT_KEYS)
            self.pad_controls = dict(DEFAULT_PAD)
            self.data["controls"] = dict(self.controls)
            self.data["pad_controls"] = dict(self.pad_controls)
            save_data(self.data)
            self.sound.play("menu_select")
        else:
            self.rebinding_action = None
            self.rebinding_pad_action = None
            self.state = "menu"
            self.sound.play("menu_select")

    def _draw_controls(self) -> None:
        card = pygame.Rect(WINDOW_WIDTH // 2 - 370, 42, 740, 676)
        self._draw_panel(self.screen, card, border_color=ACCENT_CYAN)
        head = self.font_heading.render("CONTROLS", True, ACCENT_CYAN)
        self.screen.blit(head, (card.centerx - head.get_width() // 2, card.y + 20))
        hint = "Press any key to bind (ESC cancels)" if self.rebinding_action else "Click an action or press ENTER to rebind"
        hsurf = self.font_small.render(hint, True, ACCENT_GOLD if self.rebinding_action else TEXT_MUTED)
        self.screen.blit(hsurf, (card.centerx - hsurf.get_width() // 2, card.y + 54))

        self.screen.blit(self.font_small.render("ACTION", True, TEXT_MUTED), (card.x + 44, card.y + 84))
        self.screen.blit(self.font_small.render("KEYBOARD", True, TEXT_MUTED), (card.x + 260, card.y + 84))
        self.screen.blit(self.font_small.render("CONTROLLER", True, TEXT_MUTED), (card.x + 480, card.y + 84))

        bindings = [
            ("left", "Move Left", "D-Pad Left"),
            ("right", "Move Right", "D-Pad Right"),
            ("down", "Soft Drop", "D-Pad Down"),
            ("rotate_cw", "Rotate CW", ""),
            ("rotate_ccw", "Rotate CCW", ""),
            ("hard_drop", "Hard Drop", ""),
            ("hold", "Hold Piece", ""),
            ("chrono", "Chrono-Shift (50%+)", ""),
            ("pause", "Pause / Back", ""),
        ]
        y = card.y + 110
        for i, (action, desc, fixed_pad) in enumerate(bindings):
            key_name = "PRESS KEY..." if self.rebinding_action == action else pygame.key.name(self.controls[action]).upper()
            if fixed_pad:
                pad_name = fixed_pad
            else:
                pad_name = "PRESS BTN..." if self.rebinding_pad_action == action else _pad_name(self.pad_controls[action])
            btn_rect = pygame.Rect(card.x + 36, y, card.width - 72, 42)
            self._button_rects.append((btn_rect, i))
            is_rebind = self.rebinding_action == action or self.rebinding_pad_action == action
            active = (i == self.controls_index) or btn_rect.collidepoint(pygame.mouse.get_pos()) or is_rebind
            bg = (28, 42, 82, 230) if active else (16, 22, 44, 180)
            bcol = ACCENT_GOLD if is_rebind else (ACCENT_CYAN if active else PANEL_BORDER)
            p = pygame.Surface((btn_rect.width, btn_rect.height), pygame.SRCALPHA)
            p.fill(bg)
            self.screen.blit(p, btn_rect.topleft)
            pygame.draw.rect(self.screen, bcol, btn_rect, width=2, border_radius=6)
            self.screen.blit(self.font_body.render(desc, True, TEXT_PRIMARY), (btn_rect.x + 14, btn_rect.y + 11))
            self.screen.blit(self.font_ui.render(key_name, True, ACCENT_GOLD), (card.x + 260, btn_rect.y + 9))
            self.screen.blit(self.font_ui.render(pad_name, True, ACCENT_GREEN), (card.x + 480, btn_rect.y + 9))
            y += 50

        self._draw_button("RESET DEFAULTS", pygame.Rect(card.centerx - 245, card.bottom - 70, 230, 44), self.controls_index == len(bindings), len(bindings))
        self._draw_button("BACK TO MENU", pygame.Rect(card.centerx + 15, card.bottom - 70, 230, 44), self.controls_index == len(bindings) + 1, len(bindings) + 1)

    def _draw_highscores(self) -> None:
        card = pygame.Rect(WINDOW_WIDTH // 2 - 340, 90, 680, 560)
        self._draw_panel(self.screen, card, border_color=ACCENT_GOLD)
        head = self.font_heading.render("HIGH SCORES", True, ACCENT_GOLD)
        self.screen.blit(head, (card.centerx - head.get_width() // 2, card.y + 28))

        # Marathon column
        self.screen.blit(self.font_ui.render("MARATHON", True, ACCENT_CYAN), (card.x + 60, card.y + 84))
        m_scores = self.data.get("high_scores", {}).get("marathon", [])
        if not m_scores:
            self.screen.blit(self.font_body.render("No records yet", True, TEXT_MUTED), (card.x + 60, card.y + 124))
        for i, entry in enumerate(m_scores[:8]):
            txt = f"{i + 1}. {entry['score']:,}  (L{entry['level']}, {entry['lines']}L)"
            self.screen.blit(self.font_body.render(txt, True, TEXT_PRIMARY), (card.x + 60, card.y + 124 + i * 38))

        # Sprint column
        self.screen.blit(self.font_ui.render("SPRINT 40L", True, ACCENT_GREEN), (card.x + 370, card.y + 84))
        s_scores = self.data.get("high_scores", {}).get("sprint", [])
        if not s_scores:
            self.screen.blit(self.font_body.render("No records yet", True, TEXT_MUTED), (card.x + 370, card.y + 124))
        for i, entry in enumerate(s_scores[:8]):
            txt = f"{i + 1}. {_fmt_time(entry['time'])}  ({entry['score']:,})"
            self.screen.blit(self.font_body.render(txt, True, TEXT_PRIMARY), (card.x + 370, card.y + 124 + i * 38))

        back_rect = pygame.Rect(card.centerx - 120, card.bottom - 76, 240, 46)
        self._draw_button("BACK TO MENU", back_rect, True, 0)

    def _draw_settings(self) -> None:
        card = pygame.Rect(WINDOW_WIDTH // 2 - 250, 74, 500, 616)
        self._draw_panel(self.screen, card, border_color=ACCENT_MAGENTA)
        head = self.font_heading.render("SETTINGS", True, ACCENT_MAGENTA)
        self.screen.blit(head, (card.centerx - head.get_width() // 2, card.y + 24))

        sfx_vol = int(self.settings.get("sfx_volume", 80))
        mus_vol = int(self.settings.get("music_volume", 60))
        labels = [
            f"SOUND FX: {'ON' if self.settings.get('sound', True) else 'OFF'}",
            f"SFX VOLUME:  <  {sfx_vol}%  >",
            f"MUSIC: {'ON' if self.settings.get('music', True) else 'OFF'}",
            f"MUSIC VOLUME:  <  {mus_vol}%  >",
            f"GHOST PIECE: {'ON' if self.settings.get('ghost', True) else 'OFF'}",
            f"GRID LINES: {'ON' if self.settings.get('grid', True) else 'OFF'}",
            f"SCREEN SHAKE: {'ON' if self.settings.get('shake', True) else 'OFF'}",
            "BACK TO MENU",
        ]
        for i, lbl in enumerate(labels):
            rect = pygame.Rect(card.centerx - 175, card.y + 82 + i * 62, 350, 46)
            self._draw_button(lbl, rect, i == self.settings_index, i)

    def _draw_overlay(self, title: str, title_color: tuple[int, int, int], buttons: list[str], selected: int, stats: list[str] | None = None) -> None:
        dim = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        dim.fill((6, 8, 18, 185))
        self.screen.blit(dim, (0, 0))

        h = 340 if stats else 290
        card = pygame.Rect(WINDOW_WIDTH // 2 - 210, WINDOW_HEIGHT // 2 - h // 2, 420, h)
        self._draw_panel(self.screen, card, border_color=title_color)
        head = self.font_heading.render(title, True, title_color)
        self.screen.blit(head, (card.centerx - head.get_width() // 2, card.y + 26))

        by = card.y + 82
        if stats:
            for line in stats:
                s = self.font_body.render(line, True, TEXT_PRIMARY)
                self.screen.blit(s, (card.centerx - s.get_width() // 2, by))
                by += 26
            by += 14

        for i, label in enumerate(buttons):
            rect = pygame.Rect(card.centerx - 130, by + i * 58, 260, 44)
            self._draw_button(label, rect, i == selected, i)

    def _draw(self) -> None:
        self._button_rects.clear()
        self._draw_bg()

        if self.state == "menu":
            self._draw_menu()
        elif self.state == "controls":
            self._draw_controls()
        elif self.state == "highscores":
            self._draw_highscores()
        elif self.state == "settings":
            self._draw_settings()
        else:
            ox = int(random.uniform(-self.shake_mag, self.shake_mag)) if self.shake_timer > 0 else 0
            oy = int(random.uniform(-self.shake_mag, self.shake_mag)) if self.shake_timer > 0 else 0
            self._draw_board(ox, oy)
            self._draw_hud()

            if self.state == "paused":
                self._draw_overlay("PAUSED", ACCENT_CYAN, ["RESUME", "RESTART", "MAIN MENU"], self.pause_index)
            elif self.state == "gameover":
                title = "SPRINT COMPLETE!" if self.engine.victory else "GAME OVER"
                col = ACCENT_GREEN if self.engine.victory else ACCENT_RED
                stats = [
                    f"Score: {self.engine.score:,}   Level: {self.engine.level}",
                    f"Lines: {self.engine.lines}   Time: {_fmt_time(self.engine.elapsed)}",
                    f"Tetrises: {self.engine.tetrises}   T-Spins: {self.engine.tspins}   Max Combo: {self.engine.max_combo}",
                ]
                if self.new_best:
                    stats.append("★ NEW HIGH SCORE! ★")
                self._draw_overlay(title, col, ["PLAY AGAIN", "MAIN MENU"], self.gameover_index, stats=stats)

        pygame.display.flip()

    def step_frame(self, dt: float) -> None:
        """Advance one simulation + render frame (useful for headless smoke tests)."""
        self._update(dt)
        self._draw()

    def run(self) -> None:
        while self.running:
            dt = min(0.05, self.clock.tick(FPS) / 1000.0)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    self._handle_keydown(event.key)
                elif event.type == pygame.KEYUP:
                    self._handle_keyup(event.key)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
                    self._handle_mouse_click(event.pos, event.button)
                elif event.type == pygame.JOYDEVICEADDED or event.type == pygame.JOYDEVICEREMOVED:
                    self._init_joysticks()
                elif event.type == pygame.JOYBUTTONDOWN:
                    self._handle_joybutton(event.button)
                elif event.type == pygame.JOYHATMOTION:
                    self._handle_joyhat(event.value)
            self.step_frame(dt)
        pygame.quit()
        sys.exit(0)
