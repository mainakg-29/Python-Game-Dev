"""Unit tests for the Chrono-Tetris engine and storage."""

from __future__ import annotations

from tetris.constants import (
    BOARD_COLS,
    MODE_MARATHON,
    MODE_SPRINT,
    SPRINT_TARGET_LINES,
    TOTAL_ROWS,
)
from tetris.engine import TetrisEngine
from tetris.storage import record_score


def test_seven_bag_randomizer_produces_all_pieces() -> None:
    engine = TetrisEngine(seed=42)
    seen = {engine.active.kind}
    for _ in range(6):
        engine.hard_drop()
        assert engine.active is not None
        seen.add(engine.active.kind)
    assert len(seen) == 7


def test_hold_piece_once_per_drop() -> None:
    engine = TetrisEngine(seed=1)
    first = engine.active.kind
    assert engine.hold() is True
    assert engine.hold_kind == first
    assert engine.hold() is False  # cannot hold twice before locking
    engine.hard_drop()
    assert engine.hold_used is False


def test_line_clear_and_level_up() -> None:
    engine = TetrisEngine(mode=MODE_MARATHON, start_level=1, seed=7)
    # Fill bottom 4 rows leaving column 0 empty, then drop an I-piece? Simpler: fill row TOTAL_ROWS-1 completely except cols 3..6
    engine.active.kind = "I"
    engine.active.rotation = 0
    engine.active.x = 3
    engine.active.y = 0
    for r in range(TOTAL_ROWS - 1, TOTAL_ROWS):
        for c in range(BOARD_COLS):
            if c not in (3, 4, 5, 6):
                engine.board[r][c] = "J"
    engine.hard_drop()
    assert engine.lines == 1
    assert engine.score > 0
    assert engine.chrono_meter > 50.0


def test_chrono_shift_activation_and_drain() -> None:
    engine = TetrisEngine(seed=3)
    assert engine.chrono_meter >= 50.0
    assert engine.activate_chrono() is True
    assert engine.chrono_active is True
    engine.update(3.0)
    assert engine.chrono_meter <= 0.0
    assert engine.chrono_active is False


def test_sprint_victory_condition() -> None:
    engine = TetrisEngine(mode=MODE_SPRINT, seed=5)
    engine.lines = SPRINT_TARGET_LINES - 1
    engine.active.kind = "I"
    engine.active.rotation = 0
    engine.active.x = 3
    engine.active.y = 0
    for c in range(BOARD_COLS):
        if c not in (3, 4, 5, 6):
            engine.board[TOTAL_ROWS - 1][c] = "L"
    engine.hard_drop()
    assert engine.victory is True


def test_record_score_sorting() -> None:
    data = {"high_scores": {"marathon": [], "sprint": []}}
    assert record_score(data, "marathon", 1000, 2, 12, 60.0) is True
    assert record_score(data, "marathon", 500, 1, 5, 30.0) is False
    assert record_score(data, "marathon", 2500, 3, 25, 110.0) is True
    assert data["high_scores"]["marathon"][0]["score"] == 2500

    assert record_score(data, "sprint", 4000, 1, 40, 95.5) is True
    assert record_score(data, "sprint", 4200, 1, 40, 72.1) is True
    assert data["high_scores"]["sprint"][0]["time"] == 72.1
