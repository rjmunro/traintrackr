"""Board rendering, frame encoding, and HTTP send."""

from __future__ import annotations

from io import BytesIO
from types import SimpleNamespace
from urllib.error import HTTPError, URLError

import pytest

from traintrackr import Board, encode_frame
from traintrackr.client import BOARD_ENV, HOST_ENV


def test_encode_frame_guide_example():
    payload = encode_frame([(255, 0, 0), 0, (0, 255, 0), (0, 0, 255)])
    assert payload == "pixels-v5,f800,0,7e0,1f"
    assert " " not in payload


def test_board_reads_host_and_board_from_environment(monkeypatch):
    monkeypatch.setenv(HOST_ENV, "10.0.0.9")
    monkeypatch.setenv(BOARD_ENV, "tfl6")
    board = Board()
    assert board.host == "10.0.0.9"
    assert board.id == "tfl6"


def test_board_arguments_override_environment(monkeypatch):
    monkeypatch.setenv(HOST_ENV, "10.0.0.9")
    monkeypatch.setenv(BOARD_ENV, "missing-board")
    board = Board("192.168.1.50", "tfl6")
    assert board.host == "192.168.1.50"
    assert board.id == "tfl6"


def test_board_requires_host(monkeypatch):
    monkeypatch.delenv(HOST_ENV, raising=False)
    monkeypatch.setattr("traintrackr.client._dotenv_loaded", True)
    monkeypatch.setattr("traintrackr.client.find_env_file", lambda: None)
    with pytest.raises(ValueError, match=HOST_ENV):
        Board()


def test_board_reads_shared_dotenv_file(monkeypatch, tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# shared settings\n"
        f"{HOST_ENV}=10.0.0.4\n"
        f"{BOARD_ENV}=tfl6\n",
        encoding="utf-8",
    )
    monkeypatch.delenv(HOST_ENV, raising=False)
    monkeypatch.delenv(BOARD_ENV, raising=False)
    monkeypatch.setattr("traintrackr.client._dotenv_loaded", False)
    monkeypatch.setattr(
        "traintrackr.client.find_env_file",
        lambda: env_file,
    )
    board = Board()
    assert board.host == "10.0.0.4"
    assert board.id == "tfl6"


def test_environment_wins_over_dotenv(monkeypatch, tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"{HOST_ENV}=10.0.0.4\n{BOARD_ENV}=tfl6\n",
        encoding="utf-8",
    )
    monkeypatch.setenv(HOST_ENV, "10.0.0.9")
    monkeypatch.delenv(BOARD_ENV, raising=False)
    monkeypatch.setattr("traintrackr.client._dotenv_loaded", False)
    monkeypatch.setattr(
        "traintrackr.client.find_env_file",
        lambda: env_file,
    )
    board = Board()
    assert board.host == "10.0.0.9"
    assert board.id == "tfl6"


def test_encode_frame_brightness_and_length():
    board = Board("192.168.1.50", "tfl6")
    colors = board.render(lambda led: led.y / board.y_max * 255)
    payload = board.encode_frame(colors)
    assert payload.startswith("pixels-v5,")
    assert " " not in payload
    assert "\n" not in payload
    assert len(payload.split(",")) == 374  # prefix + 373 LEDs


def test_render_line_colors():
    board = Board("127.0.0.1", "tfl6")
    colors = board.render(lambda led: board.line_color(led.line[0]))
    amersham = next(led for led in board.leds if led.station == "Amersham")
    assert colors[amersham.led - 1] == board.line_color("metropolitan")


