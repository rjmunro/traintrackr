#!/usr/bin/env -S uv run
"""Cycle through red and green Christmas light patterns."""

from __future__ import annotations

import math
import random
import time

from traintrackr import Board, Led
from traintrackr.cli import parse_board_args
from traintrackr.client import default_board

RED = (255, 0, 0)
GREEN = (0, 255, 0)
WARM_WHITE = (255, 220, 150)

PATTERN_DURATION_S = 8.0
MIN_INTERVAL_S = 0.1


def alternating_twinkle(led: Led, t: float, _board: Board) -> tuple[int, int, int]:
    """Classic alternating red and green that swaps every second."""
    phase = int(t) % 2
    is_red = (led.led + phase) % 2 == 0
    return RED if is_red else GREEN


def candy_cane_stripes(led: Led, t: float, _board: Board) -> tuple[int, int, int]:
    """Scrolling diagonal red and green bands across the map."""
    band = ((led.x + led.y) / 35.0 - t * 1.5) % 2.0
    return RED if band < 1.0 else GREEN


def festive_wave(led: Led, t: float, board: Board) -> tuple[float, float, float]:
    """Smoothly pulsing red and green wave from left to right."""
    wave = math.sin((led.x / max(board.x_max, 1.0)) * math.tau * 2.0 - t * 3.0)
    mix = (wave + 1.0) / 2.0  # 0.0 to 1.0
    return (255 * mix, 255 * (1.0 - mix), 0)


def tree_sparkle(led: Led, t: float, _board: Board) -> tuple[int, int, int]:
    """Deep green background with twinkling red and warm-white lights."""
    # Seed per LED + 0.5s time bucket so sparkles hold briefly
    rng = random.Random(led.led * 997 + int(t * 2))
    roll = rng.random()
    if roll < 0.12:
        return RED
    if roll < 0.16:
        return WARM_WHITE
    return (0, 90, 0)


PATTERNS = [
    ("Alternating Twinkle", alternating_twinkle),
    ("Candy Cane Stripes", candy_cane_stripes),
    ("Festive Wave", festive_wave),
    ("Tree Sparkle", tree_sparkle),
]


def main(host: str, board_name: str | None = None) -> None:
    board = Board(host, board_name if board_name is not None else default_board())
    started = time.perf_counter()
    last_pattern_idx = -1

    print(f"Running Christmas patterns on {host} (Ctrl+C to stop)")
    try:
        while True:
            frame_start = time.perf_counter()
            elapsed = frame_start - started

            pattern_idx = int(elapsed // PATTERN_DURATION_S) % len(PATTERNS)
            name, pattern_fn = PATTERNS[pattern_idx]
            if pattern_idx != last_pattern_idx:
                print(f"-> {name}")
                last_pattern_idx = pattern_idx

            board.update(lambda led: pattern_fn(led, elapsed, board))

            wait_s = MIN_INTERVAL_S - (time.perf_counter() - frame_start)
            if wait_s > 0:
                time.sleep(wait_s)
    except KeyboardInterrupt:
        print("\nstopped")


if __name__ == "__main__":
    args = parse_board_args(__doc__)
    main(args.host, args.board)
