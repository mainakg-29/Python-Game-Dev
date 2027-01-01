"""Astro-Drift UI shell (Milestone 1: Tactical theme, Fullscreen, Menus, Campaign Select, Hangar)."""

from __future__ import annotations

import math
import random
import sys
from dataclasses import dataclass

import pygame

from .audio import SoundManager
from .constants import (
    AMBER,
    BG_SPACE,
    BG_STAR_BRIGHT,
    BG_STAR_DIM,
    BORDER_LOCKED,
    BORDER_SLATE,
    CHAPTERS,
    FPS,
    HANGAR_UPGRADES,
    HAZARD_RED,
    OK_GREEN,
    PLATE_ACTIVE,
    PLATE_DARK,
    PLATE_LOCKED,
    PLATE_MID,
    SHIELD_BLUE,
    TEXT_LOCKED,
    TEXT_MAIN,
    TEXT_MUTED,
    VIRTUAL_H,
    VIRTUAL_W,
    upgrade_cost,
)
from .engine import AstroEngine
from .storage import DEFAULT_KEYS, DEFAULT_PAD, load_data, save_data


def _assign_binding(mapping: dict[str, int], action: str, new_value: int) -> None:
    old_value = mapping[action]
    for other, val in mapping.items():
        if other != action and val == new_value:
            mapping[other] = old_value
            break
    mapping[action] = new_value


def _pad_name(btn: int) -> str:
    return {0: "A", 1: "B", 2: "X", 3: "Y", 4: "LB", 5: "RB", 6: "BACK", 7: "START"}.get(btn, f"BTN {btn}")


@dataclass
class Star:
    x: float
    y: float
    speed: float
    size: int
    bright: bool


