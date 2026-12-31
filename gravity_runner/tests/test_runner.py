"""Unit tests for Gravity Flip Runner."""

from __future__ import annotations

from gravity_runner.constants import (
    CEILING_Y,
    FLOOR_Y,
    MODE_CAMPAIGN,
    MODE_ENDLESS,
    PLAYER_H,
)
from gravity_runner.engine import Obstacle, Orb, RunnerEngine
from gravity_runner.storage import record_score


def test_gravity_flip_switches_direction() -> None:
    eng = RunnerEngine(seed=1)
    assert eng.gravity_dir == 1
    assert eng.flip() is True
    assert eng.gravity_dir == -1
    for _ in range(60):
        eng.update(1 / 60)
    assert eng.player_y == float(CEILING_Y)


def test_orb_collection_increases_score_and_dash() -> None:
    eng = RunnerEngine(seed=2)
    eng.dash_meter = 20.0
    eng.orbs.append(Orb(x=eng.player_x + 15, y=eng.player_y + 15))
    eng.update(1 / 60)
    assert eng.orbs_collected == 1
    assert eng.dash_meter > 20.0
    assert eng.score >= 25


def test_phase_dash_smashes_obstacles() -> None:
    eng = RunnerEngine(seed=3)
    eng.dash_meter = 50.0
    assert eng.activate_dash() is True
    eng.obstacles.append(Obstacle(kind="spike_floor", x=eng.player_x, y=FLOOR_Y - PLAYER_H, w=40, h=40))
    eng.update(1 / 60)
    assert eng.game_over is False
    assert eng.smashed == 1


def test_sector_clear_and_progression() -> None:
    eng = RunnerEngine(mode=MODE_CAMPAIGN, start_sector=1, seed=4)
    eng.sector_distance = eng.target_distance() + 10
    eng.update(1 / 60)
    assert eng.sector_clear is True
    eng.next_sector()
    assert eng.sector_number == 2
    assert eng.sector_clear is False


def test_endless_three_lives() -> None:
    eng = RunnerEngine(mode=MODE_ENDLESS, seed=9)
    assert eng.lives == 3
    eng.obstacles.append(Obstacle(kind="spike_floor", x=eng.player_x, y=FLOOR_Y - PLAYER_H, w=40, h=40))
    eng.update(1 / 60)
    assert eng.lives == 2
    assert eng.game_over is False
    assert eng.invuln_timer > 0


def test_record_score_sorting() -> None:
    data = {"high_scores": {"campaign": [], "endless": []}}
    assert record_score(data, "endless", 500, 1, 1000, 10) is True
    assert record_score(data, "endless", 200, 1, 400, 4) is False
    assert record_score(data, "endless", 900, 1, 1800, 20) is True
    assert data["high_scores"]["endless"][0]["score"] == 900
