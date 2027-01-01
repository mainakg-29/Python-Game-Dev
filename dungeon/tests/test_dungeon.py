"""Unit tests for Crypt Delver."""

from __future__ import annotations

from dungeon.engine import DungeonEngine


def test_generates_connected_rooms_and_stairs() -> None:
    eng = DungeonEngine(seed=1)
    assert len(eng.rooms) >= 2
    assert eng.stairs_pos is not None


def test_sword_attack_kills_enemy_and_unlocks_stairs() -> None:
    eng = DungeonEngine(seed=2)
    eng.enemies.clear()
    eng._spawn_enemy(eng.px + 24.0, eng.py)
    eng.enemies[0].hp = 5.0
    eng.aim_angle = 0.0
    eng.attack()
    assert eng.kills == 1
    assert eng.stairs_open is True


def test_relic_effects_apply() -> None:
    base = DungeonEngine(equipped_relic=None, seed=3)
    ember = DungeonEngine(equipped_relic="ember", seed=3)
    boots = DungeonEngine(equipped_relic="boots", seed=3)
    assert ember.attack_reach > base.attack_reach
    assert ember.base_damage > base.base_damage
    assert boots.move_speed > base.move_speed
    assert boots.dodge_cd_max < base.dodge_cd_max


def test_dodge_roll_grants_cooldown() -> None:
    eng = DungeonEngine(seed=4)
    assert eng.dodge(1, 0) is True
    assert eng.dodge_timer > 0
    assert eng.dodge(1, 0) is False