def test_send_uses_get_and_keeps_commas(monkeypatch):
    board = Board("192.168.1.50", "tfl6")
    seen: dict[str, object] = {}

    class FakeResponse(BytesIO):
        status = 200
        reason = "OK"
        headers = {}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(request, timeout=None):
        seen["url"] = request.full_url
        seen["method"] = request.get_method()
        seen["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr("traintrackr.client.urlopen", fake_urlopen)
    payload = "pixels-v5,f800,0,7e0,1f"
    board.send(payload)
    assert seen["method"] == "GET"
    assert seen["timeout"] == board.timeout
    assert seen["url"] == "http://192.168.1.50/send-data?data=pixels-v5,f800,0,7e0,1f"


def test_update_renders_encodes_and_sends(monkeypatch):
    board = Board("10.0.0.8", "tfl6")
    sent: list[str] = []

    class FakeResponse(BytesIO):
        status = 200
        reason = "OK"
        headers = {}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(request, timeout=None):
        sent.append(request.full_url)
        return FakeResponse()

    monkeypatch.setattr("traintrackr.client.urlopen", fake_urlopen)
    payload = board.update(lambda led: (255, 0, 0) if led.led == 1 else 0)
    assert payload.startswith("pixels-v5,f800,")
    assert payload.endswith(",0")
    assert len(payload.split(",")) == 374
    assert sent == [f"http://10.0.0.8/send-data?data={payload}"]


class FakeClock:
    """Stands in for the ``time`` module; each send takes ``send_s``."""

    def __init__(self, send_s: float = 0.0) -> None:
        self.now = 0.0
        self.send_s = send_s
        self.sleeps: list[float] = []

    def perf_counter(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def fake_animation(monkeypatch, send_s: float = 0.0):
    board = Board("10.0.0.8", "tfl6")
    clock = FakeClock(send_s)
    sent: list[str] = []

    def fake_send(payload: str) -> None:
        sent.append(payload)
        clock.now += clock.send_s

    monkeypatch.setattr(
        "traintrackr.client.time",
        SimpleNamespace(perf_counter=clock.perf_counter, sleep=clock.sleep),
    )
    monkeypatch.setattr(board, "send", fake_send)
    return board, clock, sent


def test_animate_passes_elapsed_time_and_paces_frames(monkeypatch):
    board, clock, sent = fake_animation(monkeypatch, send_s=0.03)
    times: list[float] = []

    def get_color(led, t):
        if led.led == 1:
            times.append(t)
        return t * 100

    frames = board.animate(get_color, fps=10, duration=0.35)
    assert frames == 4
    assert len(sent) == 4
    assert times == pytest.approx([0.0, 0.1, 0.2, 0.3])
    assert clock.sleeps == pytest.approx([0.07, 0.07, 0.07, 0.07])


def test_animate_does_not_sleep_when_frames_are_slow(monkeypatch):
    board, clock, _sent = fake_animation(monkeypatch, send_s=0.25)
    frames = board.animate(lambda led, t: t * 100, fps=10, duration=0.6)
    assert frames == 3
    assert clock.sleeps == []


def test_animate_skips_unchanged_frames(monkeypatch):
    board, clock, sent = fake_animation(monkeypatch, send_s=0.03)

    def get_color(led, t):
        return 255 if t >= 0.25 else 0

    frames = board.animate(get_color, fps=10, duration=0.55)
    assert frames == 2
    assert len(sent) == 2
    assert sent[0] != sent[1]
    # Skipped frames still wait out the interval before the next render.
    assert clock.sleeps == pytest.approx([0.07, 0.1, 0.1, 0.07, 0.1, 0.1])


def test_animate_stops_on_keyboard_interrupt(monkeypatch):
    board, _clock, sent = fake_animation(monkeypatch, send_s=0.1)

    def get_color(led, t):
        if t >= 0.2:
            raise KeyboardInterrupt
        return t * 100

    assert board.animate(get_color) == 2
    assert len(sent) == 2


def test_animate_rejects_non_positive_fps():
    board = Board("10.0.0.8", "tfl6")
    with pytest.raises(ValueError, match="fps"):
        board.animate(lambda led, t: 0, fps=0)


def test_send_http_error(monkeypatch):
    board = Board("192.168.1.50", "tfl6")

    def fake_urlopen(request, timeout=None):
        raise HTTPError(
            request.full_url,
            500,
            "Server Error",
            hdrs=None,
            fp=None,
        )

    monkeypatch.setattr("traintrackr.client.urlopen", fake_urlopen)
    with pytest.raises(HTTPError):
        board.send("pixels-v5,0")


def test_send_connection_error(monkeypatch):
    board = Board("192.168.1.50", "tfl6")

    def fake_urlopen(request, timeout=None):
        raise URLError("timed out")

    monkeypatch.setattr("traintrackr.client.urlopen", fake_urlopen)
    with pytest.raises(ConnectionError, match="192.168.1.50"):
        board.send("pixels-v5,0")
