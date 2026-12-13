# traintrackr

Python library for painting a Traintrackr board. You write a function that colours one LED. The library loads that board's map, calls the function once per LED, and sends the frame over the local network.

Turn LAN access on in the board's settings first. The wire format is described in [the LAN guide](../traintrackr-LAN-Guide.md).

## Setup

This package is managed with [uv](https://docs.astral.sh/uv/). Running an example (or `uv run …`) creates `.venv` and installs dependencies as needed. To install the optional test tools without running a script:

```bash
uv sync --group dev
```

## Colour one frame

```python
from traintrackr import Board, Led

# Create a board object (in this case with host and type)
board = Board("192.168.1.50", "tfl6")

def get_color(led: Led) -> tuple[float, float, float]:
    """
    Callback function to return colour for one LED.

    Takes an LED object and returns an RGB tuple or a single brightness number.

    Called once per LED in the board's map.
    """
    return (led.x / board.x_max * 255, led.y / board.y_max * 255, 0)

# Call update() to render and send the frame.
board.update(get_color)
```

`Board(host, name=None)` loads `boards/<name>/`. The name is the board type (SKU) and defaults to `None`. When it is omitted, `TRAINTRACKR_BOARD` selects the board if that setting is set, and `tfl6` is used when the setting is absent. Pass a full path to a board directory instead when the map is not in the shared `boards/` tree.

If you omit them, `Board` reads `TRAINTRACKR_HOST` and `TRAINTRACKR_BOARD` from the process environment, or from the shared [`.env`](../.env.example) at the repository root:

```bash
# From the repository root:
cp .env.example .env
# (or From python/: cp ../.env.example ../.env )
# edit TRAINTRACKR_HOST and TRAINTRACKR_BOARD
```

```python
board = Board()  # uses .env or the environment
```

Real environment variables win over `.env`. The same file is for every language.

### The LED

| Field | Meaning |
| --- | --- |
| `led` | LED number. `1` is the first value in the frame. |
| `station` | Station name. |
| `line` | Tuple of line names. `led.line[0]` is the usual choice. |
| `naptan_id` | Stop code. Two LEDs can share one when a station is drawn twice. |
| `x`, `y` | Position in millimetres. `y` is measured from the top. |

### What to return

Return an RGB tuple, each channel 0–255, or a single number for black-and-white brightness. Floats are rounded and clamped.

On an `rgb565` board a number `n` is sent as the grey `(n, n, n)`. `0` and `(0, 0, 0)` turn the LED off. Every LED needs a value; the frame cannot leave a gap in the middle. One frame can mix tuples and numbers.

Line colours come from the board description:

```python
def get_color(led: Led) -> tuple[float, float, float]:
    return board.line_color(led.line[0])
```

Brightness from position:

```python
def get_color(led: Led) -> float:
    return led.y / board.y_max * 255
```

`board.x_max`, `board.y_max`, and `board.line_color` belong to the loaded board. An unknown line name raises `KeyError`.

## Sending

`update` renders, encodes, and sends. The steps are also available on their own:

- `render(get_color)` returns one `(r, g, b)` per LED, in LED order. A brightness number is expanded first.
- `encode_frame(colors)` returns the `pixels-v5,...` payload for an `rgb565` board.
- `send(payload)` requests `http://<host>/send-data?data=...`.

For `rgb565`, full red `(255, 0, 0)` is `f800`, green `7e0`, blue `1f`, and white `ffff`. A brightness of `128` is `8410`.

## Animate

`animate` sends frame after frame. Its callback also gets `t`, the seconds since the animation started:

```python
import math

def get_color(led: Led, t: float) -> float:
    return (math.sin(led.x / 20 - t * 3) + 1) / 2 * 255

board.animate(get_color)
```

Frames start at most `fps` times a second (default `10`). The board replies 503 if frames come much faster. A frame that encodes exactly the same as the previous one is not sent, so slow or still patterns don't keep the board busy. Dithering with `add_noise=True` usually changes every frame, so those frames are still sent. Pass `duration` to stop after that many seconds. `animate` returns the number of frames actually sent. It also returns when you press <kbd>Ctrl+C</kbd>.

## Examples

Run the examples from the `python/` directory. They use a `uv run` shebang, so they pick up this project's environment when you run them by name.

The repository-root [`.env.example`](../.env.example) is a template with the settings used by every language. Copy it to `.env` and set your board's address and type:

```bash
# From python/, put .env at the repository root:
cp ../.env.example ../.env
# Or put .env in python/ instead:
cp ../.env.example .env
```

Lookup checks `.env` in the current working directory first, then in the directories above the Python package, and uses only the first file found. Settings from additional `.env` files are not merged. When you run the commands below from `python/`, a `.env` in `python/` is used if it exists; otherwise the repository-root `.env` is used. A `.env` beside a script is found if you run that script with its directory as the working directory.

With `TRAINTRACKR_HOST` set, you can omit the host argument. The board type defaults to `tfl6` if `TRAINTRACKR_BOARD` is not set. Explicit command-line arguments override `.env`; environment variables already set in your shell override values in `.env`.

```bash
./examples/gradient.py 192.168.1.50
./examples/lines.py
./examples/sweep.py
./examples/christmas.py
```

Or explicitly:

```bash
uv run examples/lines.py
uv run examples/christmas.py
uv run pytest
```

Examples also accept `--board` to select another board type or path. `gradient.py` and `lines.py` accept `--noise` to dither.

### Christmas patterns

`christmas.py` renders a red-and-green animated display. It cycles through alternating twinkles, scrolling candy-cane stripes, a festive wave, and deep-green sparkle effects every eight seconds.

```bash
./examples/christmas.py 192.168.1.50
```

Press <kbd>Ctrl+C</kbd> to stop the animation.

You can also import an example and call it with an explicit host and board type (from the `python/` directory):

```python
from examples.lines import main

main("192.168.1.50", "tfl6")
```

Argument parsing stays in each script's `if __name__ == "__main__":` block.

## Board data

Maps, sizes, colour spaces, and palettes live in [`../boards`](../boards/README.md). `tfl6` uses `colour_space: rgb565`. A later greyscale board would use `colour_space: greyscale`, and its palette entries would be single brightness numbers.
