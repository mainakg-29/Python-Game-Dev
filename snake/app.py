"""Pygame UI, synth-grid renderer, menus, and input loop for Neon Snake: Overdrive."""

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
    ACCENT_LIME,
    ACCENT_RED,
    ACCENT_VIOLET,
    BG_BOTTOM,
    BG_TOP,
    BOARD_BG,
    BOARD_H,
    BOARD_W,
    BOARD_X,
    BOARD_Y,
    CAMPAIGN_VARIANTS,
    CELL_SIZE,
    FPS,
    GRID_COLS,
    GRID_LINE,
    GRID_ROWS,
    LEVELS,
    MODE_CAMPAIGN,
    MODE_ENDLESS,
    PANEL_BG,
    PANEL_BORDER,
    PHASE_COOLDOWN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    VARIANT_LABELS,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from .engine import DOWN, LEFT, RIGHT, UP, SnakeEngine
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
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    color: tuple[int, int, int]
    size: float


@dataclass
class Popup:
    text: str
    x: float
    y: float
    color: tuple[int, int, int]
    life: float = 0.85
    max_life: float = 0.85


class SnakeApp:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("NEON SNAKE: OVERDRIVE")
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        self.clock = pygame.time.Clock()

        self.data = load_data()
        self.settings = self.data["settings"]
        self.controls: dict[str, int] = dict(DEFAULT_KEYS)
        self.controls.update(self.data.get("controls", {}))
        self.pad_controls: dict[str, int] = dict(DEFAULT_PAD)
        self.pad_controls.update(self.data.get("pad_controls", {}))

        self.sound = SoundManager(
            enabled=bool(self.settings.get("sound", True)),
            music_enabled=bool(self.settings.get("music", True)),
            sfx_volume=int(self.settings.get("sfx_volume", 80)),
            music_volume=int(self.settings.get("music_volume", 60)),
        )

        self.font_title = self._load_font(50, bold=True)
        self.font_heading = self._load_font(28, bold=True)
        self.font_ui = self._load_font(19, bold=True)
        self.font_body = self._load_font(16, bold=False)
        self.font_small = self._load_font(13, bold=True)

        self.bg_surface = self._make_gradient(WINDOW_WIDTH, WINDOW_HEIGHT, BG_TOP, BG_BOTTOM)

        self.state = "menu"  # menu, playing, paused, level_clear, gameover, controls, highscores, settings
        self.menu_index = 0
        self.pause_index = 0
        self.settings_index = 0
        self.controls_index = 0
        self.gameover_index = 0
        self.rebinding_action: str | None = None
        self.rebinding_pad_action: str | None = None
        self.active_mode = MODE_CAMPAIGN
        self.variant_index = 0
        self.new_best = False
        self.score_saved = False

        self.engine = SnakeEngine(mode=MODE_CAMPAIGN, start_level=int(self.settings.get("start_level", 1)))
        self.particles: list[Particle] = []
        self.popups: list[Popup] = []
        self.shake_timer = 0.0
        self.shake_mag = 0.0
        self.anim_time = 0.0

        self._button_rects: list[tuple[pygame.Rect, int]] = []
        self.running = True
        self._init_joysticks()

    def _init_joysticks(self) -> None:
        pygame.joystick.init()
        self.joysticks: list[pygame.joystick.Joystick] = [
            pygame.joystick.Joystick(i) for i in range(pygame.joystick.get_count())
        ]

    def _load_font(self, size: int, bold: bool = False) -> pygame.font.Font:
        for name in ("trebuchetms", "bahnschrift", "segoeui", "verdana", "arial"):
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

    def _cell_center(self, cell: tuple[int, int]) -> tuple[float, float]:
        return (
            BOARD_X + cell[0] * CELL_SIZE + CELL_SIZE / 2,
            BOARD_Y + cell[1] * CELL_SIZE + CELL_SIZE / 2,
        )

    def _spawn_burst(self, x: float, y: float, color: tuple[int, int, int], count: int = 12, speed: float = 170.0) -> None:
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            mag = random.uniform(speed * 0.25, speed)
            self.particles.append(
                Particle(x, y, math.cos(ang) * mag, math.sin(ang) * mag, random.uniform(0.22, 0.5), 0.5, color, random.uniform(2.5, 5.0))
            )

    def _menu_items(self) -> list[str]:
        lvl = int(self.settings.get("start_level", 1))
        vlabel = VARIANT_LABELS[CAMPAIGN_VARIANTS[self.variant_index]]
        return [
            f"CAMPAIGN: {vlabel}",
            "PLAY ENDLESS",
            f"MAP:  <  {vlabel}  >",
            f"START LEVEL:  <  {lvl}  >",
            "CONTROLS",
            "HIGH SCORES",
            "SETTINGS",
            "QUIT",
        ]

    def _step_variant(self, delta: int) -> None:
        self.variant_index = (self.variant_index + delta) % len(CAMPAIGN_VARIANTS)
        self.sound.play("menu_move")

    def _start_game(self, mode: str) -> None:
        self.active_mode = mode
        variant = CAMPAIGN_VARIANTS[self.variant_index]
        self.engine = SnakeEngine(mode=mode, start_level=int(self.settings.get("start_level", 1)), variant=variant)
        self.particles.clear()
        self.popups.clear()
        self.shake_timer = 0.0
        self.new_best = False
        self.score_saved = False
        self.state = "playing"
        self.sound.play("menu_select")

    def _save_run_score(self) -> None:
        if not self.score_saved:
            self.new_best = record_score(
                self.data,
                self.active_mode,
                self.engine.score,
                self.engine.level_number,
                self.engine.total_food,
            )
            save_data(self.data)
            self.score_saved = True

    def _consume_events(self) -> None:
        for evt in self.engine.pop_events():
            if evt.sound:
                self.sound.play(evt.sound)
            if evt.shake > 0 and self.settings.get("shake", True):
                self.shake_mag = max(self.shake_mag, evt.shake)
                self.shake_timer = 0.18
            if evt.cell is not None:
                cx, cy = self._cell_center(evt.cell)
                if evt.kind in ("eat", "bonus"):
                    self._spawn_burst(cx, cy, evt.color, count=14 if evt.kind == "bonus" else 8)
                    if evt.text:
                        self.popups.append(Popup(evt.text, cx, cy - 10, evt.color))
                elif evt.kind == "popup" and evt.text:
                    self.popups.append(Popup(evt.text, cx, cy - 14, evt.color))
                elif evt.kind == "game_over":
                    self._spawn_burst(cx, cy, ACCENT_RED, count=26, speed=260.0)
            if evt.kind == "level_clear":
                self.state = "level_clear"
            elif evt.kind in ("game_over", "campaign_complete"):
                self._save_run_score()
                self.gameover_index = 0
                self.state = "gameover"

    def _step_level(self, delta: int) -> None:
        cur = int(self.settings.get("start_level", 1))
        self.settings["start_level"] = ((cur - 1 + delta) % len(LEVELS)) + 1
        save_data(self.data)
        self.sound.play("menu_move")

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
        elif idx == 4:
            self.settings["shake"] = not bool(self.settings.get("shake", True))
            save_data(self.data)
            self.sound.play("menu_move")
        else:
            self.state = "menu"
            self.sound.play("menu_select")

    def _activate_menu_item(self, idx: int, delta: int = 1) -> None:
        if idx == 0:
            self._start_game(MODE_CAMPAIGN)
        elif idx == 1:
            self._start_game(MODE_ENDLESS)
        elif idx == 2:
            self._step_variant(delta)
        elif idx == 3:
            self._step_level(delta)
        elif idx == 4:
            self.state = "controls"
            self.sound.play("menu_select")
        elif idx == 5:
            self.state = "highscores"
            self.sound.play("menu_select")
        elif idx == 6:
            self.settings_index = 0
            self.state = "settings"
            self.sound.play("menu_select")
        elif idx == 7:
            self.running = False

    def _activate_controls_item(self, idx: int) -> None:
        actions = ["up", "down", "left", "right", "phase", "pause"]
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

    def _handle_joybutton(self, button: int) -> None:
        if self.state == "controls" and self.rebinding_pad_action is not None:
            _assign_binding(self.pad_controls, self.rebinding_pad_action, button)
            self.data["pad_controls"] = dict(self.pad_controls)
            save_data(self.data)
            self.rebinding_pad_action = None
            self.sound.play("menu_select")
            return
        if button == self.pad_controls["pause"] or button == 6:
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
            if button == self.pad_controls["phase"]:
                self.engine.activate_phase()
                self._consume_events()
        elif button == 0:
            if self.state == "controls":
                actions = ["up", "down", "left", "right", "phase", "pause"]
                if 0 <= self.controls_index < len(actions):
                    if actions[self.controls_index] in self.pad_controls:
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
                self.engine.set_direction(LEFT)
            elif hx > 0:
                self.engine.set_direction(RIGHT)
            elif hy > 0:
                self.engine.set_direction(UP)
            elif hy < 0:
                self.engine.set_direction(DOWN)
        else:
            if hx < 0:
                self._handle_keydown(pygame.K_LEFT)
            elif hx > 0:
                self._handle_keydown(pygame.K_RIGHT)
            if hy > 0:
                self._handle_keydown(pygame.K_UP)
            elif hy < 0:
                self._handle_keydown(pygame.K_DOWN)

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
                self._step_variant(-1)
            elif key in (pygame.K_RIGHT, pygame.K_d) and self.menu_index == 2:
                self._step_variant(1)
            elif key in (pygame.K_LEFT, pygame.K_a) and self.menu_index == 3:
                self._step_level(-1)
            elif key in (pygame.K_RIGHT, pygame.K_d) and self.menu_index == 3:
                self._step_level(1)
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                self._activate_menu_item(self.menu_index)
            elif key == pygame.K_ESCAPE:
                self.running = False
        elif self.state == "controls":
            actions = ["up", "down", "left", "right", "phase", "pause"]
            if self.rebinding_action is not None:
                if key != pygame.K_ESCAPE:
                    _assign_binding(self.controls, self.rebinding_action, key)
                    self.data["controls"] = dict(self.controls)
                    save_data(self.data)
                    self.sound.play("menu_select")
                self.rebinding_action = None
                return
            if self.rebinding_pad_action is not None:
                if key == pygame.K_ESCAPE:
                    self.rebinding_pad_action = None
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
            n = 6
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
            if key == self.controls["up"]:
                self.engine.set_direction(UP)
            elif key == self.controls["down"]:
                self.engine.set_direction(DOWN)
            elif key == self.controls["left"]:
                self.engine.set_direction(LEFT)
            elif key == self.controls["right"]:
                self.engine.set_direction(RIGHT)
            elif key == self.controls["phase"]:
                self.engine.activate_phase()
            elif key in (self.controls["pause"], pygame.K_ESCAPE):
                self.pause_index = 0
                self.state = "paused"
                self.sound.play("menu_select")
            self._consume_events()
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
                elif self.pause_index == 1:
                    self._start_game(self.active_mode)
                else:
                    self.state = "menu"
                self.sound.play("menu_select")
            elif key in (pygame.K_p, pygame.K_ESCAPE):
                self.state = "playing"
                self.sound.play("menu_select")
        elif self.state == "level_clear":
            if key in (pygame.K_RETURN, pygame.K_SPACE):
                self.engine.next_level()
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

    def _handle_mouse_click(self, pos: tuple[int, int], button: int) -> None:
        for rect, idx in self._button_rects:
            if rect.collidepoint(pos):
                if self.state == "menu":
                    delta = -1 if (idx in (2, 3) and (button == 3 or pos[0] < rect.centerx)) else 1
                    self._activate_menu_item(idx, delta=delta)
                elif self.state == "controls":
                    self._activate_controls_item(idx)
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
                elif self.state == "level_clear":
                    self.engine.next_level()
                    self.state = "playing"
                    self.sound.play("menu_select")
                elif self.state == "gameover":
                    if idx == 0:
                        self._start_game(self.active_mode)
                    else:
                        self.state = "menu"
                    self.sound.play("menu_select")
                elif self.state == "highscores":
                    self.state = "menu"
                    self.sound.play("menu_select")
                break

    def _update(self, dt: float) -> None:
        self.anim_time += dt
        if self.state == "playing":
            self.engine.update(dt)
            self._consume_events()

        for p in self.particles:
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.life -= dt
        self.particles = [p for p in self.particles if p.life > 0]

        for pop in self.popups:
            pop.y -= 32 * dt
            pop.life -= dt
        self.popups = [pop for pop in self.popups if pop.life > 0]

        if self.shake_timer > 0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            if self.shake_timer == 0:
                self.shake_mag = 0.0

    def _draw_panel(self, rect: pygame.Rect, border_color: tuple[int, int, int] = PANEL_BORDER) -> None:
        panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        panel.fill(PANEL_BG)
        self.screen.blit(panel, rect.topleft)
        pygame.draw.rect(self.screen, border_color, rect, width=2, border_radius=6)

    def _draw_button(self, label: str, rect: pygame.Rect, selected: bool, idx: int) -> None:
        self._button_rects.append((rect, idx))
        active = selected or rect.collidepoint(pygame.mouse.get_pos())
        bg = (28, 48, 46, 238) if active else (16, 22, 34, 210)
        border = ACCENT_LIME if active else PANEL_BORDER
        p = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        p.fill(bg)
        self.screen.blit(p, rect.topleft)
        pygame.draw.rect(self.screen, border, rect, width=2, border_radius=6)
        surf = self.font_ui.render(label, True, ACCENT_LIME if active else TEXT_PRIMARY)
        self.screen.blit(surf, (rect.centerx - surf.get_width() // 2, rect.centery - surf.get_height() // 2))

    def _draw_board(self, ox: int, oy: int) -> None:
        bx = BOARD_X + ox
        by = BOARD_Y + oy
        pygame.draw.rect(self.screen, BOARD_BG, (bx, by, BOARD_W, BOARD_H))

        # Subtle grid lines
        for c in range(1, GRID_COLS):
            pygame.draw.line(self.screen, GRID_LINE, (bx + c * CELL_SIZE, by), (bx + c * CELL_SIZE, by + BOARD_H))
        for r in range(1, GRID_ROWS):
            pygame.draw.line(self.screen, GRID_LINE, (bx, by + r * CELL_SIZE), (bx + BOARD_W, by + r * CELL_SIZE))

        # Shrinking hazard border
        min_c, min_r, max_c, max_r = self.engine.arena_bounds()
        if self.engine.shrink_margin > 0:
            for r in range(GRID_ROWS):
                for c in range(GRID_COLS):
                    if c < min_c or c > max_c or r < min_r or r > max_r:
                        hr = pygame.Rect(bx + c * CELL_SIZE + 1, by + r * CELL_SIZE + 1, CELL_SIZE - 2, CELL_SIZE - 2)
                        pygame.draw.rect(self.screen, (72, 22, 38), hr, border_radius=3)
                        pygame.draw.rect(self.screen, ACCENT_RED, hr, width=1, border_radius=3)

        # Inner obstacles (walls)
        for c, r in self.engine.obstacles:
            orx = pygame.Rect(bx + c * CELL_SIZE + 1, by + r * CELL_SIZE + 1, CELL_SIZE - 2, CELL_SIZE - 2)
            pygame.draw.rect(self.screen, (88, 28, 48), orx, border_radius=4)
            pygame.draw.rect(self.screen, ACCENT_RED, orx, width=2, border_radius=4)

        # Inner paired warp portals
        for c, r in self.engine.portals:
            px, py = self._cell_center((c, r))
            pygame.draw.circle(self.screen, ACCENT_CYAN, (int(px) + ox, int(py) + oy), 10, width=3)
            pygame.draw.circle(self.screen, ACCENT_VIOLET, (int(px) + ox, int(py) + oy), 5)

        # Active arena border (shimmering cyan if portals active)
        ax = bx + min_c * CELL_SIZE
        ay = by + min_r * CELL_SIZE
        aw = (max_c - min_c + 1) * CELL_SIZE
        ah = (max_r - min_r + 1) * CELL_SIZE
        bcol = ACCENT_CYAN if self.engine.portals_enabled else ACCENT_LIME
        pygame.draw.rect(self.screen, bcol, (ax, ay, aw, ah), width=3, border_radius=4)

        # Food orb
        fx, fy = self._cell_center(self.engine.food)
        pulse = 2.0 * math.sin(self.anim_time * 6.0)
        pygame.draw.circle(self.screen, ACCENT_VIOLET, (int(fx) + ox, int(fy) + oy), int(9 + pulse * 0.5))
        pygame.draw.circle(self.screen, (240, 210, 255), (int(fx) + ox, int(fy) + oy), 4)

        # Bonus golden food
        if self.engine.bonus_food is not None:
            bfx, bfy = self._cell_center(self.engine.bonus_food)
            pygame.draw.circle(self.screen, ACCENT_GOLD, (int(bfx) + ox, int(bfy) + oy), 11)
            pygame.draw.circle(self.screen, (255, 250, 210), (int(bfx) + ox, int(bfy) + oy), 5)

        # Snake body
        total = max(1, len(self.engine.snake))
        for i, (c, r) in enumerate(self.engine.snake):
            rect = pygame.Rect(bx + c * CELL_SIZE + 2, by + r * CELL_SIZE + 2, CELL_SIZE - 4, CELL_SIZE - 4)
            if self.engine.phase_active:
                col = ACCENT_CYAN if i == 0 else (38, 160, 210)
            else:
                t = i / total
                col = (
                    int(128 * (1 - t) + 64 * t),
                    int(255 * (1 - t) + 170 * t),
                    int(114 * (1 - t) + 180 * t),
                )
            pygame.draw.rect(self.screen, col, rect, border_radius=6 if i == 0 else 4)
            if i == 0:
                pygame.draw.rect(self.screen, (255, 255, 255), rect, width=2, border_radius=6)

    def _draw_hud(self) -> None:
        accent: tuple[int, int, int] = self.engine.level["accent"]  # type: ignore[assignment]
        mode_lbl = (
            f"LVL {self.engine.level_number}: {self.engine.level['name']}"
            if self.active_mode == MODE_CAMPAIGN
            else f"ENDLESS  •  SHRINK {self.engine.shrink_margin}"
        )
        self.screen.blit(self.font_ui.render(mode_lbl, True, accent), (BOARD_X, 24))
        self.screen.blit(self.font_small.render(f"SCORE: {self.engine.score:,}", True, TEXT_PRIMARY), (BOARD_X, 56))
        food_txt = (
            f"FOOD: {self.engine.food_eaten}/{self.engine.level['target']}"
            if self.active_mode == MODE_CAMPAIGN
            else f"FOOD: {self.engine.total_food}"
        )
        self.screen.blit(self.font_small.render(food_txt, True, ACCENT_LIME), (BOARD_X + 165, 56))
        wall_txt = "PORTAL WALLS: ON" if self.engine.portals_enabled else "WALLS: SOLID"
        self.screen.blit(
            self.font_small.render(wall_txt, True, ACCENT_CYAN if self.engine.portals_enabled else TEXT_MUTED),
            (BOARD_X + 310, 56),
        )

        # Phase Dash cooldown bar (top right)
        bar_w = 190
        bx = BOARD_X + BOARD_W - bar_w
        if self.engine.phase_active:
            status, col, pct = "PHASE ACTIVE!", ACCENT_CYAN, 1.0
        elif self.engine.phase_cooldown > 0:
            pct = max(0.0, 1.0 - self.engine.phase_cooldown / PHASE_COOLDOWN)
            status, col = f"RECHARGING {self.engine.phase_cooldown:.1f}s", TEXT_MUTED
        else:
            status, col, pct = "PHASE READY [SPACE / A]", ACCENT_LIME, 1.0

        self.screen.blit(self.font_small.render(status, True, col), (bx, 28))
        pygame.draw.rect(self.screen, (24, 30, 44), (bx, 52, bar_w, 16), border_radius=5)
        if pct > 0:
            pygame.draw.rect(self.screen, col, (bx, 52, int(bar_w * pct), 16), border_radius=5)

        foot = self.font_small.render("WASD / D-Pad: Move   •   SPACE / A: Phase Dash   •   P / Start: Pause", True, TEXT_MUTED)
        self.screen.blit(foot, (WINDOW_WIDTH // 2 - foot.get_width() // 2, BOARD_Y + BOARD_H + 24))

    def _draw_menu(self) -> None:
        title = self.font_title.render("NEON SNAKE: OVERDRIVE", True, ACCENT_LIME)
        shadow = self.font_title.render("NEON SNAKE: OVERDRIVE", True, ACCENT_VIOLET)
        tx = WINDOW_WIDTH // 2 - title.get_width() // 2
        self.screen.blit(shadow, (tx + 3, 63))
        self.screen.blit(title, (tx, 60))
        sub = self.font_body.render("PHASE DASH  •  SHRINKING ARENAS  •  PORTAL WALLS", True, TEXT_MUTED)
        self.screen.blit(sub, (WINDOW_WIDTH // 2 - sub.get_width() // 2, 126))

        items = self._menu_items()
        for i, lbl in enumerate(items):
            self._draw_button(lbl, pygame.Rect(WINDOW_WIDTH // 2 - 160, 174 + i * 58, 320, 44), i == self.menu_index, i)

    def _draw_controls(self) -> None:
        card = pygame.Rect(WINDOW_WIDTH // 2 - 360, 62, 720, 596)
        self._draw_panel(card, border_color=ACCENT_LIME)
        head = self.font_heading.render("CONTROLS", True, ACCENT_LIME)
        self.screen.blit(head, (card.centerx - head.get_width() // 2, card.y + 22))
        hint = (
            "Press any key to bind (ESC cancels)"
            if self.rebinding_action
            else (
                "Press any controller button (ESC cancels)"
                if self.rebinding_pad_action
                else "Click/ENTER = rebind Keyboard  •  Gamepad A = rebind Controller"
            )
        )
        hsurf = self.font_small.render(hint, True, ACCENT_GOLD if (self.rebinding_action or self.rebinding_pad_action) else TEXT_MUTED)
        self.screen.blit(hsurf, (card.centerx - hsurf.get_width() // 2, card.y + 58))

        self.screen.blit(self.font_small.render("ACTION", True, TEXT_MUTED), (card.x + 44, card.y + 92))
        self.screen.blit(self.font_small.render("KEYBOARD", True, TEXT_MUTED), (card.x + 260, card.y + 92))
        self.screen.blit(self.font_small.render("CONTROLLER", True, TEXT_MUTED), (card.x + 480, card.y + 92))

        rows = [
            ("up", "Move Up", "D-Pad Up"),
            ("down", "Move Down", "D-Pad Down"),
            ("left", "Move Left", "D-Pad Left"),
            ("right", "Move Right", "D-Pad Right"),
            ("phase", "Phase Dash", ""),
            ("pause", "Pause / Back", ""),
        ]
        y = card.y + 122
        for i, (action, label, fixed_pad) in enumerate(rows):
            key_name = "PRESS KEY..." if self.rebinding_action == action else pygame.key.name(self.controls[action]).upper()
            pad_name = fixed_pad if fixed_pad else ("PRESS BTN..." if self.rebinding_pad_action == action else _pad_name(self.pad_controls[action]))
            btn_rect = pygame.Rect(card.x + 36, y, card.width - 72, 48)
            self._button_rects.append((btn_rect, i))
            is_rebind = self.rebinding_action == action or self.rebinding_pad_action == action
            active = (i == self.controls_index) or btn_rect.collidepoint(pygame.mouse.get_pos()) or is_rebind
            bcol = ACCENT_GOLD if is_rebind else (ACCENT_LIME if active else PANEL_BORDER)
            p = pygame.Surface((btn_rect.width, btn_rect.height), pygame.SRCALPHA)
            p.fill((28, 48, 46, 230) if active else (16, 22, 34, 180))
            self.screen.blit(p, btn_rect.topleft)
            pygame.draw.rect(self.screen, bcol, btn_rect, width=2, border_radius=6)
            self.screen.blit(self.font_body.render(label, True, TEXT_PRIMARY), (btn_rect.x + 14, btn_rect.y + 14))
            self.screen.blit(self.font_ui.render(key_name, True, ACCENT_GOLD), (card.x + 260, btn_rect.y + 12))
            self.screen.blit(self.font_ui.render(pad_name, True, ACCENT_CYAN), (card.x + 480, btn_rect.y + 12))
            y += 58

        self._draw_button("RESET DEFAULTS", pygame.Rect(card.centerx - 245, card.bottom - 72, 230, 44), self.controls_index == len(rows), len(rows))
        self._draw_button("BACK TO MENU", pygame.Rect(card.centerx + 15, card.bottom - 72, 230, 44), self.controls_index == len(rows) + 1, len(rows) + 1)

    def _draw_highscores(self) -> None:
        card = pygame.Rect(WINDOW_WIDTH // 2 - 340, 100, 680, 480)
        self._draw_panel(card, border_color=ACCENT_GOLD)
        head = self.font_heading.render("HIGH SCORES", True, ACCENT_GOLD)
        self.screen.blit(head, (card.centerx - head.get_width() // 2, card.y + 26))

        self.screen.blit(self.font_ui.render("CAMPAIGN", True, ACCENT_LIME), (card.x + 58, card.y + 84))
        c_scores = self.data.get("high_scores", {}).get("campaign", [])
        if not c_scores:
            self.screen.blit(self.font_body.render("No records yet", True, TEXT_MUTED), (card.x + 58, card.y + 124))
        for i, e in enumerate(c_scores[:7]):
            self.screen.blit(self.font_body.render(f"{i + 1}. {e['score']:,} (L{e['level']}, {e['food']} food)", True, TEXT_PRIMARY), (card.x + 58, card.y + 124 + i * 36))

        self.screen.blit(self.font_ui.render("ENDLESS", True, ACCENT_CYAN), (card.x + 370, card.y + 84))
        e_scores = self.data.get("high_scores", {}).get("endless", [])
        if not e_scores:
            self.screen.blit(self.font_body.render("No records yet", True, TEXT_MUTED), (card.x + 370, card.y + 124))
        for i, e in enumerate(e_scores[:7]):
            self.screen.blit(self.font_body.render(f"{i + 1}. {e['score']:,} ({e['food']} food)", True, TEXT_PRIMARY), (card.x + 370, card.y + 124 + i * 36))

        self._draw_button("BACK TO MENU", pygame.Rect(card.centerx - 120, card.bottom - 72, 240, 44), True, 0)

    def _draw_settings(self) -> None:
        card = pygame.Rect(WINDOW_WIDTH // 2 - 240, 100, 480, 500)
        self._draw_panel(card, border_color=ACCENT_VIOLET)
        head = self.font_heading.render("SETTINGS", True, ACCENT_VIOLET)
        self.screen.blit(head, (card.centerx - head.get_width() // 2, card.y + 24))
        labels = [
            f"SOUND FX: {'ON' if self.settings.get('sound', True) else 'OFF'}",
            f"SFX VOLUME:  <  {int(self.settings.get('sfx_volume', 80))}%  >",
            f"MUSIC: {'ON' if self.settings.get('music', True) else 'OFF'}",
            f"MUSIC VOLUME:  <  {int(self.settings.get('music_volume', 60))}%  >",
            f"SCREEN SHAKE: {'ON' if self.settings.get('shake', True) else 'OFF'}",
            "BACK TO MENU",
        ]
        for i, lbl in enumerate(labels):
            self._draw_button(lbl, pygame.Rect(card.centerx - 165, card.y + 88 + i * 62, 330, 46), i == self.settings_index, i)

    def _draw_overlay(self, title: str, color: tuple[int, int, int], buttons: list[str], selected: int, stats: list[str] | None = None) -> None:
        dim = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        dim.fill((6, 8, 18, 185))
        self.screen.blit(dim, (0, 0))
        h = 310 if stats else 260
        card = pygame.Rect(WINDOW_WIDTH // 2 - 210, WINDOW_HEIGHT // 2 - h // 2, 420, h)
        self._draw_panel(card, border_color=color)
        head = self.font_heading.render(title, True, color)
        self.screen.blit(head, (card.centerx - head.get_width() // 2, card.y + 24))
        by = card.y + 78
        if stats:
            for line in stats:
                s = self.font_body.render(line, True, TEXT_PRIMARY)
                self.screen.blit(s, (card.centerx - s.get_width() // 2, by))
                by += 26
            by += 12
        for i, lbl in enumerate(buttons):
            self._draw_button(lbl, pygame.Rect(card.centerx - 125, by + i * 54, 250, 42), i == selected, i)

    def _draw(self) -> None:
        self._button_rects.clear()
        self.screen.blit(self.bg_surface, (0, 0))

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
            for p in self.particles:
                r = max(1, int(p.size * (p.life / p.max_life)))
                pygame.draw.circle(self.screen, p.color, (int(p.x) + ox, int(p.y) + oy), r)
            for pop in self.popups:
                s = self.font_small.render(pop.text, True, pop.color)
                self.screen.blit(s, (int(pop.x - s.get_width() // 2), int(pop.y)))
            self._draw_hud()

            if self.state == "paused":
                self._draw_overlay("PAUSED", ACCENT_LIME, ["RESUME", "RESTART", "MAIN MENU"], self.pause_index)
            elif self.state == "level_clear":
                stats = [f"Score: {self.engine.score:,}   Food: {self.engine.total_food}"]
                self._draw_overlay(f"LEVEL {self.engine.level_number} CLEAR!", ACCENT_LIME, ["NEXT LEVEL"], 0, stats=stats)
            elif self.state == "gameover":
                title = "OVERDRIVE CLEAR!" if self.engine.campaign_complete else "GAME OVER"
                col = ACCENT_GOLD if self.engine.campaign_complete else ACCENT_RED
                stats = [
                    f"Score: {self.engine.score:,}   Level: {self.engine.level_number}",
                    f"Food: {self.engine.total_food}   Phase Dashes: {self.engine.phases_used}",
                ]
                if self.new_best:
                    stats.append("★ NEW HIGH SCORE! ★")
                self._draw_overlay(title, col, ["PLAY AGAIN", "MAIN MENU"], self.gameover_index, stats=stats)

        pygame.display.flip()

    def step_frame(self, dt: float) -> None:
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
