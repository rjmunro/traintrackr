# Traintrackr

Libraries for drawing frames on Traintrackr LED boards and sending them over the local network.

The Python library is ready to use - see [the Python README](python/README.md) (or the [`python/`](python/) folder) to get started. Support for TypeScript (Node and browser) and other languages will follow soon.

Turn LAN access on in your board's settings before sending. The frame format is described in [traintrackr-LAN-Guide.md](traintrackr-LAN-Guide.md).

## Repository

- [`python/`](python/README.md) is the Python library. You write a callback that is given the position, station and lines for each LED and it returns its colour. The library builds and sends the frame to the board.
- [`boards/`](boards/README.md) holds one folder per board. Each folder has the LED map and a description of that board's size, colour space, and line colours. Every language reads this data.
- [`.env.example`](.env.example) is the shared board host and type. Copy it to `.env` and edit. Every language reads the same file.

```bash
cp .env.example .env
```

Future language implementations will use the same boards/ data and .env settings.