class AstroDriftApp:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("ASTRO-DRIFT")

        self.data = load_data()
        self.settings = self.data["settings"]
        self.progress = self.data["progress"]
        self.controls: dict[str, int] = dict(DEFAULT_KEYS)
        self.controls.update(self.data.get("controls", {}))
        self.pad_controls: dict[str, int] = dict(DEFAULT_PAD)
        self.pad_controls.update(self.data.get("pad_controls", {}))

        self.fullscreen = bool(self.settings.get("fullscreen", True))
        self.display = self._create_display()
        self.canvas = pygame.Surface((VIRTUAL_W, VIRTUAL_H))
        self.clock = pygame.time.Clock()

        self.sound = SoundManager(
            enabled=bool(self.settings.get("sound", True)),
            music_enabled=bool(self.settings.get("music", True)),
            sfx_volume=int(self.settings.get("sfx_volume", 80)),
            music_volume=int(self.settings.get("music_volume", 55)),
        )

        # Distinct sharp tactical sans font (different from previous games)
        self.font_title = self._load_font(56, bold=True)
        self.font_head = self._load_font(30, bold=True)
        self.font_ui = self._load_font(20, bold=True)
        self.font_body = self._load_font(16, bold=False)
        self.font_small = self._load_font(13, bold=True)

        self.stars = [
            Star(
                x=random.uniform(0, VIRTUAL_W),
                y=random.uniform(0, VIRTUAL_H),
                speed=random.uniform(14, 72),
                size=random.choice([1, 1, 2, 2]),
                bright=random.random() < 0.35,
            )
            for _ in range(110)
        ]

        # States: menu, campaign, hangar, controls, settings, playing, paused, gameover
        self.state = "menu"
        self.menu_index = 0
        self.chapter_index = 0
        self.hangar_index = 0
        self.settings_index = 0
        self.controls_index = 0
        self.pause_index = 0
        self.gameover_index = 0
        self.rebinding_action: str | None = None
        self.rebinding_pad_action: str | None = None

        self.engine = AstroEngine(chapter_id=1, upgrades=self.progress["upgrades"])
        self.particles: list[tuple[float, float, float, float, float, tuple[int, int, int], float]] = []
        self.shake_timer = 0.0
        self.shake_mag = 0.0
        self.scrap_banked = False
        self.active_chapter_id = 1
        self.active_endless = False

        self.anim_time = 0.0
        self._buttons: list[tuple[pygame.Rect, str, int]] = []
        self.running = True
        self._init_joysticks()

    def _create_display(self) -> pygame.Surface:
        if self.fullscreen:
            return pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        return pygame.display.set_mode((VIRTUAL_W, VIRTUAL_H), pygame.RESIZABLE)

    def _toggle_fullscreen(self) -> None:
        self.fullscreen = not self.fullscreen
        self.settings["fullscreen"] = self.fullscreen
        save_data(self.data)
        self.display = self._create_display()
        self.sound.play("select")

    def _screen_to_virtual(self, pos: tuple[int, int]) -> tuple[int, int]:
        dw, dh = self.display.get_size()
        return (int(pos[0] * VIRTUAL_W / max(1, dw)), int(pos[1] * VIRTUAL_H / max(1, dh)))

    def _init_joysticks(self) -> None:
        pygame.joystick.init()
        self.joysticks: list[pygame.joystick.Joystick] = [
            pygame.joystick.Joystick(i) for i in range(pygame.joystick.get_count())
        ]

    def _load_font(self, size: int, bold: bool = False) -> pygame.font.Font:
        for name in ("lucidaconsole", "tahoma", "verdana", "arial", "dejavusans"):
            path = pygame.font.match_font(name, bold=bold)
            if path:
                return pygame.font.Font(path, size)
        return pygame.font.Font(None, size)

    def _draw_plate(
        self,
        rect: pygame.Rect,
        fill: tuple[int, int, int] = PLATE_DARK,
        border: tuple[int, int, int] = BORDER_SLATE,
        brackets: bool = False,
    ) -> None:
        """Draw a matte, sharp-edged retro-industrial tactical plate (no glassy blur)."""
        pygame.draw.rect(self.canvas, fill, rect)
        pygame.draw.rect(self.canvas, border, rect, width=2)
        if brackets:
            b = 12
            for cx, cy, dx, dy in [
                (rect.left, rect.top, 1, 1),
                (rect.right - 1, rect.top, -1, 1),
                (rect.left, rect.bottom - 1, 1, -1),
                (rect.right - 1, rect.bottom - 1, -1, -1),
            ]:
                pygame.draw.line(self.canvas, AMBER, (cx, cy), (cx + dx * b, cy), 3)
                pygame.draw.line(self.canvas, AMBER, (cx, cy), (cx, cy + dy * b), 3)

    def _draw_button(
        self,
        label: str,
        rect: pygame.Rect,
        selected: bool,
        tag: str,
        idx: int,
        enabled: bool = True,
    ) -> None:
        self._buttons.append((rect, tag, idx))
        mpos = self._screen_to_virtual(pygame.mouse.get_pos())
        hover = enabled and rect.collidepoint(mpos)
        active = enabled and (selected or hover)
        fill = PLATE_ACTIVE if active else (PLATE_MID if enabled else PLATE_LOCKED)
        border = AMBER if active else (BORDER_SLATE if enabled else BORDER_LOCKED)
        self._draw_plate(rect, fill=fill, border=border, brackets=active)
        if active:
            pygame.draw.rect(self.canvas, AMBER, (rect.x + 2, rect.y + 2, 5, rect.height - 4))
        tcol = AMBER if active else (TEXT_MAIN if enabled else TEXT_LOCKED)
        surf = self.font_ui.render(label, True, tcol)
        self.canvas.blit(surf, (rect.centerx - surf.get_width() // 2, rect.centery - surf.get_height() // 2))

    def _draw_hero_ship(self, cx: int, cy: int) -> None:
        """Animated geometric spaceship silhouette on the left side of the Main Menu (matching sketch)."""
        bob = math.sin(self.anim_time * 1.6) * 14.0
        tilt = math.sin(self.anim_time * 0.9) * 0.05
        sx, sy = cx, cy + bob

        def rot(px: float, py: float) -> tuple[float, float]:
            c, s = math.cos(tilt), math.sin(tilt)
            return (sx + px * c - py * s, sy + px * s + py * c)

        # Thruster exhaust plume
        flicker = 18 + 14 * math.sin(self.anim_time * 24.0)
        plume = [rot(-128, -22), rot(-128 - flicker * 2.2, 0), rot(-128, 22)]
        pygame.draw.polygon(self.canvas, AMBER, plume)
        inner = [rot(-128, -11), rot(-128 - flicker * 1.3, 0), rot(-128, 11)]
        pygame.draw.polygon(self.canvas, TEXT_MAIN, inner)

        # Main delta hull (sharp retro-industrial ship)
        hull = [rot(135, 0), rot(-120, -96), rot(-92, 0), rot(-120, 96)]
        pygame.draw.polygon(self.canvas, PLATE_MID, hull)
        pygame.draw.polygon(self.canvas, TEXT_MAIN, hull, width=3)

        # Tactical amber wing stripes
        stripe_top = [rot(52, -26), rot(-96, -78), rot(-82, -52), rot(34, -14)]
        stripe_bot = [rot(52, 26), rot(-96, 78), rot(-82, 52), rot(34, 14)]
        pygame.draw.polygon(self.canvas, AMBER, stripe_top)
        pygame.draw.polygon(self.canvas, AMBER, stripe_bot)

        # Cockpit canopy
        cockpit = [rot(48, 0), rot(-12, -16), rot(-28, 0), rot(-12, 16)]
        pygame.draw.polygon(self.canvas, SHIELD_BLUE, cockpit)
        pygame.draw.polygon(self.canvas, TEXT_MAIN, cockpit, width=2)

    def _draw_bg(self) -> None:
        if self.state in ("playing", "paused", "chapter_clear", "gameover") and not self.active_endless:
            ch = CHAPTERS[max(0, min(len(CHAPTERS) - 1, self.active_chapter_id - 1))]
            bg_col: tuple[int, int, int] = ch.get("bg", BG_SPACE)  # type: ignore[assignment]
            accent: tuple[int, int, int] = ch.get("accent", AMBER)  # type: ignore[assignment]
            self.canvas.fill(bg_col)
            # Subtle chapter-specific tactical planet/ring silhouette
            if self.active_chapter_id == 6:
                pygame.draw.circle(self.canvas, accent, (VIRTUAL_W // 2, VIRTUAL_H // 2), 210, width=2)
                pygame.draw.circle(self.canvas, (28, 22, 14), (VIRTUAL_W // 2, VIRTUAL_H // 2), 110)
            else:
                pygame.draw.circle(self.canvas, tuple(min(255, c + 14) for c in bg_col), (VIRTUAL_W - 220, 180), 130 + self.active_chapter_id * 14)
        else:
            self.canvas.fill(BG_SPACE)
        for st in self.stars:
            col = BG_STAR_BRIGHT if st.bright else BG_STAR_DIM
            pygame.draw.rect(self.canvas, col, (int(st.x), int(st.y), st.size, st.size))

    def _draw_menu(self) -> None:
        # Left side: live spaceship + title tag
        self._draw_hero_ship(360, VIRTUAL_H // 2 + 10)
        title = self.font_title.render("ASTRO-DRIFT", True, TEXT_MAIN)
        self.canvas.blit(title, (150, 74))
        pygame.draw.rect(self.canvas, AMBER, (150, 140, 220, 4))
        sub = self.font_small.render("TACTICAL DEEP-SPACE SHOOTER  •  M1 SHELL", True, TEXT_MUTED)
        self.canvas.blit(sub, (150, 154))

        # Right side: vertical button stack (matching sketch!)
        items = ["CAMPAIGN", "ENDLESS", "CONTROLS", "SETTINGS", "QUIT"]
        bx, bw, bh = 790, 320, 56
        start_y = 196
        for i, lbl in enumerate(items):
            self._draw_button(lbl, pygame.Rect(bx, start_y + i * 74, bw, bh), i == self.menu_index, "menu", i)

        # Subtle bottom status line
        mode_tag = "FULLSCREEN [F11]" if self.fullscreen else "WINDOWED [F11]"
        self.canvas.blit(
            self.font_small.render(f"SCRAP: {self.progress['credits']}   •   {mode_tag}", True, TEXT_MUTED),
            (150, VIRTUAL_H - 46),
        )

    def _draw_campaign(self) -> None:
        # Header
        self.canvas.blit(self.font_head.render("CAMPAIGN", True, TEXT_MAIN), (64, 42))
        pygame.draw.rect(self.canvas, AMBER, (64, 82, 180, 3))
        self.canvas.blit(
            self.font_ui.render(f"SCRAP: {self.progress['credits']}", True, AMBER),
            (VIRTUAL_W - 240, 48),
        )

        unlocked = int(self.progress.get("unlocked_chapter", 1))
        completed = set(self.progress.get("completed_chapters", []))

        # Horizontal row of chapter cards (matching sketch!)
        card_w, card_h, gap = 180, 238, 18
        total_w = len(CHAPTERS) * card_w + (len(CHAPTERS) - 1) * gap
        sx = (VIRTUAL_W - total_w) // 2
        cy = 152

        for i, ch in enumerate(CHAPTERS):
            ch_id = int(ch["id"])
            is_unlocked = ch_id <= unlocked
            is_done = ch_id in completed
            is_sel = i == self.chapter_index
            rect = pygame.Rect(sx + i * (card_w + gap), cy, card_w, card_h)
            self._buttons.append((rect, "chapter", i))

            fill = PLATE_ACTIVE if (is_sel and is_unlocked) else (PLATE_MID if is_unlocked else PLATE_LOCKED)
            border = AMBER if is_sel else (OK_GREEN if is_done else (BORDER_SLATE if is_unlocked else BORDER_LOCKED))
            self._draw_plate(rect, fill=fill, border=border, brackets=is_sel)

            self.canvas.blit(
                self.font_small.render(str(ch["code"]), True, AMBER if is_unlocked else TEXT_LOCKED),
                (rect.x + 14, rect.y + 14),
            )
            title_col = TEXT_MAIN if is_unlocked else TEXT_LOCKED
            # Split title across two lines cleanly
            words = str(ch["title"]).split()
            for wi, w in enumerate(words[:2]):
                self.canvas.blit(self.font_ui.render(w, True, title_col), (rect.x + 14, rect.y + 52 + wi * 26))

            if is_done:
                self.canvas.blit(self.font_small.render("CLEARED", True, OK_GREEN), (rect.x + 14, rect.bottom - 34))
            elif is_unlocked:
                self.canvas.blit(self.font_small.render(f"{ch['waves']} WAVES", True, TEXT_MUTED), (rect.x + 14, rect.bottom - 34))
            else:
                # Simple geometric padlock icon
                lx, ly = rect.centerx, rect.centery + 26
                pygame.draw.arc(self.canvas, TEXT_LOCKED, (lx - 10, ly - 18, 20, 20), 0, math.pi, 3)
                pygame.draw.rect(self.canvas, TEXT_LOCKED, (lx - 14, ly - 6, 28, 22), width=2)
                self.canvas.blit(self.font_small.render("LOCKED", True, TEXT_LOCKED), (rect.x + 14, rect.bottom - 34))

        # Bottom mission briefing bar (matching sketch!)
        sel = CHAPTERS[self.chapter_index]
        sel_unlocked = int(sel["id"]) <= unlocked
        bar = pygame.Rect(64, 446, VIRTUAL_W - 128, 196)
        self._draw_plate(bar, fill=PLATE_DARK, border=AMBER if sel_unlocked else BORDER_LOCKED, brackets=True)

        self.canvas.blit(
            self.font_head.render(str(sel["title"]), True, AMBER if sel_unlocked else TEXT_LOCKED),
            (bar.x + 28, bar.y + 22),
        )
        self.canvas.blit(
            self.font_body.render(str(sel["brief"]), True, TEXT_MAIN if sel_unlocked else TEXT_LOCKED),
            (bar.x + 28, bar.y + 68),
        )
        self.canvas.blit(
            self.font_small.render(f"BOSS: {sel['boss']}   •   REWARD: {sel['reward']} SCRAP", True, TEXT_MUTED),
            (bar.x + 28, bar.y + 104),
        )

        # Action buttons inside briefing bar
        self._draw_button("BACK", pygame.Rect(bar.x + 28, bar.bottom - 62, 140, 44), False, "camp_back", 0)
        self._draw_button("HANGAR", pygame.Rect(bar.right - 410, bar.bottom - 62, 180, 44), False, "open_hangar", 0)
        self._draw_button(
            "LAUNCH" if sel_unlocked else "LOCKED",
            pygame.Rect(bar.right - 210, bar.bottom - 62, 180, 44),
            sel_unlocked,
            "launch_chapter",
            0,
            enabled=sel_unlocked,
        )

    def _draw_hangar(self) -> None:
        self.canvas.blit(self.font_head.render("HANGAR", True, TEXT_MAIN), (64, 42))
        pygame.draw.rect(self.canvas, AMBER, (64, 82, 160, 3))
        self.canvas.blit(
            self.font_ui.render(f"AVAILABLE SCRAP: {self.progress['credits']}", True, AMBER),
            (VIRTUAL_W - 340, 48),
        )

        upgrades = self.progress["upgrades"]
        y = 148
        for i, item in enumerate(HANGAR_UPGRADES):
            key = str(item["key"])
            rank = int(upgrades.get(key, 0))
            max_r = int(item["max_rank"])
            cost = upgrade_cost(int(item["base_cost"]), rank)
            is_max = rank >= max_r
            can_buy = (not is_max) and int(self.progress["credits"]) >= cost

            row = pygame.Rect(140, y, VIRTUAL_W - 280, 96)
            self._draw_plate(row, fill=PLATE_ACTIVE if i == self.hangar_index else PLATE_MID, border=AMBER if i == self.hangar_index else BORDER_SLATE)
            self.canvas.blit(self.font_ui.render(str(item["name"]), True, TEXT_MAIN), (row.x + 26, row.y + 18))
            self.canvas.blit(self.font_body.render(str(item["desc"]), True, TEXT_MUTED), (row.x + 26, row.y + 52))

            # Rank pips
            for r in range(max_r):
                px = row.x + 470 + r * 34
                col = AMBER if r < rank else BORDER_LOCKED
                pygame.draw.rect(self.canvas, col, (px, row.y + 38, 24, 18))

            btn_lbl = "MAXED" if is_max else f"BUY ({cost})"
            self._draw_button(btn_lbl, pygame.Rect(row.right - 200, row.y + 24, 174, 48), i == self.hangar_index, "buy_upg", i, enabled=can_buy)
            y += 116

        self._draw_button("BACK TO CAMPAIGN", pygame.Rect(140, VIRTUAL_H - 96, 260, 48), False, "hangar_back", 0)

    def _draw_settings(self) -> None:
        card = pygame.Rect(VIRTUAL_W // 2 - 280, 100, 560, 520)
        self._draw_plate(card, fill=PLATE_DARK, border=BORDER_SLATE, brackets=True)
        self.canvas.blit(self.font_head.render("SETTINGS", True, TEXT_MAIN), (card.x + 36, card.y + 28))
        labels = [
            f"DISPLAY: {'FULLSCREEN' if self.fullscreen else 'WINDOWED'}",
            f"SOUND FX: {'ON' if self.settings.get('sound', True) else 'OFF'}",
            f"SFX VOLUME:  <  {int(self.settings.get('sfx_volume', 80))}%  >",
            f"MUSIC: {'ON' if self.settings.get('music', True) else 'OFF'}",
            f"MUSIC VOLUME:  <  {int(self.settings.get('music_volume', 55))}%  >",
            "BACK TO MENU",
        ]
        for i, lbl in enumerate(labels):
            self._draw_button(lbl, pygame.Rect(card.x + 60, card.y + 92 + i * 66, 440, 48), i == self.settings_index, "setting", i)

    def _draw_controls(self) -> None:
        card = pygame.Rect(VIRTUAL_W // 2 - 410, 52, 820, 616)
        self._draw_plate(card, fill=PLATE_DARK, border=BORDER_SLATE, brackets=True)
        self.canvas.blit(self.font_head.render("CONTROLS", True, TEXT_MAIN), (card.x + 36, card.y + 22))
        hint = (
            "Press any key (ESC cancels)"
            if self.rebinding_action
            else ("Press any controller button (ESC cancels)" if self.rebinding_pad_action else "Click/ENTER = Keyboard  •  Gamepad A = Controller")
        )
        self.canvas.blit(self.font_small.render(hint, True, AMBER if (self.rebinding_action or self.rebinding_pad_action) else TEXT_MUTED), (card.x + 36, card.y + 62))

        rows = [
            ("up", "Move Up", "Left Stick / D-Pad"),
            ("down", "Move Down", "Left Stick / D-Pad"),
            ("left", "Move Left", "Left Stick / D-Pad"),
            ("right", "Move Right", "Left Stick / D-Pad"),
            ("fire", "Fire Weapon", ""),
            ("dash", "Dash Shield", ""),
            ("weapon", "Cycle Weapon", ""),
            ("pause", "Pause / Back", ""),
        ]
        y = card.y + 98
        for i, (act, desc, fixed_pad) in enumerate(rows):
            kname = "PRESS KEY..." if self.rebinding_action == act else pygame.key.name(self.controls[act]).upper()
            pname = fixed_pad if fixed_pad else ("PRESS BTN..." if self.rebinding_pad_action == act else _pad_name(self.pad_controls[act]))
            r = pygame.Rect(card.x + 36, y, card.width - 72, 46)
            self._buttons.append((r, "ctrl", i))
            active = i == self.controls_index
            self._draw_plate(r, fill=PLATE_ACTIVE if active else PLATE_MID, border=AMBER if active else BORDER_SLATE)
            self.canvas.blit(self.font_body.render(desc, True, TEXT_MAIN), (r.x + 16, r.y + 13))
            self.canvas.blit(self.font_ui.render(kname, True, AMBER), (r.x + 280, r.y + 11))
            self.canvas.blit(self.font_ui.render(pname, True, SHIELD_BLUE), (r.x + 510, r.y + 11))
            y += 54

        self._draw_button("RESET DEFAULTS", pygame.Rect(card.centerx - 250, card.bottom - 66, 230, 44), self.controls_index == len(rows), "ctrl_reset", 0)
        self._draw_button("BACK TO MENU", pygame.Rect(card.centerx + 20, card.bottom - 66, 230, 44), self.controls_index == len(rows) + 1, "ctrl_back", 0)

    def _start_mission(self, chapter_id: int, endless: bool = False) -> None:
        self.active_chapter_id = chapter_id
        self.active_endless = endless
        self.engine = AstroEngine(chapter_id=chapter_id, upgrades=self.progress["upgrades"], endless=endless)
        self.particles.clear()
        self.shake_timer = 0.0
        self.scrap_banked = False
        self.state = "playing"
        self.sound.play("select")

    def _bank_scrap_once(self) -> None:
        if not self.scrap_banked and self.engine.scrap_earned > 0:
            self.progress["credits"] = int(self.progress["credits"]) + int(self.engine.scrap_earned)
            save_data(self.data)
            self.scrap_banked = True

    def _spawn_burst(self, x: float, y: float, color: tuple[int, int, int], count: int = 12, speed: float = 190.0) -> None:
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            mag = random.uniform(speed * 0.2, speed)
            self.particles.append((x, y, math.cos(ang) * mag, math.sin(ang) * mag, random.uniform(0.2, 0.55), color, random.uniform(2.0, 5.0)))

    def _consume_sim_events(self) -> None:
        for evt in self.engine.pop_events():
            if evt.sound:
                self.sound.play(evt.sound)
            if evt.shake > 0:
                self.shake_mag = max(self.shake_mag, evt.shake)
                self.shake_timer = 0.16
            if evt.kind == "explode":
                self._spawn_burst(evt.x, evt.y, AMBER, count=14, speed=220.0)
            elif evt.kind == "shield_hit":
                self._spawn_burst(evt.x, evt.y, SHIELD_BLUE, count=10, speed=180.0)
            elif evt.kind == "hit":
                self._spawn_burst(evt.x, evt.y, HAZARD_RED, count=12, speed=200.0)
            elif evt.kind == "dash":
                self._spawn_burst(evt.x, evt.y, SHIELD_BLUE, count=8, speed=140.0)
            elif evt.kind == "chapter_clear":
                self._bank_scrap_once()
                comp = set(self.progress.get("completed_chapters", []))
                comp.add(self.active_chapter_id)
                self.progress["completed_chapters"] = sorted(comp)
                if self.active_chapter_id >= int(self.progress.get("unlocked_chapter", 1)) and self.active_chapter_id < len(CHAPTERS):
                    self.progress["unlocked_chapter"] = self.active_chapter_id + 1
                save_data(self.data)
                self.gameover_index = 0
                self.state = "chapter_clear"
            elif evt.kind == "game_over":
                self._spawn_burst(evt.x, evt.y, AMBER, count=26, speed=280.0)
                self._bank_scrap_once()
                self.gameover_index = 0
                self.state = "gameover"

    def _draw_playing(self) -> None:
        ox = int(random.uniform(-self.shake_mag, self.shake_mag)) if self.shake_timer > 0 else 0
        oy = int(random.uniform(-self.shake_mag, self.shake_mag)) if self.shake_timer > 0 else 0

        # Round scrap pickups
        for s in self.engine.scraps:
            pygame.draw.circle(self.canvas, AMBER, (int(s.x) + ox, int(s.y) + oy), 6)
            pygame.draw.circle(self.canvas, TEXT_MAIN, (int(s.x) + ox, int(s.y) + oy), 2)

        # Temporary mid-run power-ups
        for pu in self.engine.powerups:
            col = OK_GREEN if pu.kind == "repair" else AMBER
            px, py = int(pu.x) + ox, int(pu.y) + oy
            pygame.draw.rect(self.canvas, PLATE_DARK, (px - 10, py - 10, 20, 20))
            pygame.draw.rect(self.canvas, col, (px - 10, py - 10, 20, 20), width=2)
            if pu.kind == "repair":
                pygame.draw.line(self.canvas, col, (px - 5, py), (px + 5, py), 3)
                pygame.draw.line(self.canvas, col, (px, py - 5), (px, py + 5), 3)
            else:
                pygame.draw.circle(self.canvas, col, (px, py), 4)

        # Asteroids
        for a in self.engine.asteroids:
            ca, sa = math.cos(a.angle), math.sin(a.angle)
            pts = [(a.x + px * ca - py * sa + ox, a.y + px * sa + py * ca + oy) for px, py in a.points]
            pygame.draw.polygon(self.canvas, PLATE_MID, pts)
            pygame.draw.polygon(self.canvas, BORDER_SLATE, pts, width=2)

        # Enemy ships (scout, turret, interceptor)
        for e in self.engine.enemies:
            ca, sa = math.cos(e.angle), math.sin(e.angle)
            ex, ey = e.x + ox, e.y + oy
            if e.kind == "turret":
                pygame.draw.rect(self.canvas, PLATE_DARK, (int(ex - 20), int(ey - 20), 40, 40))
                pygame.draw.rect(self.canvas, HAZARD_RED, (int(ex - 20), int(ey - 20), 40, 40), width=3)
                pygame.draw.circle(self.canvas, AMBER, (int(ex), int(ey)), 8)
                # Mini armor bar above Turret Barge
                pct = max(0.0, e.hp / max(1.0, e.max_hp))
                pygame.draw.rect(self.canvas, PLATE_DARK, (int(ex - 20), int(ey - 30), 40, 5))
                pygame.draw.rect(self.canvas, AMBER, (int(ex - 20), int(ey - 30), int(40 * pct), 5))
            elif e.kind == "interceptor":
                pts = [(ex + 18 * ca, ey + 18 * sa), (ex - 14 * ca - 10 * sa, ey - 14 * sa + 10 * ca), (ex - 14 * ca + 10 * sa, ey - 14 * sa - 10 * ca)]
                pygame.draw.polygon(self.canvas, HAZARD_RED, pts)
            else:
                pts = [(ex + 18 * ca, ey + 18 * sa), (ex - 14 * ca - 14 * sa, ey - 14 * sa + 14 * ca), (ex - 8 * ca, ey - 8 * sa), (ex - 14 * ca + 14 * sa, ey - 14 * sa - 14 * ca)]
                pygame.draw.polygon(self.canvas, PLATE_MID, pts)
                pygame.draw.polygon(self.canvas, HAZARD_RED, pts, width=2)

        # Boss ship + dramatic top-center HP bar
        if self.engine.boss is not None:
            boss = self.engine.boss
            bx, by = int(boss.x) + ox, int(boss.y) + oy
            pts = [(bx, by + 44), (bx + 62, by - 12), (bx + 36, by - 40), (bx - 36, by - 40), (bx - 62, by - 12)]
            pygame.draw.polygon(self.canvas, PLATE_DARK, pts)
            pygame.draw.polygon(self.canvas, HAZARD_RED, pts, width=3)
            pygame.draw.circle(self.canvas, AMBER, (bx, by - 6), 16)
            pygame.draw.circle(self.canvas, TEXT_MAIN, (bx, by - 6), 6)

            bw = 460
            bar_x = VIRTUAL_W // 2 - bw // 2
            bpct = max(0.0, boss.hp / max(1.0, boss.max_hp))
            pygame.draw.rect(self.canvas, PLATE_DARK, (bar_x, 78, bw, 18))
            pygame.draw.rect(self.canvas, HAZARD_RED, (bar_x, 78, int(bw * bpct), 18))
            pygame.draw.rect(self.canvas, AMBER, (bar_x, 78, bw, 18), width=2)
            blbl = self.font_small.render(boss.name, True, AMBER)
            self.canvas.blit(blbl, (VIRTUAL_W // 2 - blbl.get_width() // 2, 58))

        # Enemy bullets
        for eb in self.engine.enemy_bullets:
            pygame.draw.circle(self.canvas, HAZARD_RED, (int(eb.x) + ox, int(eb.y) + oy), int(eb.radius))
            pygame.draw.circle(self.canvas, TEXT_MAIN, (int(eb.x) + ox, int(eb.y) + oy), 2)

        # Player bullets (color-coded by weapon)
        wcolors = {"pulse": AMBER, "spread": (255, 220, 100)}
        for b in self.engine.bullets:
            bc = wcolors.get(b.kind, AMBER)
            pygame.draw.circle(self.canvas, bc, (int(b.x) + ox, int(b.y) + oy), int(b.radius))
            pygame.draw.circle(self.canvas, TEXT_MAIN, (int(b.x) + ox, int(b.y) + oy), 2)

        # Player ship
        if not self.engine.game_over and not (self.engine.hit_flash > 0 and int(self.anim_time * 18) % 2 == 0):
            ca, sa = math.cos(self.engine.angle), math.sin(self.engine.angle)
            sx, sy = self.engine.px + ox, self.engine.py + oy

            def rpt(px: float, py: float) -> tuple[float, float]:
                return (sx + px * ca - py * sa, sy + px * sa + py * ca)

            hull = [rpt(22, 0), rpt(-16, -15), rpt(-10, 0), rpt(-16, 15)]
            pygame.draw.polygon(self.canvas, PLATE_MID, hull)
            pygame.draw.polygon(self.canvas, TEXT_MAIN, hull, width=2)
            pygame.draw.polygon(self.canvas, AMBER, [rpt(8, 0), rpt(-10, -7), rpt(-10, 7)])

            # Dash energy shield ring
            if self.engine.shield_active:
                pygame.draw.circle(self.canvas, SHIELD_BLUE, (int(sx), int(sy)), 30, width=3)

        # Particles
        for px, py, _, _, life, col, sz in self.particles:
            pygame.draw.rect(self.canvas, col, (int(px) + ox, int(py) + oy, max(2, int(sz)), max(2, int(sz))))

        # Tactical HUD (top bar)
        hp_pct = max(0.0, self.engine.hp / self.engine.max_hp)
        pygame.draw.rect(self.canvas, PLATE_DARK, (24, 20, 220, 18))
        pygame.draw.rect(self.canvas, OK_GREEN if hp_pct > 0.35 else HAZARD_RED, (24, 20, int(220 * hp_pct), 18))
        pygame.draw.rect(self.canvas, BORDER_SLATE, (24, 20, 220, 18), width=2)
        self.canvas.blit(self.font_small.render(f"HULL {int(self.engine.hp)}/{int(self.engine.max_hp)}", True, TEXT_MAIN), (24, 44))

        d_pct = 1.0 if self.engine.dash_cooldown <= 0 else max(0.0, 1.0 - self.engine.dash_cooldown / self.engine.dash_cooldown_max)
        d_col = SHIELD_BLUE if (self.engine.shield_active or self.engine.dash_cooldown <= 0) else TEXT_MUTED
        pygame.draw.rect(self.canvas, PLATE_DARK, (268, 20, 160, 18))
        pygame.draw.rect(self.canvas, d_col, (268, 20, int(160 * d_pct), 18))
        pygame.draw.rect(self.canvas, BORDER_SLATE, (268, 20, 160, 18), width=2)
        self.canvas.blit(self.font_small.render("SHIELD DASH [SHIFT]", True, d_col), (268, 44))

        self.canvas.blit(self.font_ui.render(f"SCORE: {self.engine.score:,}", True, TEXT_MAIN), (VIRTUAL_W - 260, 18))
        self.canvas.blit(self.font_small.render(f"SCRAP +{self.engine.scrap_earned}  •  WAVE {self.engine.wave}", True, AMBER), (VIRTUAL_W - 260, 46))
        oc_tag = " [OVERCHARGE!]" if self.engine.overcharge_timer > 0 else ""
        self.canvas.blit(self.font_small.render(f"WEAPON [E]: {self.engine.weapon.upper()}{oc_tag}", True, AMBER if self.engine.weapon == "spread" else TEXT_MAIN), (456, 22))

    def _draw_overlay(self, title: str, color: tuple[int, int, int], buttons: list[tuple[str, str]], selected: int, stats: list[str] | None = None) -> None:
        dim = pygame.Surface((VIRTUAL_W, VIRTUAL_H), pygame.SRCALPHA)
        dim.fill((6, 7, 10, 190))
        self.canvas.blit(dim, (0, 0))
        card = pygame.Rect(VIRTUAL_W // 2 - 230, VIRTUAL_H // 2 - 170, 460, 340)
        self._draw_plate(card, fill=PLATE_DARK, border=color, brackets=True)
        head = self.font_head.render(title, True, color)
        self.canvas.blit(head, (card.centerx - head.get_width() // 2, card.y + 28))
        by = card.y + 84
        if stats:
            for s in stats:
                surf = self.font_body.render(s, True, TEXT_MAIN)
                self.canvas.blit(surf, (card.centerx - surf.get_width() // 2, by))
                by += 26
            by += 12
        for i, (lbl, tag) in enumerate(buttons):
            self._draw_button(lbl, pygame.Rect(card.centerx - 135, by + i * 58, 270, 46), i == selected, tag, i)

    def _draw_mission_preview(self) -> None:
        self._draw_playing()

    def _handle_click(self, pos: tuple[int, int], button: int) -> None:
        vpos = self._screen_to_virtual(pos)
        for rect, tag, idx in self._buttons:
            if not rect.collidepoint(vpos):
                continue
            if tag == "menu":
                self._activate_menu(idx)
            elif tag == "chapter":
                self.chapter_index = idx
                self.sound.play("nav")
            elif tag == "camp_back":
                self.state = "menu"
                self.sound.play("select")
            elif tag == "open_hangar":
                self.hangar_index = 0
                self.state = "hangar"
                self.sound.play("select")
            elif tag == "launch_chapter":
                self._launch_selected_chapter()
            elif tag == "buy_upg":
                self._buy_upgrade(idx)
            elif tag == "hangar_back":
                self.state = "campaign"
                self.sound.play("select")
            elif tag == "setting":
                delta = -1 if (idx in (2, 4) and (button == 3 or vpos[0] < rect.centerx)) else 1
                self._activate_setting(idx, delta)
            elif tag == "ctrl":
                actions = ["up", "down", "left", "right", "fire", "dash", "weapon", "pause"]
                self.rebinding_pad_action = None
                self.rebinding_action = actions[idx]
                self.sound.play("nav")
            elif tag == "ctrl_reset":
                self.controls = dict(DEFAULT_KEYS)
                self.pad_controls = dict(DEFAULT_PAD)
                self.data["controls"] = dict(self.controls)
                self.data["pad_controls"] = dict(self.pad_controls)
                save_data(self.data)
                self.sound.play("select")
            elif tag == "ctrl_back":
                self.rebinding_action = self.rebinding_pad_action = None
                self.state = "menu"
                self.sound.play("select")
            elif tag == "preview_back":
                self.state = "campaign"
                self.sound.play("select")
            elif tag == "pause_resume":
                self.state = "playing"
                self.sound.play("select")
            elif tag == "pause_restart":
                self._start_mission(self.active_chapter_id, self.active_endless)
            elif tag == "pause_menu":
                self._bank_scrap_once()
                self.state = "menu" if self.active_endless else "campaign"
                self.sound.play("select")
            elif tag == "go_retry":
                self._start_mission(self.active_chapter_id, self.active_endless)
            elif tag == "go_camp":
                self.state = "menu" if self.active_endless else "campaign"
                self.sound.play("select")
            elif tag == "cc_next":
                nxt = min(len(CHAPTERS), self.active_chapter_id + 1)
                self.chapter_index = nxt - 1
                self._start_mission(nxt, endless=False)
            elif tag == "cc_hangar":
                self.hangar_index = 0
                self.state = "hangar"
                self.sound.play("select")
            elif tag == "cc_camp":
                self.state = "campaign"
                self.sound.play("select")
            break

    def _activate_menu(self, idx: int) -> None:
        if idx == 0:
            self.state = "campaign"
            self.sound.play("select")
        elif idx == 1:
            self._start_mission(1, endless=True)
        elif idx == 2:
            self.state = "controls"
            self.sound.play("select")
        elif idx == 3:
            self.settings_index = 0
            self.state = "settings"
            self.sound.play("select")
        elif idx == 4:
            self.running = False

    def _launch_selected_chapter(self) -> None:
        ch = CHAPTERS[self.chapter_index]
        if int(ch["id"]) <= int(self.progress.get("unlocked_chapter", 1)):
            self._start_mission(int(ch["id"]), endless=False)
        else:
            self.sound.play("locked")

    def _buy_upgrade(self, idx: int) -> None:
        item = HANGAR_UPGRADES[idx]
        key = str(item["key"])
        upgrades = self.progress["upgrades"]
        rank = int(upgrades.get(key, 0))
        cost = upgrade_cost(int(item["base_cost"]), rank)
        if rank < int(item["max_rank"]) and int(self.progress["credits"]) >= cost:
            self.progress["credits"] = int(self.progress["credits"]) - cost
            upgrades[key] = rank + 1
            save_data(self.data)
            self.sound.play("buy")
        else:
            self.sound.play("locked")

    def _activate_setting(self, idx: int, delta: int = 1) -> None:
        if idx == 0:
            self._toggle_fullscreen()
        elif idx == 1:
            self.settings["sound"] = not bool(self.settings.get("sound", True))
            self.sound.set_enabled(bool(self.settings["sound"]))
            save_data(self.data)
            self.sound.play("nav")
        elif idx == 2:
            val = max(0, min(100, int(self.settings.get("sfx_volume", 80)) + delta * 10))
            self.settings["sfx_volume"] = val
            self.sound.set_sfx_volume(val)
            save_data(self.data)
            self.sound.play("nav")
        elif idx == 3:
            self.settings["music"] = not bool(self.settings.get("music", True))
            self.sound.set_music_enabled(bool(self.settings["music"]))
            save_data(self.data)
            self.sound.play("nav")
        elif idx == 4:
            val = max(0, min(100, int(self.settings.get("music_volume", 55)) + delta * 10))
            self.settings["music_volume"] = val
            self.sound.set_music_volume(val)
            save_data(self.data)
            self.sound.play("nav")
        else:
            self.state = "menu"
            self.sound.play("select")

    def _handle_keydown(self, key: int) -> None:
        if key == pygame.K_F11:
            self._toggle_fullscreen()
            return
        if self.state == "menu":
            if key in (pygame.K_UP, pygame.K_w):
                self.menu_index = (self.menu_index - 1) % 5
                self.sound.play("nav")
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.menu_index = (self.menu_index + 1) % 5
                self.sound.play("nav")
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                self._activate_menu(self.menu_index)
            elif key == pygame.K_ESCAPE:
                self.running = False
        elif self.state == "campaign":
            if key in (pygame.K_LEFT, pygame.K_a):
                self.chapter_index = (self.chapter_index - 1) % len(CHAPTERS)
                self.sound.play("nav")
            elif key in (pygame.K_RIGHT, pygame.K_d):
                self.chapter_index = (self.chapter_index + 1) % len(CHAPTERS)
                self.sound.play("nav")
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                self._launch_selected_chapter()
            elif key == pygame.K_h:
                self.state = "hangar"
                self.sound.play("select")
            elif key == pygame.K_ESCAPE:
                self.state = "menu"
                self.sound.play("select")
        elif self.state == "hangar":
            if key in (pygame.K_UP, pygame.K_w):
                self.hangar_index = (self.hangar_index - 1) % len(HANGAR_UPGRADES)
                self.sound.play("nav")
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.hangar_index = (self.hangar_index + 1) % len(HANGAR_UPGRADES)
                self.sound.play("nav")
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                self._buy_upgrade(self.hangar_index)
            elif key == pygame.K_ESCAPE:
                self.state = "campaign"
                self.sound.play("select")
        elif self.state == "settings":
            if key in (pygame.K_UP, pygame.K_w):
                self.settings_index = (self.settings_index - 1) % 6
                self.sound.play("nav")
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.settings_index = (self.settings_index + 1) % 6
                self.sound.play("nav")
            elif key in (pygame.K_LEFT, pygame.K_a):
                self._activate_setting(self.settings_index, -1)
            elif key in (pygame.K_RIGHT, pygame.K_d, pygame.K_RETURN, pygame.K_SPACE):
                self._activate_setting(self.settings_index, 1)
            elif key == pygame.K_ESCAPE:
                self.state = "menu"
                self.sound.play("select")
        elif self.state == "controls":
            actions = ["up", "down", "left", "right", "fire", "dash", "weapon", "pause"]
            if self.rebinding_action is not None:
                if key != pygame.K_ESCAPE:
                    _assign_binding(self.controls, self.rebinding_action, key)
                    self.data["controls"] = dict(self.controls)
                    save_data(self.data)
                    self.sound.play("select")
                self.rebinding_action = None
                return
            if self.rebinding_pad_action is not None:
                if key == pygame.K_ESCAPE:
                    self.rebinding_pad_action = None
                return
            n = len(actions) + 2
            if key in (pygame.K_UP, pygame.K_w):
                self.controls_index = (self.controls_index - 1) % n
                self.sound.play("nav")
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.controls_index = (self.controls_index + 1) % n
                self.sound.play("nav")
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.controls_index < len(actions):
                    self.rebinding_action = actions[self.controls_index]
                    self.sound.play("nav")
                elif self.controls_index == len(actions):
                    self.controls = dict(DEFAULT_KEYS)
                    self.pad_controls = dict(DEFAULT_PAD)
                    self.data["controls"] = dict(self.controls)
                    self.data["pad_controls"] = dict(self.pad_controls)
                    save_data(self.data)
                    self.sound.play("select")
                else:
                    self.state = "menu"
                    self.sound.play("select")
            elif key == pygame.K_ESCAPE:
                self.state = "menu"
                self.sound.play("select")
        elif self.state == "playing":
            if key == self.controls["dash"]:
                keys = pygame.key.get_pressed()
                mx = (1.0 if keys[self.controls["right"]] else 0.0) - (1.0 if keys[self.controls["left"]] else 0.0)
                my = (1.0 if keys[self.controls["down"]] else 0.0) - (1.0 if keys[self.controls["up"]] else 0.0)
                self.engine.dash(mx, my)
                self._consume_sim_events()
            elif key == self.controls["weapon"]:
                self.engine.cycle_weapon()
                self._consume_sim_events()
            elif key in (self.controls["pause"], pygame.K_ESCAPE):
                self.pause_index = 0
                self.state = "paused"
                self.sound.play("select")
        elif self.state == "paused":
            if key in (pygame.K_UP, pygame.K_w):
                self.pause_index = (self.pause_index - 1) % 3
                self.sound.play("nav")
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.pause_index = (self.pause_index + 1) % 3
                self.sound.play("nav")
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.pause_index == 0:
                    self.state = "playing"
                elif self.pause_index == 1:
                    self._start_mission(self.active_chapter_id, self.active_endless)
                else:
                    self._bank_scrap_once()
                    self.state = "menu" if self.active_endless else "campaign"
                self.sound.play("select")
            elif key in (self.controls["pause"], pygame.K_ESCAPE):
                self.state = "playing"
                self.sound.play("select")
        elif self.state == "chapter_clear":
            self._draw_playing()
            stats = [
                f"Score: {self.engine.score:,}   Kills: {self.engine.kills}",
                f"Scrap Earned (incl. Reward): +{self.engine.scrap_earned}",
            ]
            btns = [("NEXT CHAPTER", "cc_next"), ("HANGAR", "cc_hangar"), ("CAMPAIGN", "cc_camp")] if self.active_chapter_id < len(CHAPTERS) else [("HANGAR", "cc_hangar"), ("CAMPAIGN", "cc_camp")]
            self._draw_overlay("CHAPTER CLEARED", OK_GREEN, btns, self.gameover_index, stats=stats)
        elif self.state == "gameover":
            if key in (pygame.K_UP, pygame.K_w):
                self.gameover_index = (self.gameover_index - 1) % 2
                self.sound.play("nav")
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.gameover_index = (self.gameover_index + 1) % 2
                self.sound.play("nav")
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.gameover_index == 0:
                    self._start_mission(self.active_chapter_id, self.active_endless)
                else:
                    self.state = "menu" if self.active_endless else "campaign"
                self.sound.play("select")
            elif key == pygame.K_ESCAPE:
                self.state = "menu" if self.active_endless else "campaign"
                self.sound.play("select")

    def _handle_joybutton(self, button: int) -> None:
        if self.state == "controls" and self.rebinding_pad_action is not None:
            _assign_binding(self.pad_controls, self.rebinding_pad_action, button)
            self.data["pad_controls"] = dict(self.pad_controls)
            save_data(self.data)
            self.rebinding_pad_action = None
            self.sound.play("select")
            return
        if button == 0:
            if self.state == "controls":
                actions = ["up", "down", "left", "right", "fire", "dash", "weapon", "pause"]
                if 0 <= self.controls_index < len(actions):
                    if actions[self.controls_index] in self.pad_controls:
                        self.rebinding_action = None
                        self.rebinding_pad_action = actions[self.controls_index]
                        self.sound.play("nav")
                    return
            self._handle_keydown(pygame.K_RETURN)
        elif button == 1:
            self._handle_keydown(pygame.K_ESCAPE)

    def _handle_joyhat(self, value: tuple[int, int]) -> None:
        hx, hy = value
        if hx < 0:
            self._handle_keydown(pygame.K_LEFT)
        elif hx > 0:
            self._handle_keydown(pygame.K_RIGHT)
        if hy > 0:
            self._handle_keydown(pygame.K_UP)
        elif hy < 0:
            self._handle_keydown(pygame.K_DOWN)

    def step_frame(self, dt: float) -> None:
        self.anim_time += dt
        for st in self.stars:
            st.x -= st.speed * dt
            if st.x < 0:
                st.x = VIRTUAL_W
                st.y = random.uniform(0, VIRTUAL_H)

        self._buttons.clear()
        self._draw_bg()
        if self.state == "playing":
            keys = pygame.key.get_pressed()
            mx = (1.0 if keys[self.controls["right"]] else 0.0) - (1.0 if keys[self.controls["left"]] else 0.0)
            my = (1.0 if keys[self.controls["down"]] else 0.0) - (1.0 if keys[self.controls["up"]] else 0.0)
            firing = bool(keys[self.controls["fire"]] or pygame.mouse.get_pressed()[0])
            aim_pos = self._screen_to_virtual(pygame.mouse.get_pos())
            self.engine.update(dt, mx, my, aim_pos, firing)
            self._consume_sim_events()

        new_particles = []
        for px, py, vx, vy, life, col, sz in self.particles:
            life -= dt
            if life > 0:
                new_particles.append((px + vx * dt, py + vy * dt, vx, vy, life, col, sz))
        self.particles = new_particles
        if self.shake_timer > 0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            if self.shake_timer == 0:
                self.shake_mag = 0.0

        if self.state == "menu":
            self._draw_menu()
        elif self.state == "campaign":
            self._draw_campaign()
        elif self.state == "hangar":
            self._draw_hangar()
        elif self.state == "settings":
            self._draw_settings()
        elif self.state == "controls":
            self._draw_controls()
        elif self.state == "playing":
            self._draw_playing()
        elif self.state == "paused":
            self._draw_playing()
            exit_lbl = "MAIN MENU" if self.active_endless else "CAMPAIGN"
            self._draw_overlay("PAUSED", AMBER, [("RESUME", "pause_resume"), ("RESTART", "pause_restart"), (exit_lbl, "pause_menu")], self.pause_index)
        elif self.state == "chapter_clear":
            self._draw_playing()
            stats = [
                f"Score: {self.engine.score:,}   Kills: {self.engine.kills}",
                f"Scrap Earned (incl. Reward): +{self.engine.scrap_earned}",
            ]
            btns = [("NEXT CHAPTER", "cc_next"), ("HANGAR", "cc_hangar"), ("CAMPAIGN", "cc_camp")] if self.active_chapter_id < len(CHAPTERS) else [("HANGAR", "cc_hangar"), ("CAMPAIGN", "cc_camp")]
            self._draw_overlay("CHAPTER CLEARED", OK_GREEN, btns, self.gameover_index, stats=stats)
        elif self.state == "gameover":
            self._draw_playing()
            exit_lbl = "MAIN MENU" if self.active_endless else "CAMPAIGN"
            stats = [f"Score: {self.engine.score:,}   Kills: {self.engine.kills}", f"Scrap Banked: +{self.engine.scrap_earned}"]
            self._draw_overlay("SHIP DESTROYED", HAZARD_RED, [("RETRY", "go_retry"), (exit_lbl, "go_camp")], self.gameover_index, stats=stats)

        scaled = pygame.transform.smoothscale(self.canvas, self.display.get_size())
        self.display.blit(scaled, (0, 0))
        pygame.display.flip()

    def run(self) -> None:
        while self.running:
            dt = min(0.05, self.clock.tick(FPS) / 1000.0)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    self._handle_keydown(event.key)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
                    self._handle_click(event.pos, event.button)
                elif event.type == pygame.JOYDEVICEADDED or event.type == pygame.JOYDEVICEREMOVED:
                    self._init_joysticks()
                elif event.type == pygame.JOYBUTTONDOWN:
                    self._handle_joybutton(event.button)
                elif event.type == pygame.JOYHATMOTION:
                    self._handle_joyhat(event.value)
            self.step_frame(dt)
        pygame.quit()
        sys.exit(0)
