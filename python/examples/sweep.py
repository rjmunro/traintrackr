#!/usr/bin/env -S uv run
"""Sweep LEDs on from left to right, then off from left to right."""

from __future__ import annotations

from traintrackr import Board, Led
from traintrackr.cli import parse_board_args
from traintrackr.client import default_board

CYCLE_S = 5.0


def main(host: str, board: str | None = None) -> None:
    board = Board(host, board if board is not None else default_board())
    x_max = board.x_max

    def lit_at(led: Led, elapsed_s: float) -> bool:
        phase_t = elapsed_s % CYCLE_S
        if x_max <= 0:
            return phase_t < CYCLE_S / 2
        half = CYCLE_S / 2
        if phase_t < half:
            # Sweep on left → right.
            threshold = (phase_t / half) * x_max
            return led.x <= threshold
        # Sweep off left → right.
        threshold = ((phase_t - half) / half) * x_max
        return led.x > threshold

    def get_color(led: Led, t: float) -> tuple[int, int, int] | int:
        return (255, 255, 255) if lit_at(led, t) else 0

    print(
        f"sweeping by x on {host} over {CYCLE_S:.0f}s cycles (Ctrl+C to stop)"
    )
    board.animate(get_color)
    print("\nstopped")


if __name__ == "__main__":
    args = parse_board_args(__doc__)
    main(args.host, args.board)
