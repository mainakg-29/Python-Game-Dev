"""Unit tests for Astro-Drift engine."""

from __future__ import annotations

from astro_drift.engine import AstroEngine


def test_dash_activates_shield_and_cooldown() -> None:
    eng = AstroEngine(chapter_id=1, seed=1)
    assert eng.dash(1, 0) is True
    assert eng.shield_active is True
    assert eng.dash_cooldown > 0
    assert eng.dash(1, 0) is False  # cannot dash while on cooldown


def test_pulse_and_spread_weapons() -> None:
    eng = AstroEngine(chapter_id=1, seed=2)
    assert eng.weapon == "pulse"
    assert eng.fire() is True
    assert len(eng.bullets) == 1

    assert eng.cycle_weapon() == "spread"
    eng.fire_cooldown = 0.0
    assert eng.fire() is True
    assert len(eng.bullets) == 6  # 1 pulse + 5 spread pellets


def test_boss_defeat_clears_chapter() -> None:
    eng = AstroEngine(chapter_id=1, seed=3)
    eng._spawn_boss()
    assert eng.boss is not None
    eng.boss.y = 140.0
    eng.boss.hp = 1.0
    eng.bullets.clear()
    eng.px = eng.boss.x
    eng.py = eng.boss.y
    eng.angle = 0.0
    eng.fire()
    eng.update(0.016, 0, 0, None, False)
    assert eng.chapter_clear is True
    assert eng.boss is None
    assert eng.scrap_earned > 0


def test_hangar_upgrades_scale_ship_stats() -> None:
    base = AstroEngine(chapter_id=1, upgrades={"hull": 0, "shield": 0, "thrusters": 0, "weapons": 0})
    upg = AstroEngine(chapter_id=1, upgrades={"hull": 3, "shield": 2, "thrusters": 2, "weapons": 2})
    assert upg.max_hp == base.max_hp + 60.0
    assert upg.shield_duration > base.shield_duration
    assert upg.speed_mult > base.speed_mult
    assert upg.damage_mult > base.damage_mult
