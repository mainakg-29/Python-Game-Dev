"""Full Pygame UI, parallax cyber-tunnel renderer, menus, and main loop."""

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
    BG_BOTTOM,
    BG_TOP,
    CEILING_Y,
    DASH_MAX,
    DASH_MIN_ACTIVATE,
    FLOOR_Y,
    FPS,
    MODE_CAMPAIGN,
    MODE_ENDLESS,
    PANEL_BG,
    PANEL_BORDER,
    PLAYER_H,
    PLAYER_W,
    SECTORS,
    TEXT_MUTED,
    TEXT_PRIMARY,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from .engine import Obstacle, RunnerEngine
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


@dataclass
class Star:
    x: float
    y: float
    speed: float
    size: int


class GravityRunnerApp:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("GRAVITY FLIP RUNNER")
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

        self.font_title = self._load_font(52, bold=True)
        self.font_heading = self._load_font(28, bold=True)
        self.font_ui = self._load_font(19, bold=True)
        self.font_body = self._load_font(16, bold=False)
        self.font_small = self._load_font(13, bold=True)

        self.bg_surface = self._make_gradient(WINDOW_WIDTH, WINDOW_HEIGHT, BG_TOP, BG_BOTTOM)
        self.stars = [
            Star(
                x=random.uniform(0, WINDOW_WIDTH),
                y=random.uniform(CEILING_Y, FLOOR_Y),
                speed=random.uniform(35, 160),
                size=random.choice([1, 2, 2, 3]),
            )
            for _ in range(72)
        ]

        self.state = "menu"  # menu, playing, paused, sector_clear, gameover, controls, highscores, settings
        self.menu_index = 0
        self.pause_index = 0
        self.settings_index = 0
        self.gameover_index = 0
        self.active_mode = MODE_CAMPAIGN
        self.new_best = False
        self.score_saved = False

        self.engine = RunnerEngine(mode=MODE_CAMPAIGN, start_sector=int(self.settings.get("start_sector", 1)))
        self.particles: list[Particle] = []
        self.popups: list[Popup] = []
        self.trail: list[tuple[float, float, bool]] = []
        self.scroll_offset = 0.0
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
            if button == self.pad_controls["flip"]:
                self.engine.flip()
            elif button == self.pad_controls["dash"]:
                self.engine.activate_dash()
            self._consume_events()
        else:
            if button == 0:
                if self.state == "controls":
                    actions = ["flip", "dash", "pause"]
                    if 0 <= self.controls_index < len(actions):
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
            if hy != 0:
                self.engine.flip()
                self._consume_events()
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
        for name in ("bahnschrift", "segoeui", "verdana", "tahoma", "arial", "dejavusans"):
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
        sec = int(self.settings.get("start_sector", 1))
        return [
            "PLAY CAMPAIGN",
            "PLAY ENDLESS",
            f"START SECTOR:  <  {sec}  >",
            "CONTROLS",
            "HIGH SCORES",
            "SETTINGS",
            "QUIT",
        ]

    def _start_game(self, mode: str) -> None:
        self.active_mode = mode
        start_sec = int(self.settings.get("start_sector", 1))
        self.engine = RunnerEngine(mode=mode, start_sector=start_sec)
        self.particles.clear()
        self.popups.clear()
        self.trail.clear()
        self.shake_timer = 0.0
        self.new_best = False
        self.score_saved = False
        self.state = "playing"
        self.sound.play("menu_select")

    def _spawn_burst(self, x: float, y: float, color: tuple[int, int, int], count: int = 12, speed: float = 190.0) -> None:
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            mag = random.uniform(speed * 0.25, speed)
            self.particles.append(
                Particle(
                    x=x,
                    y=y,
                    vx=math.cos(ang) * mag,
                    vy=math.sin(ang) * mag,
                    life=random.uniform(0.25, 0.55),
                    max_life=0.55,
                    color=color,
                    size=random.uniform(2.5, 5.5),
                )
            )

    def _save_run_score(self) -> None:
        if not self.score_saved:
            self.new_best = record_score(
                self.data,
                self.active_mode,
                self.engine.score,
                self.engine.sector_number,
                int(self.engine.distance),
                self.engine.orbs_collected,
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
            if evt.kind == "flip":
                self._spawn_burst(evt.x, evt.y, evt.color, count=10, speed=140.0)
            elif evt.kind == "orb":
                self._spawn_burst(evt.x, evt.y, evt.color, count=8, speed=130.0)
                if evt.text:
                    self.popups.append(Popup(evt.text, evt.x, evt.y - 12, evt.color))
            elif evt.kind == "smash":
                self._spawn_burst(evt.x, evt.y, evt.color, count=18, speed=260.0)
                if evt.text:
                    self.popups.append(Popup(evt.text, evt.x, evt.y - 16, evt.color))
            elif evt.kind == "popup" and evt.text:
                self.popups.append(Popup(evt.text, evt.x, evt.y, evt.color))
            elif evt.kind == "sector_clear":
                self.state = "sector_clear"
            elif evt.kind in ("game_over", "campaign_complete"):
                if evt.kind == "game_over":
                    self._spawn_burst(evt.x, evt.y, evt.color, count=28, speed=320.0)
                self._save_run_score()
                self.gameover_index = 0
                self.state = "gameover"

    def _step_sector(self, delta: int) -> None:
        cur = int(self.settings.get("start_sector", 1))
        new_val = ((cur - 1 + delta) % len(SECTORS)) + 1
        self.settings["start_sector"] = new_val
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
            self._step_sector(delta)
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
                self._step_sector(-1)
            elif key in (pygame.K_RIGHT, pygame.K_d) and self.menu_index == 2:
                self._step_sector(1)
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                self._activate_menu_item(self.menu_index)
            elif key == pygame.K_ESCAPE:
                self.running = False
        elif self.state == "controls":
            actions = ["flip", "dash", "pause"]
            if self.rebinding_action is not None:
                if key != pygame.K_ESCAPE:
                    _assign_binding(self.controls, self.rebinding_action, key)
                    self.data["controls"] = dict(self.controls)
                    save_data(self.data)
                    self.sound.play("menu_select")
                self.rebinding_action = None
                return
            n = len(actions) + 2  # actions + Reset Defaults + Back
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
            if key in (self.controls["flip"], pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
                self.engine.flip()
            elif key in (self.controls["dash"], pygame.K_LSHIFT, pygame.K_RSHIFT):
                self.engine.activate_dash()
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
        elif self.state == "sector_clear":
            if key in (pygame.K_RETURN, pygame.K_SPACE):
                self.engine.next_sector()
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
        if self.state == "playing" and button == 1:
            self.engine.flip()
            self._consume_events()
            return
        if self.state == "playing" and button == 3:
            self.engine.activate_dash()
            self._consume_events()
            return
        for rect, idx in self._button_rects:
            if rect.collidepoint(pos):
                if self.state == "menu":
                    delta = -1 if (idx == 2 and (button == 3 or pos[0] < rect.centerx)) else 1
                    self._activate_menu_item(idx, delta=delta)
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
                elif self.state == "sector_clear":
                    self.engine.next_sector()
                    self.state = "playing"
                    self.sound.play("menu_select")
                elif self.state == "gameover":
                    if idx == 0:
                        self._start_game(self.active_mode)
                    else:
                        self.state = "menu"
                    self.sound.play("menu_select")
                elif self.state == "controls":
                    actions = ["flip", "dash", "pause"]
                    if 0 <= idx < len(actions) and pos[0] >= WINDOW_WIDTH // 2 + 100:
                        self.rebinding_action = None
                        self.rebinding_pad_action = actions[idx]
                        self.sound.play("menu_move")
                    else:
                        self._activate_controls_item(idx)
                elif self.state == "highscores":
                    self.state = "menu"
                    self.sound.play("menu_select")
                break

    def _update(self, dt: float) -> None:
        self.anim_time += dt
        speed_factor = 1.0 if self.state != "playing" else self.engine.current_speed() / 320.0
        for st in self.stars:
            st.x -= st.speed * speed_factor * dt
            if st.x < 0:
                st.x = WINDOW_WIDTH
                st.y = random.uniform(CEILING_Y, FLOOR_Y)

        if self.state == "playing":
            self.engine.update(dt)
            self._consume_events()
            self.scroll_offset = (self.scroll_offset + self.engine.current_speed() * dt) % 64.0
            self.trail.append((self.engine.player_x, self.engine.player_y, self.engine.dash_active))
            if len(self.trail) > 12:
                self.trail.pop(0)
        else:
            self.scroll_offset = (self.scroll_offset + 90.0 * dt) % 64.0

        for p in self.particles:
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.life -= dt
        self.particles = [p for p in self.particles if p.life > 0]

        for pop in self.popups:
            pop.y -= 34 * dt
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
        pygame.draw.rect(self.screen, border_color, rect, width=2, border_radius=2)

    def _draw_button(self, label: str, rect: pygame.Rect, selected: bool, idx: int) -> None:
        self._button_rects.append((rect, idx))
        active = selected or rect.collidepoint(pygame.mouse.get_pos())
        bg = (28, 42, 82, 240) if active else (16, 22, 44, 210)
        border = ACCENT_CYAN if active else PANEL_BORDER
        panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        panel.fill(bg)
        self.screen.blit(panel, rect.topleft)
        pygame.draw.rect(self.screen, border, rect, width=2, border_radius=2)
        if active:
            pygame.draw.rect(self.screen, ACCENT_CYAN, (rect.x, rect.y, 6, rect.height))
        surf = self.font_ui.render(label, True, ACCENT_CYAN if active else TEXT_PRIMARY)
        self.screen.blit(surf, (rect.centerx - surf.get_width() // 2, rect.centery - surf.get_height() // 2))

    def _draw_arena(self, ox: int, oy: int) -> None:
        sec = self.engine.sector
        accent: tuple[int, int, int] = sec["accent"]  # type: ignore[assignment]
        bg_key = (sec.get("bg_top", BG_TOP), sec.get("bg_bottom", BG_BOTTOM))
        if getattr(self, "_bg_key", None) != bg_key:
            self._bg_key = bg_key
            self.bg_surface = self._make_gradient(
                WINDOW_WIDTH,
                WINDOW_HEIGHT,
                bg_key[0],  # type: ignore[arg-type]
                bg_key[1],  # type: ignore[arg-type]
            )
        self.screen.blit(self.bg_surface, (0, 0))

        # Stars
        for st in self.stars:
            col = (180, 210, 255) if st.size >= 2 else (95, 118, 165)
            pygame.draw.circle(self.screen, col, (int(st.x) + ox, int(st.y) + oy), st.size)

        # Parallax ceiling/floor grid ticks
        for x in range(-64, WINDOW_WIDTH + 64, 64):
            lx = int(x - self.scroll_offset) + ox
            pygame.draw.line(self.screen, (24, 34, 60), (lx, CEILING_Y + oy), (lx, FLOOR_Y + oy), 1)

        # Glowing rails
        pygame.draw.rect(self.screen, (14, 18, 36), (0, 0, WINDOW_WIDTH, CEILING_Y + oy))
        pygame.draw.rect(self.screen, (14, 18, 36), (0, FLOOR_Y + oy, WINDOW_WIDTH, WINDOW_HEIGHT - FLOOR_Y))
        pygame.draw.line(self.screen, accent, (0, CEILING_Y + oy), (WINDOW_WIDTH, CEILING_Y + oy), 4)
        pygame.draw.line(self.screen, accent, (0, FLOOR_Y + oy), (WINDOW_WIDTH, FLOOR_Y + oy), 4)

    def _draw_obstacle(self, obs: Obstacle, ox: int, oy: int) -> None:
        rx = int(obs.x) + ox
        ry = int(obs.y) + oy
        rw = int(obs.w)
        rh = int(obs.h)
        if obs.kind == "spike_floor":
            pts = [(rx, ry + rh), (rx + rw // 2, ry), (rx + rw, ry + rh)]
            pygame.draw.polygon(self.screen, ACCENT_RED, pts)
            pygame.draw.polygon(self.screen, (255, 180, 190), pts, 2)
        elif obs.kind == "spike_ceil":
            pts = [(rx, ry), (rx + rw, ry), (rx + rw // 2, ry + rh)]
            pygame.draw.polygon(self.screen, ACCENT_RED, pts)
            pygame.draw.polygon(self.screen, (255, 180, 190), pts, 2)
        elif obs.kind == "laser":
            rect = pygame.Rect(rx, ry, rw, rh)
            pygame.draw.rect(self.screen, ACCENT_MAGENTA, rect, border_radius=8)
            pygame.draw.rect(self.screen, (255, 220, 240), rect.inflate(-8, -10), border_radius=4)
        else:
            rect = pygame.Rect(rx, ry, rw, rh)
            pygame.draw.rect(self.screen, (255, 146, 52), rect, border_radius=6)
            pygame.draw.rect(self.screen, (255, 232, 180), rect, width=2, border_radius=6)

    def _draw_player(self, ox: int, oy: int) -> None:
        # Afterimage trail
        for i, (tx, ty, dashing) in enumerate(self.trail):
            alpha = int(120 * ((i + 1) / len(self.trail)))
            col = ACCENT_GOLD if dashing else ACCENT_CYAN
            s = pygame.Surface((PLAYER_W, PLAYER_H), pygame.SRCALPHA)
            pygame.draw.rect(s, (*col, alpha), (0, 0, PLAYER_W, PLAYER_H), border_radius=8)
            self.screen.blit(s, (int(tx - (len(self.trail) - i) * 7) + ox, int(ty) + oy))

        if self.engine.invuln_timer > 0 and int(self.anim_time * 16) % 2 == 0:
            return
        px = int(self.engine.player_x) + ox
        py = int(self.engine.player_y) + oy
        body_col = ACCENT_GOLD if self.engine.dash_active else ACCENT_CYAN
        rect = pygame.Rect(px, py, PLAYER_W, PLAYER_H)
        pygame.draw.rect(self.screen, body_col, rect, border_radius=8)
        pygame.draw.rect(self.screen, (255, 255, 255), rect, width=2, border_radius=8)

        # Visor indicating gravity direction
        vy = py + PLAYER_H - 15 if self.engine.gravity_dir == 1 else py + 7
        pygame.draw.rect(self.screen, (10, 14, 28), (px + 10, vy, 18, 8), border_radius=3)

    def _draw_hud(self) -> None:
        accent: tuple[int, int, int] = self.engine.sector["accent"]  # type: ignore[assignment]
        mode_lbl = f"SECTOR {self.engine.sector_number}: {self.engine.sector['name']}" if self.active_mode == MODE_CAMPAIGN else "ENDLESS MODE"
        self.screen.blit(self.font_ui.render(mode_lbl, True, accent), (24, 20))
        self.screen.blit(self.font_small.render(f"SCORE: {self.engine.score:,}", True, TEXT_PRIMARY), (24, 50))
        self.screen.blit(self.font_small.render(f"ORBS: {self.engine.orbs_collected}  COMBO: x{max(1, min(self.engine.combo, 8))}", True, ACCENT_GOLD), (180, 50))

        # Sector progress bar (top center)
        if self.active_mode == MODE_CAMPAIGN:
            bar = pygame.Rect(WINDOW_WIDTH // 2 - 120, 26, 240, 16)
            pygame.draw.rect(self.screen, (24, 30, 54), bar, border_radius=6)
            prog = max(0.0, min(1.0, self.engine.sector_distance / self.engine.target_distance()))
            pygame.draw.rect(self.screen, accent, (bar.x, bar.y, int(bar.width * prog), bar.height), border_radius=6)
            pygame.draw.rect(self.screen, TEXT_MUTED, bar, width=1, border_radius=6)
        else:
            self.screen.blit(self.font_ui.render(f"{int(self.engine.distance)}m", True, TEXT_PRIMARY), (WINDOW_WIDTH // 2 - 30, 20))
            # Draw 3 life pips for Endless mode
            for i in range(3):
                col = ACCENT_RED if i < self.engine.lives else (42, 48, 72)
                pygame.draw.circle(self.screen, col, (WINDOW_WIDTH - 96 + i * 28, 36), 9)
                pygame.draw.circle(self.screen, (255, 220, 228) if i < self.engine.lives else TEXT_MUTED, (WINDOW_WIDTH - 96 + i * 28, 36), 9, 2)

        # Phase Dash meter (bottom bar)
        dash_ready = self.engine.dash_meter >= DASH_MIN_ACTIVATE
        d_col = ACCENT_GOLD if self.engine.dash_active else (ACCENT_CYAN if dash_ready else TEXT_MUTED)
        status = "ACTIVE!" if self.engine.dash_active else ("READY [E / SHIFT]" if dash_ready else "CHARGING")
        self.screen.blit(self.font_small.render(f"PHASE DASH: {status}", True, d_col), (24, FLOOR_Y + 26))
        dbar = pygame.Rect(24, FLOOR_Y + 50, 260, 18)
        pygame.draw.rect(self.screen, (24, 30, 54), dbar, border_radius=6)
        fw = int(dbar.width * max(0.0, min(1.0, self.engine.dash_meter / DASH_MAX)))
        if fw > 0:
            pygame.draw.rect(self.screen, d_col, (dbar.x, dbar.y, fw, dbar.height), border_radius=6)
        pygame.draw.line(self.screen, TEXT_PRIMARY, (dbar.x + dbar.width // 2, dbar.y - 2), (dbar.x + dbar.width // 2, dbar.bottom + 2), 2)

        self.screen.blit(self.font_small.render("SPACE / CLICK: Flip   •   E / SHIFT: Phase Dash   •   P: Pause", True, TEXT_MUTED), (470, FLOOR_Y + 46))

    def _draw_menu(self) -> None:
        self._draw_arena(0, 0)
        title = self.font_title.render("GRAVITY FLIP RUNNER", True, ACCENT_CYAN)
        shadow = self.font_title.render("GRAVITY FLIP RUNNER", True, ACCENT_MAGENTA)
        tx = WINDOW_WIDTH // 2 - title.get_width() // 2
        self.screen.blit(shadow, (tx + 3, 27))
        self.screen.blit(title, (tx, 24))

        items = self._menu_items()
        bw, bh = 320, 44
        bx = WINDOW_WIDTH // 2 - bw // 2
        start_y = 122
        for i, label in enumerate(items):
            self._draw_button(label, pygame.Rect(bx, start_y + i * 54, bw, bh), i == self.menu_index, i)

    def _activate_controls_item(self, idx: int) -> None:
        actions = ["flip", "dash", "pause"]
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
        self._draw_arena(0, 0)
        card = pygame.Rect(WINDOW_WIDTH // 2 - 360, 62, 720, 476)
        self._draw_panel(card, border_color=ACCENT_CYAN)
        head = self.font_heading.render("CONTROLS", True, ACCENT_CYAN)
        self.screen.blit(head, (card.centerx - head.get_width() // 2, card.y + 22))
        hint = "Press any key to bind (ESC cancels)" if self.rebinding_action else "Click an action or press ENTER to rebind"
        hsurf = self.font_small.render(hint, True, ACCENT_GOLD if self.rebinding_action else TEXT_MUTED)
        self.screen.blit(hsurf, (card.centerx - hsurf.get_width() // 2, card.y + 58))

        # Column headers
        self.screen.blit(self.font_small.render("ACTION", True, TEXT_MUTED), (card.x + 44, card.y + 92))
        self.screen.blit(self.font_small.render("KEYBOARD", True, TEXT_MUTED), (card.x + 250, card.y + 92))
        self.screen.blit(self.font_small.render("CONTROLLER", True, TEXT_MUTED), (card.x + 470, card.y + 92))

        rows = [
            ("flip", "Flip Gravity"),
            ("dash", "Phase Dash (50%+)"),
            ("pause", "Pause / Back"),
        ]
        y = card.y + 124
        for i, (action, label) in enumerate(rows):
            key_name = "PRESS KEY..." if self.rebinding_action == action else pygame.key.name(self.controls[action]).upper()
            pad_name = "PRESS BTN..." if self.rebinding_pad_action == action else _pad_name(self.pad_controls[action])
            btn_rect = pygame.Rect(card.x + 36, y, card.width - 72, 48)
            self._button_rects.append((btn_rect, i))
            is_rebind = self.rebinding_action == action or self.rebinding_pad_action == action
            active = (i == self.controls_index) or btn_rect.collidepoint(pygame.mouse.get_pos()) or is_rebind
            bg = (28, 42, 82, 230) if active else (16, 22, 44, 180)
            bcol = ACCENT_GOLD if is_rebind else (ACCENT_CYAN if active else PANEL_BORDER)
            p = pygame.Surface((btn_rect.width, btn_rect.height), pygame.SRCALPHA)
            p.fill(bg)
            self.screen.blit(p, btn_rect.topleft)
            pygame.draw.rect(self.screen, bcol, btn_rect, width=2, border_radius=2)
            self.screen.blit(self.font_body.render(label, True, TEXT_PRIMARY), (btn_rect.x + 14, btn_rect.y + 14))
            self.screen.blit(self.font_ui.render(key_name, True, ACCENT_GOLD), (card.x + 250, btn_rect.y + 12))
            self.screen.blit(self.font_ui.render(pad_name, True, ACCENT_GREEN), (card.x + 470, btn_rect.y + 12))
            y += 60

        self._draw_button("RESET DEFAULTS", pygame.Rect(card.centerx - 245, card.bottom - 72, 230, 44), self.controls_index == len(rows), len(rows))
        self._draw_button("BACK TO MENU", pygame.Rect(card.centerx + 15, card.bottom - 72, 230, 44), self.controls_index == len(rows) + 1, len(rows) + 1)

    def _draw_highscores(self) -> None:
        self._draw_arena(0, 0)
        card = pygame.Rect(WINDOW_WIDTH // 2 - 340, 82, 680, 436)
        self._draw_panel(card, border_color=ACCENT_GOLD)
        head = self.font_heading.render("HIGH SCORES", True, ACCENT_GOLD)
        self.screen.blit(head, (card.centerx - head.get_width() // 2, card.y + 24))

        self.screen.blit(self.font_ui.render("CAMPAIGN", True, ACCENT_CYAN), (card.x + 54, card.y + 80))
        c_scores = self.data.get("high_scores", {}).get("campaign", [])
        if not c_scores:
            self.screen.blit(self.font_body.render("No records yet", True, TEXT_MUTED), (card.x + 54, card.y + 118))
        for i, e in enumerate(c_scores[:6]):
            self.screen.blit(self.font_body.render(f"{i + 1}. {e['score']:,} (S{e['sector']}, {e['orbs']} orbs)", True, TEXT_PRIMARY), (card.x + 54, card.y + 118 + i * 34))

        self.screen.blit(self.font_ui.render("ENDLESS", True, ACCENT_GREEN), (card.x + 370, card.y + 80))
        e_scores = self.data.get("high_scores", {}).get("endless", [])
        if not e_scores:
            self.screen.blit(self.font_body.render("No records yet", True, TEXT_MUTED), (card.x + 370, card.y + 118))
        for i, e in enumerate(e_scores[:6]):
            self.screen.blit(self.font_body.render(f"{i + 1}. {e['score']:,} ({e['distance']}m)", True, TEXT_PRIMARY), (card.x + 370, card.y + 118 + i * 34))

        self._draw_button("BACK TO MENU", pygame.Rect(card.centerx - 120, card.bottom - 70, 240, 44), True, 0)

    def _draw_settings(self) -> None:
        self._draw_arena(0, 0)
        card = pygame.Rect(WINDOW_WIDTH // 2 - 240, 62, 480, 476)
        self._draw_panel(card, border_color=ACCENT_MAGENTA)
        head = self.font_heading.render("SETTINGS", True, ACCENT_MAGENTA)
        self.screen.blit(head, (card.centerx - head.get_width() // 2, card.y + 22))
        labels = [
            f"SOUND FX: {'ON' if self.settings.get('sound', True) else 'OFF'}",
            f"SFX VOLUME:  <  {int(self.settings.get('sfx_volume', 80))}%  >",
            f"MUSIC: {'ON' if self.settings.get('music', True) else 'OFF'}",
            f"MUSIC VOLUME:  <  {int(self.settings.get('music_volume', 60))}%  >",
            f"SCREEN SHAKE: {'ON' if self.settings.get('shake', True) else 'OFF'}",
            "BACK TO MENU",
        ]
        for i, lbl in enumerate(labels):
            self._draw_button(lbl, pygame.Rect(card.centerx - 165, card.y + 82 + i * 60, 330, 44), i == self.settings_index, i)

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
            self._draw_arena(ox, oy)
            for orb in self.engine.orbs:
                pygame.draw.circle(self.screen, ACCENT_GOLD, (int(orb.x) + ox, int(orb.y) + oy), int(orb.radius))
                pygame.draw.circle(self.screen, (255, 250, 210), (int(orb.x) + ox, int(orb.y) + oy), 5)
            for obs in self.engine.obstacles:
                self._draw_obstacle(obs, ox, oy)
            self._draw_player(ox, oy)
            for p in self.particles:
                r = max(1, int(p.size * (p.life / p.max_life)))
                pygame.draw.circle(self.screen, p.color, (int(p.x) + ox, int(p.y) + oy), r)
            for pop in self.popups:
                s = self.font_small.render(pop.text, True, pop.color)
                self.screen.blit(s, (int(pop.x - s.get_width() // 2), int(pop.y)))
            self._draw_hud()

            if self.state == "paused":
                self._draw_overlay("PAUSED", ACCENT_CYAN, ["RESUME", "RESTART", "MAIN MENU"], self.pause_index)
            elif self.state == "sector_clear":
                stats = [f"Score: {self.engine.score:,}   Orbs: {self.engine.orbs_collected}"]
                self._draw_overlay(f"SECTOR {self.engine.sector_number} CLEAR!", ACCENT_GREEN, ["NEXT SECTOR"], 0, stats=stats)
            elif self.state == "gameover":
                title = "CAMPAIGN COMPLETE!" if self.engine.campaign_complete else "CRASHED!"
                col = ACCENT_GREEN if self.engine.campaign_complete else ACCENT_RED
                stats = [
                    f"Score: {self.engine.score:,}   Distance: {int(self.engine.distance)}m",
                    f"Orbs: {self.engine.orbs_collected}   Smashed: {self.engine.smashed}   Max Combo: {self.engine.max_combo}",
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
