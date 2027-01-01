"""Pygame UI, 0x72 pixel-art renderer, Shop, Relic slot, and main loop for Crypt Delver."""

from __future__ import annotations

import random
import sys
from dataclasses import dataclass
from pathlib import Path

import pygame

from .audio import SoundManager
from .constants import (
    BG_STONE,
    BLOOD_RED,
    FPS,
    HEAL_GREEN,
    MAP_COLS,
    MAP_ROWS,
    OFFSET_X,
    OFFSET_Y,
    PANEL_ACTIVE,
    PANEL_BG,
    PANEL_BORDER,
    POTION_BLUE,
    RELICS,
    SHOP_UPGRADES,
    TEXT_MAIN,
    TEXT_MUTED,
    TILE_FLOOR,
    TILE_SIZE,
    TILE_STAIRS,
    TORCH_GOLD,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
    upgrade_cost,
)
from .engine import DungeonEngine
from .storage import DEFAULT_KEYS, DEFAULT_PAD, load_data, save_data


def _asset_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "dungeon" / "assets"  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent / "assets"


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
class Popup:
    text: str
    x: float
    y: float
    color: tuple[int, int, int]
    life: float = 0.85


class CryptDelverApp:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("CRYPT DELVER")
        self.fullscreen = True
        self.display = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        self.screen = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        self.clock = pygame.time.Clock()

        self.data = load_data()
        self.settings = self.data["settings"]
        self.progress = self.data["progress"]
        self.controls: dict[str, int] = dict(DEFAULT_KEYS)
        self.controls.update(self.data.get("controls", {}))
        self.pad_controls: dict[str, int] = dict(DEFAULT_PAD)
        self.pad_controls.update(self.data.get("pad_controls", {}))

        self.sound = SoundManager(
            enabled=bool(self.settings.get("sound", True)),
            music_enabled=bool(self.settings.get("music", True)),
            sfx_volume=int(self.settings.get("sfx_volume", 80)),
            music_volume=int(self.settings.get("music_volume", 55)),
        )

        self.font_title = self._load_font(52, bold=True)
        self.font_head = self._load_font(28, bold=True)
        self.font_ui = self._load_font(18, bold=True)
        self.font_body = self._load_font(15, bold=False)
        self.font_small = self._load_font(13, bold=True)

        self.sprites = self._load_sprites()

        self.state = "menu"  # menu, shop, controls, settings, playing, paused, gameover
        self.menu_index = 0
        self.pause_index = 0
        self.gameover_index = 0
        self.settings_index = 0
        self.controls_index = 0
        self.controls_return_state = "menu"
        self.rebinding_action: str | None = None
        self.rebinding_pad_action: str | None = None

        self.engine = DungeonEngine(upgrades=self.progress["upgrades"], equipped_relic=self.progress.get("equipped_relic"))
        self.popups: list[Popup] = []
        self.shake_timer = 0.0
        self.shake_mag = 0.0
        self.gold_banked = False
        self.anim_time = 0.0

        self._buttons: list[tuple[pygame.Rect, str, int]] = []
        self.running = True
        self._init_joysticks()

    def _init_joysticks(self) -> None:
        pygame.joystick.init()
        self.joysticks: list[pygame.joystick.Joystick] = [
            pygame.joystick.Joystick(i) for i in range(pygame.joystick.get_count())
        ]

    def _load_font(self, size: int, bold: bool = False) -> pygame.font.Font:
        for name in ("georgia", "palatinolinotype", "segoeui", "arial"):
            path = pygame.font.match_font(name, bold=bold)
            if path:
                return pygame.font.Font(path, size)
        return pygame.font.Font(None, size)

    def _load_sprites(self) -> dict[str, pygame.Surface]:
        base = _asset_dir()
        mapping = {
            "floor1": ("floor_1.png", (TILE_SIZE, TILE_SIZE)),
            "floor2": ("floor_2.png", (TILE_SIZE, TILE_SIZE)),
            "wall": ("wall_mid.png", (TILE_SIZE, TILE_SIZE)),
            "stairs": ("floor_stairs.png", (TILE_SIZE, TILE_SIZE)),
            "hero": ("knight_m_idle_anim_f0.png", (36, 44)),
            "goblin": ("goblin_idle_anim_f0.png", (34, 34)),
            "skeleton": ("skelet_idle_anim_f0.png", (34, 38)),
            "chort": ("chort_idle_anim_f0.png", (34, 38)),
            "big_zombie": ("big_zombie_idle_anim_f0.png", (44, 52)),
            "big_demon": ("big_demon_idle_anim_f0.png", (48, 56)),
            "coin": ("coin_anim_f0.png", (20, 20)),
            "potion": ("flask_big_red.png", (24, 28)),
            "chest_closed": ("chest_full_open_anim_f0.png", (32, 32)),
            "chest_open": ("chest_empty_open_anim_f0.png", (32, 32)),
            "sword1": ("weapon_anime_sword.png", (20, 38)),
            "sword2": ("weapon_golden_sword.png", (22, 42)),
        }
        loaded: dict[str, pygame.Surface] = {}
        for key, (fname, size) in mapping.items():
            path = base / fname
            if path.exists():
                try:
                    img = pygame.image.load(str(path)).convert_alpha()
                    loaded[key] = pygame.transform.scale(img, size)
                except pygame.error:
                    pass
        return loaded

    def _start_run(self) -> None:
        self.engine = DungeonEngine(
            upgrades=self.progress["upgrades"],
            equipped_relic=self.progress.get("equipped_relic"),
        )
        self.popups.clear()
        self.shake_timer = 0.0
        self.gold_banked = False
        self.state = "playing"
        self.sound.play("select")

    def _bank_run_once(self) -> None:
        if not self.gold_banked:
            self.progress["gold"] = int(self.progress["gold"]) + int(self.engine.gold_earned)
            self.progress["best_floor"] = max(int(self.progress["best_floor"]), self.engine.floor)
            self.progress["best_score"] = max(int(self.progress["best_score"]), self.engine.score)
            save_data(self.data)
            self.gold_banked = True

    def _consume_events(self) -> None:
        for evt in self.engine.pop_events():
            if evt.sound:
                self.sound.play(evt.sound)
            if evt.shake > 0:
                self.shake_mag = max(self.shake_mag, evt.shake)
                self.shake_timer = 0.16
            if evt.text:
                self.popups.append(Popup(evt.text, evt.x + OFFSET_X, evt.y + OFFSET_Y, evt.color))
            if evt.kind == "game_over":
                self._bank_run_once()
                self.gameover_index = 0
                self.state = "gameover"

    def _draw_panel(self, rect: pygame.Rect, border: tuple[int, int, int] = PANEL_BORDER) -> None:
        pygame.draw.rect(self.screen, PANEL_BG, rect, border_radius=4)
        pygame.draw.rect(self.screen, border, rect, width=2, border_radius=4)

    def _screen_to_virtual(self, pos: tuple[int, int]) -> tuple[int, int]:
        dw, dh = self.display.get_size()
        return (int(pos[0] * WINDOW_WIDTH / max(1, dw)), int(pos[1] * WINDOW_HEIGHT / max(1, dh)))

    def _toggle_fullscreen(self) -> None:
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.display = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.display = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))

    def _draw_button(self, label: str, rect: pygame.Rect, selected: bool, tag: str, idx: int, enabled: bool = True) -> None:
        self._buttons.append((rect, tag, idx))
        hover = enabled and rect.collidepoint(self._screen_to_virtual(pygame.mouse.get_pos()))
        active = enabled and (selected or hover)
        fill = PANEL_ACTIVE if active else (24, 20, 26)
        border = TORCH_GOLD if active else PANEL_BORDER
        pygame.draw.rect(self.screen, fill, rect, border_radius=4)
        pygame.draw.rect(self.screen, border, rect, width=2, border_radius=4)
        col = TORCH_GOLD if active else (TEXT_MAIN if enabled else (92, 84, 78))
        surf = self.font_ui.render(label, True, col)
        self.screen.blit(surf, (rect.centerx - surf.get_width() // 2, rect.centery - surf.get_height() // 2))

    def _draw_menu(self) -> None:
        # Subtle hero preview
        if "hero" in self.sprites:
            big = pygame.transform.scale(self.sprites["hero"], (108, 132))
            self.screen.blit(big, (WINDOW_WIDTH // 2 - 54, 88))
        title = self.font_title.render("CRYPT DELVER", True, TORCH_GOLD)
        self.screen.blit(title, (WINDOW_WIDTH // 2 - title.get_width() // 2, 232))
        relic_key = self.progress.get("equipped_relic")
        rname = next((str(r["name"]) for r in RELICS if r["key"] == relic_key), "NONE")
        sub = self.font_small.render(
            f"GOLD: {self.progress['gold']}   •   BEST FLOOR: {self.progress['best_floor']}   •   RELIC: {rname}",
            True,
            TEXT_MUTED,
        )
        self.screen.blit(sub, (WINDOW_WIDTH // 2 - sub.get_width() // 2, 298))

        items = ["PLAY", "SHOP", "CONTROLS", "SETTINGS", "QUIT"]
        for i, lbl in enumerate(items):
            self._draw_button(lbl, pygame.Rect(WINDOW_WIDTH // 2 - 150, 346 + i * 62, 300, 48), i == self.menu_index, "menu", i)

    def _draw_shop(self) -> None:
        self.screen.blit(self.font_head.render("SHOP", True, TORCH_GOLD), (56, 32))
        self.screen.blit(self.font_ui.render(f"GOLD: {self.progress['gold']}", True, TORCH_GOLD), (WINDOW_WIDTH - 190, 38))

        # Left: Permanent stat upgrades
        self.screen.blit(self.font_small.render("PERMANENT UPGRADES", True, TEXT_MUTED), (56, 86))
        upgrades = self.progress["upgrades"]
        y = 114
        for i, item in enumerate(SHOP_UPGRADES):
            key = str(item["key"])
            rank = int(upgrades.get(key, 0))
            max_r = int(item["max_rank"])
            cost = upgrade_cost(int(item["base_cost"]), rank)
            can_buy = rank < max_r and int(self.progress["gold"]) >= cost
            row = pygame.Rect(56, y, 490, 108)
            self._draw_panel(row)
            self.screen.blit(self.font_ui.render(str(item["name"]), True, TEXT_MAIN), (row.x + 18, row.y + 16))
            self.screen.blit(self.font_body.render(str(item["desc"]), True, TEXT_MUTED), (row.x + 18, row.y + 46))
            for r in range(max_r):
                pygame.draw.rect(self.screen, TORCH_GOLD if r < rank else (56, 48, 52), (row.x + 18 + r * 26, row.y + 76, 20, 14))
            lbl = "MAX" if rank >= max_r else f"BUY {cost}G"
            self._draw_button(lbl, pygame.Rect(row.right - 148, row.y + 30, 130, 44), False, "buy_upg", i, enabled=can_buy)
            y += 122

        # Right: Keepable Relic slot (ONLY ONE equipped between runs!)
        self.screen.blit(self.font_small.render("KEEPABLE RELIC (EQUIP 1)", True, TEXT_MUTED), (580, 86))
        owned = set(self.progress.get("owned_relics", []))
        equipped = self.progress.get("equipped_relic")
        y = 114
        for i, rel in enumerate(RELICS):
            rk = str(rel["key"])
            is_owned = rk in owned
            is_eq = equipped == rk
            cost = int(rel["cost"])
            row = pygame.Rect(580, y, 484, 108)
            self._draw_panel(row, border=HEAL_GREEN if is_eq else PANEL_BORDER)
            self.screen.blit(self.font_ui.render(str(rel["name"]), True, HEAL_GREEN if is_eq else TEXT_MAIN), (row.x + 18, row.y + 16))
            self.screen.blit(self.font_body.render(str(rel["desc"]), True, TEXT_MUTED), (row.x + 18, row.y + 46))
            if is_eq:
                lbl, en = "EQUIPPED", False
            elif is_owned:
                lbl, en = "EQUIP", True
            else:
                lbl, en = f"BUY {cost}G", int(self.progress["gold"]) >= cost
            self._draw_button(lbl, pygame.Rect(row.right - 148, row.y + 30, 130, 44), is_eq, "relic", i, enabled=en)
            y += 122

        self._draw_button("BACK TO MENU", pygame.Rect(WINDOW_WIDTH // 2 - 140, WINDOW_HEIGHT - 82, 280, 46), False, "back_menu", 0)

    def _draw_settings(self) -> None:
        card = pygame.Rect(WINDOW_WIDTH // 2 - 240, 120, 480, 480)
        self._draw_panel(card, border=TORCH_GOLD)
        self.screen.blit(self.font_head.render("SETTINGS", True, TORCH_GOLD), (card.x + 34, card.y + 26))
        labels = [
            f"SOUND FX: {'ON' if self.settings.get('sound', True) else 'OFF'}",
            f"SFX VOLUME:  <  {int(self.settings.get('sfx_volume', 80))}%  >",
            f"MUSIC: {'ON' if self.settings.get('music', True) else 'OFF'}",
            f"MUSIC VOLUME:  <  {int(self.settings.get('music_volume', 55))}%  >",
            "BACK TO MENU",
        ]
        for i, lbl in enumerate(labels):
            self._draw_button(lbl, pygame.Rect(card.x + 56, card.y + 92 + i * 68, 368, 48), i == self.settings_index, "setting", i)

    def _draw_controls(self) -> None:
        card = pygame.Rect(WINDOW_WIDTH // 2 - 380, 62, 760, 596)
        self._draw_panel(card, border=TORCH_GOLD)
        self.screen.blit(self.font_head.render("CONTROLS", True, TORCH_GOLD), (card.x + 32, card.y + 22))
        hint = (
            "Press any key (ESC cancels)"
            if self.rebinding_action
            else ("Press any controller button (ESC cancels)" if self.rebinding_pad_action else "Click/ENTER = Keyboard  •  Gamepad A = Controller")
        )
        self.screen.blit(self.font_small.render(hint, True, TORCH_GOLD if (self.rebinding_action or self.rebinding_pad_action) else TEXT_MUTED), (card.x + 32, card.y + 62))
        rows = [
            ("up", "Move Up", "Left Stick"),
            ("down", "Move Down", "Left Stick"),
            ("left", "Move Left", "Left Stick"),
            ("right", "Move Right", "Left Stick"),
            ("attack", "Sword Slash", ""),
            ("dodge", "Dodge Roll", ""),
            ("pause", "Pause / Back", ""),
        ]
        y = card.y + 98
        for i, (act, desc, fixed_pad) in enumerate(rows):
            kname = "PRESS KEY..." if self.rebinding_action == act else pygame.key.name(self.controls[act]).upper()
            pname = fixed_pad if fixed_pad else ("PRESS BTN..." if self.rebinding_pad_action == act else _pad_name(self.pad_controls[act]))
            r = pygame.Rect(card.x + 32, y, card.width - 64, 46)
            self._buttons.append((r, "ctrl", i))
            self._draw_panel(r, border=TORCH_GOLD if i == self.controls_index else PANEL_BORDER)
            self.screen.blit(self.font_body.render(desc, True, TEXT_MAIN), (r.x + 16, r.y + 13))
            self.screen.blit(self.font_ui.render(kname, True, TORCH_GOLD), (r.x + 250, r.y + 11))
            self.screen.blit(self.font_ui.render(pname, True, POTION_BLUE), (r.x + 480, r.y + 11))
            y += 56
        self._draw_button("RESET DEFAULTS", pygame.Rect(card.centerx - 240, card.bottom - 68, 220, 44), False, "ctrl_reset", 0)
        self._draw_button("BACK TO MENU", pygame.Rect(card.centerx + 20, card.bottom - 68, 220, 44), False, "back_menu", 0)

    def _draw_playing(self) -> None:
        ox = int(random.uniform(-self.shake_mag, self.shake_mag)) if self.shake_timer > 0 else 0
        oy = int(random.uniform(-self.shake_mag, self.shake_mag)) if self.shake_timer > 0 else 0

        # Dungeon tiles
        for r in range(MAP_ROWS):
            for c in range(MAP_COLS):
                t = self.engine.grid[r][c]
                tx = OFFSET_X + c * TILE_SIZE + ox
                ty = OFFSET_Y + r * TILE_SIZE + oy
                if t == TILE_FLOOR:
                    spr = self.sprites.get("floor1" if (r + c) % 2 == 0 else "floor2")
                    if spr:
                        self.screen.blit(spr, (tx, ty))
                    else:
                        pygame.draw.rect(self.screen, (42, 36, 44), (tx, ty, TILE_SIZE, TILE_SIZE))
                elif t == TILE_STAIRS:
                    spr = self.sprites.get("stairs")
                    if spr:
                        self.screen.blit(spr, (tx, ty))
                    if self.engine.stairs_open:
                        pygame.draw.rect(self.screen, HEAL_GREEN, (tx, ty, TILE_SIZE, TILE_SIZE), width=3)
                else:
                    spr = self.sprites.get("wall")
                    if spr:
                        self.screen.blit(spr, (tx, ty))
                    else:
                        pygame.draw.rect(self.screen, (26, 22, 28), (tx, ty, TILE_SIZE, TILE_SIZE))

        # Loot (coins, potions, chests)
        for item in self.engine.loot:
            lx = int(OFFSET_X + item.x) + ox
            ly = int(OFFSET_Y + item.y) + oy
            key = "coin" if item.kind == "coin" else ("potion" if item.kind == "potion" else ("chest_open" if item.opened else "chest_closed"))
            spr = self.sprites.get(key)
            if spr:
                self.screen.blit(spr, (lx - spr.get_width() // 2, ly - spr.get_height() // 2))

        # Enemies
        for e in self.engine.enemies:
            ex = int(OFFSET_X + e.x) + ox
            ey = int(OFFSET_Y + e.y) + oy
            spr = self.sprites.get(e.kind)
            if spr:
                img = pygame.transform.flip(spr, True, False) if e.facing < 0 else spr
                self.screen.blit(img, (ex - img.get_width() // 2, ey - img.get_height() // 2))
            if e.hp < e.max_hp:
                pct = max(0.0, e.hp / max(1.0, e.max_hp))
                pygame.draw.rect(self.screen, (20, 16, 18), (ex - 16, ey - 26, 32, 4))
                pygame.draw.rect(self.screen, BLOOD_RED, (ex - 16, ey - 26, int(32 * pct), 4))

        # Player hero
        if not self.engine.game_over and not (self.engine.hit_flash > 0 and int(self.anim_time * 18) % 2 == 0):
            hx = int(OFFSET_X + self.engine.px) + ox
            hy = int(OFFSET_Y + self.engine.py) + oy
            spr = self.sprites.get("hero")
            if spr:
                img = pygame.transform.flip(spr, True, False) if self.engine.facing < 0 else spr
                self.screen.blit(img, (hx - img.get_width() // 2, hy - img.get_height() // 2 - 4))
            if self.engine.attack_timer > 0:
                ang = self.engine.aim_angle
                arc_r = int(self.engine.attack_reach)
                pygame.draw.arc(
                    self.screen,
                    TORCH_GOLD,
                    (hx - arc_r, hy - arc_r, arc_r * 2, arc_r * 2),
                    -ang - 0.9,
                    -ang + 0.9,
                    5,
                )

        # Floating popups
        for p in self.popups:
            s = self.font_small.render(p.text, True, p.color)
            self.screen.blit(s, (int(p.x - s.get_width() // 2), int(p.y)))

        # Top HUD bar
        hp_pct = max(0.0, self.engine.hp / max(1.0, self.engine.max_hp))
        pygame.draw.rect(self.screen, PANEL_BG, (OFFSET_X, 18, 220, 22))
        pygame.draw.rect(self.screen, BLOOD_RED, (OFFSET_X, 18, int(220 * hp_pct), 22))
        pygame.draw.rect(self.screen, PANEL_BORDER, (OFFSET_X, 18, 220, 22), width=2)
        self.screen.blit(self.font_small.render(f"HP {int(self.engine.hp)}/{int(self.engine.max_hp)}", True, TEXT_MAIN), (OFFSET_X + 8, 21))

        self.screen.blit(self.font_ui.render(f"FLOOR {self.engine.floor}", True, TORCH_GOLD), (OFFSET_X + 250, 18))
        self.screen.blit(self.font_ui.render(f"GOLD +{self.engine.gold_earned}", True, TORCH_GOLD), (OFFSET_X + 390, 18))
        self.screen.blit(self.font_ui.render(f"SCORE {self.engine.score:,}", True, TEXT_MAIN), (OFFSET_X + 540, 18))
        status = "STAIRS OPEN" if self.engine.stairs_open else f"ENEMIES: {len(self.engine.enemies)}"
        self.screen.blit(self.font_small.render(status, True, HEAL_GREEN if self.engine.stairs_open else TEXT_MUTED), (OFFSET_X + 740, 22))

    def _draw_overlay(self, title: str, color: tuple[int, int, int], buttons: list[tuple[str, str]], selected: int, stats: list[str] | None = None) -> None:
        dim = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        dim.fill((8, 6, 10, 190))
        self.screen.blit(dim, (0, 0))
        card = pygame.Rect(WINDOW_WIDTH // 2 - 220, WINDOW_HEIGHT // 2 - (190 if len(buttons) >= 4 else 160), 440, 380 if len(buttons) >= 4 else 320)
        self._draw_panel(card, border=color)
        head = self.font_head.render(title, True, color)
        self.screen.blit(head, (card.centerx - head.get_width() // 2, card.y + 26))
        by = card.y + 82
        if stats:
            for s in stats:
                surf = self.font_body.render(s, True, TEXT_MAIN)
                self.screen.blit(surf, (card.centerx - surf.get_width() // 2, by))
                by += 26
            by += 12
        for i, (lbl, tag) in enumerate(buttons):
            self._draw_button(lbl, pygame.Rect(card.centerx - 125, by + i * 56, 250, 44), i == selected, tag, i)

    def _handle_click(self, pos: tuple[int, int], button: int) -> None:
        pos = self._screen_to_virtual(pos)
        if self.state == "playing" and button == 1:
            self.engine.attack()
            self._consume_events()
            return
        for rect, tag, idx in self._buttons:
            if not rect.collidepoint(pos):
                continue
            if tag == "menu":
                self._activate_menu(idx)
            elif tag == "buy_upg":
                self._buy_upgrade(idx)
            elif tag == "relic":
                self._buy_or_equip_relic(idx)
            elif tag == "setting":
                delta = -1 if (idx in (1, 3) and (button == 3 or pos[0] < rect.centerx)) else 1
                self._activate_setting(idx, delta)
            elif tag == "ctrl":
                actions = ["up", "down", "left", "right", "attack", "dodge", "pause"]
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
            elif tag == "back_menu":
                self.rebinding_action = self.rebinding_pad_action = None
                self.state = self.controls_return_state if self.state == "controls" else "menu"
                self.sound.play("select")
            elif tag == "pause_resume":
                self.state = "playing"
            elif tag == "pause_controls":
                self.controls_return_state = "paused"
                self.controls_index = 0
                self.state = "controls"
                self.sound.play("select")
            elif tag == "pause_restart":
                self._start_run()
            elif tag == "pause_menu":
                self._bank_run_once()
                self.state = "menu"
            elif tag == "go_retry":
                self._start_run()
            elif tag == "go_shop":
                self.state = "shop"
            break

    def _activate_menu(self, idx: int) -> None:
        if idx == 0:
            self._start_run()
        elif idx == 1:
            self.state = "shop"
            self.sound.play("select")
        elif idx == 2:
            self.controls_return_state = "menu"
            self.state = "controls"
            self.sound.play("select")
        elif idx == 3:
            self.state = "settings"
            self.sound.play("select")
        elif idx == 4:
            self.running = False

    def _buy_upgrade(self, idx: int) -> None:
        item = SHOP_UPGRADES[idx]
        key = str(item["key"])
        upgrades = self.progress["upgrades"]
        rank = int(upgrades.get(key, 0))
        cost = upgrade_cost(int(item["base_cost"]), rank)
        if rank < int(item["max_rank"]) and int(self.progress["gold"]) >= cost:
            self.progress["gold"] = int(self.progress["gold"]) - cost
            upgrades[key] = rank + 1
            save_data(self.data)
            self.sound.play("buy")
        else:
            self.sound.play("locked")

    def _buy_or_equip_relic(self, idx: int) -> None:
        rel = RELICS[idx]
        rk = str(rel["key"])
        owned = self.progress.setdefault("owned_relics", [])
        if rk in owned:
            self.progress["equipped_relic"] = rk
            save_data(self.data)
            self.sound.play("select")
        elif int(self.progress["gold"]) >= int(rel["cost"]):
            self.progress["gold"] = int(self.progress["gold"]) - int(rel["cost"])
            owned.append(rk)
            self.progress["equipped_relic"] = rk
            save_data(self.data)
            self.sound.play("buy")
        else:
            self.sound.play("locked")

    def _activate_setting(self, idx: int, delta: int = 1) -> None:
        if idx == 0:
            self.settings["sound"] = not bool(self.settings.get("sound", True))
            self.sound.set_enabled(bool(self.settings["sound"]))
            save_data(self.data)
            self.sound.play("nav")
        elif idx == 1:
            val = max(0, min(100, int(self.settings.get("sfx_volume", 80)) + delta * 10))
            self.settings["sfx_volume"] = val
            self.sound.set_sfx_volume(val)
            save_data(self.data)
            self.sound.play("nav")
        elif idx == 2:
            self.settings["music"] = not bool(self.settings.get("music", True))
            self.sound.set_music_enabled(bool(self.settings["music"]))
            save_data(self.data)
            self.sound.play("nav")
        elif idx == 3:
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
        elif self.state in ("shop",):
            if key == pygame.K_ESCAPE:
                self.state = "menu"
                self.sound.play("select")
        elif self.state == "settings":
            if key in (pygame.K_UP, pygame.K_w):
                self.settings_index = (self.settings_index - 1) % 5
                self.sound.play("nav")
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.settings_index = (self.settings_index + 1) % 5
                self.sound.play("nav")
            elif key in (pygame.K_LEFT, pygame.K_a):
                self._activate_setting(self.settings_index, -1)
            elif key in (pygame.K_RIGHT, pygame.K_d, pygame.K_RETURN, pygame.K_SPACE):
                self._activate_setting(self.settings_index, 1)
            elif key == pygame.K_ESCAPE:
                self.state = "menu"
                self.sound.play("select")
        elif self.state == "controls":
            actions = ["up", "down", "left", "right", "attack", "dodge", "pause"]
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
            if key in (pygame.K_UP, pygame.K_w):
                self.controls_index = (self.controls_index - 1) % (len(actions) + 2)
                self.sound.play("nav")
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.controls_index = (self.controls_index + 1) % (len(actions) + 2)
                self.sound.play("nav")
            elif key in (pygame.K_RETURN, pygame.K_SPACE) and self.controls_index < len(actions):
                self.rebinding_action = actions[self.controls_index]
                self.sound.play("nav")
            elif key == pygame.K_ESCAPE:
                self.state = "menu"
                self.sound.play("select")
        elif self.state == "playing":
            if key == self.controls["attack"]:
                self.engine.attack()
                self._consume_events()
            elif key == self.controls["dodge"]:
                keys = pygame.key.get_pressed()
                mx = (1.0 if keys[self.controls["right"]] else 0.0) - (1.0 if keys[self.controls["left"]] else 0.0)
                my = (1.0 if keys[self.controls["down"]] else 0.0) - (1.0 if keys[self.controls["up"]] else 0.0)
                self.engine.dodge(mx, my)
                self._consume_events()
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
                    self._start_run()
                else:
                    self._bank_run_once()
                    self.state = "menu"
                self.sound.play("select")
            elif key in (self.controls["pause"], pygame.K_ESCAPE):
                self.state = "playing"
        elif self.state == "gameover" and key in (pygame.K_RETURN, pygame.K_SPACE):
            self._start_run()

    def _handle_joybutton(self, button: int) -> None:
        if self.state == "controls" and self.rebinding_pad_action is not None:
            _assign_binding(self.pad_controls, self.rebinding_pad_action, button)
            self.data["pad_controls"] = dict(self.pad_controls)
            save_data(self.data)
            self.rebinding_pad_action = None
            self.sound.play("select")
            return
        if button == self.pad_controls["pause"] or button == 6:
            if self.state == "playing":
                self.state = "paused"
            elif self.state == "paused":
                self.state = "playing"
            else:
                self._handle_keydown(pygame.K_ESCAPE)
        elif self.state == "playing":
            if button == self.pad_controls["attack"]:
                self.engine.attack()
            elif button == self.pad_controls["dodge"]:
                self.engine.dodge(0, 0)
            self._consume_events()
        elif button == 0:
            if self.state == "controls":
                actions = ["up", "down", "left", "right", "attack", "dodge", "pause"]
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
        if self.state != "playing":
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
        if self.state == "playing":
            keys = pygame.key.get_pressed()
            mx = (1.0 if keys[self.controls["right"]] else 0.0) - (1.0 if keys[self.controls["left"]] else 0.0)
            my = (1.0 if keys[self.controls["down"]] else 0.0) - (1.0 if keys[self.controls["up"]] else 0.0)
            using_stick = False
            if self.joysticks:
                js = self.joysticks[0]
                if js.get_numaxes() >= 2:
                    ax, ay = js.get_axis(0), js.get_axis(1)
                    if abs(ax) > 0.22 or abs(ay) > 0.22:
                        mx, my = ax, ay
                        using_stick = True
            if using_stick:
                aim = None
            else:
                mpos = self._screen_to_virtual(pygame.mouse.get_pos())
                aim = (mpos[0] - OFFSET_X, mpos[1] - OFFSET_Y)
            self.engine.update(dt, mx, my, aim)
            self._consume_events()

        for p in self.popups:
            p.y -= 28 * dt
            p.life -= dt
        self.popups = [p for p in self.popups if p.life > 0]
        if self.shake_timer > 0:
            self.shake_timer = max(0.0, self.shake_timer - dt)

        self._buttons.clear()
        self.screen.fill(BG_STONE)
        if self.state == "menu":
            self._draw_menu()
        elif self.state == "shop":
            self._draw_shop()
        elif self.state == "settings":
            self._draw_settings()
        elif self.state == "controls":
            self._draw_controls()
        elif self.state == "playing":
            self._draw_playing()
        elif self.state == "paused":
            self._draw_playing()
            self._draw_overlay("PAUSED", TORCH_GOLD, [("RESUME", "pause_resume"), ("CONTROLS", "pause_controls"), ("RESTART", "pause_restart"), ("MAIN MENU", "pause_menu")], self.pause_index)
        elif self.state == "gameover":
            self._draw_playing()
            stats = [f"Floor: {self.engine.floor}   Kills: {self.engine.kills}", f"Gold Banked: +{self.engine.gold_earned}"]
            self._draw_overlay("YOU FELL", BLOOD_RED, [("RETRY", "go_retry"), ("SHOP", "go_shop")], self.gameover_index, stats=stats)
        scaled = pygame.transform.smoothscale(self.screen, self.display.get_size())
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
