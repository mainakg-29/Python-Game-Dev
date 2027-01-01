"""Unit tests for Neon Snake: Overdrive."""

from __future__ import annotations

from snake.constants import MODE_CAMPAIGN
from snake.engine import LEFT, RIGHT, UP, SnakeEngine
from snake.storage import record_score


def test_blocks_180_degree_reversal() -> None:
    eng = SnakeEngine(seed=1)
    assert eng.direction == RIGHT
    eng.set_direction(LEFT)
    eng.update(0.2)
    assert eng.direction == RIGHT


def test_portal_walls_wrap_snake() -> None:
    eng = SnakeEngine(mode=MODE_CAMPAIGN, start_level=2, seed=2)  # Level 2 has portals=True
    assert eng.portals_enabled is True
    _, min_r, max_c, _ = eng.arena_bounds()
    eng.snake = [(max_c, min_r + 2), (max_c - 1, min_r + 2), (max_c - 2, min_r + 2)]
    eng.direction = RIGHT
    eng._step_snake()
    assert eng.game_over is False
    assert eng.snake[0][0] == eng.arena_bounds()[0]


def test_phase_dash_passes_through_tail() -> None:
    eng = SnakeEngine(seed=3)
    # Shape snake into a small loop where moving UP would hit its own body
    eng.snake = [(10, 10), (11, 10), (11, 9), (10, 9), (9, 9)]
    eng.direction = UP
    assert eng.activate_phase() is True
    eng._step_snake()
    assert eng.game_over is False
    assert eng.phase_active is True


def test_solid_wall_ends_game() -> None:
    eng = SnakeEngine(mode=MODE_CAMPAIGN, start_level=1, seed=4)  # Level 1 has portals=False
    min_c, min_r, _, _ = eng.arena_bounds()
    eng.snake = [(min_c, min_r), (min_c + 1, min_r), (min_c + 2, min_r)]
    eng.direction = LEFT
    eng._step_snake()
    assert eng.game_over is True


def test_eat_food_increases_score_and_length() -> None:
    eng = SnakeEngine(seed=5)
    hx, hy = eng.snake[0]
    eng.food = (hx + 1, hy)
    prev_len = len(eng.snake)
    eng._step_snake()
    assert len(eng.snake) == prev_len + 1
    assert eng.score == 100


def test_pillars_inner_obstacle_collision() -> None:
    eng = SnakeEngine(mode=MODE_CAMPAIGN, start_level=1, seed=6, variant="pillars")
    assert len(eng.obstacles) > 0
    ox, oy = next(iter(eng.obstacles))
    eng.snake = [(ox - 1, oy), (ox - 2, oy), (ox - 3, oy)]
    eng.direction = RIGHT
    eng._step_snake()
    assert eng.game_over is True


def test_labyrinth_inner_portal_teleports() -> None:
    eng = SnakeEngine(mode=MODE_CAMPAIGN, start_level=1, seed=7, variant="labyrinth")
    assert len(eng.portals) > 0
    src, dst = next(iter(eng.portals.items()))
    eng.snake = [(src[0] - 1, src[1]), (src[0] - 2, src[1]), (src[0] - 3, src[1])]
    eng.direction = RIGHT
    eng._step_snake()
    assert eng.game_over is False
    assert eng.snake[0] == dst


def test_record_score_sorting() -> None:
    data = {"high_scores": {"campaign": [], "endless": []}}
    assert record_score(data, "endless", 500, 1, 5) is True
    assert record_score(data, "endless", 200, 1, 2) is False
    assert record_score(data, "endless", 900, 2, 9) is True
    assert data["high_scores"]["endless"][0]["score"] == 900
