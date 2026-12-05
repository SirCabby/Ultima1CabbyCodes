"""Shared test data: a save built from scratch, and where the real files are.

$U1_SAVES names the folder with PLAYER1.U1-PLAYER4.U1 (default: the folder above
the project) and $U1_GAME the game folder (default: found from the saves). The
Makefile sets both from config.mk. Real saves are only ever read; tests that
write work on temporary copies.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
if PROJECT not in sys.path:
    sys.path.insert(0, PROJECT)

from u1save import objects as O                                  # noqa: E402
from u1save.gamedata import GameData, discover, probe_path       # noqa: E402
from u1save.player import (ARMOUR_OFF, GEMS_OFF, OBJECTS_OFF, SAVE_SIZE, SPELLS_OFF,  # noqa: E402
                           TRANSPORTS_OFF, WEAPONS_OFF)
from u1save.savegame import find_save_root, list_slot_files     # noqa: E402

SAVES_ROOT = os.environ.get("U1_SAVES") or os.path.dirname(PROJECT)


def real_save_paths() -> list:
    root = find_save_root(SAVES_ROOT)
    return list_slot_files(root) if root else []


_GD = None


def game_dir():
    game = os.environ.get("U1_GAME")
    return probe_path(game) if game else discover(SAVES_ROOT)


def gamedata():
    """The real game data, or None when the game files cannot be found."""
    global _GD
    if _GD is None:
        folder = game_dir()
        _GD = GameData(folder) if folder else False
    return _GD or None


def _w(buf: bytearray, off: int, v: int):
    buf[off:off + 2] = (v & 0xFFFF).to_bytes(2, "little")


def synthetic_save(name=b"Tester", x=45, y=36, transport=0, objects=()) -> bytes:
    """A fresh-looking level 1 character, made without the game.

    ``objects`` are extra map objects (tile, terrain, x, y, hits) after the
    character. (45, 36) is open grass in the Lands of Lord British.
    """
    b = bytearray(SAVE_SIZE)
    b[0:len(name)] = name
    words = {0x10: 0, 0x12: 0, 0x14: 0, 0x16: 150, 0x18: 25, 0x1A: 20, 0x1C: 15, 0x1E: 12,
             0x20: 14, 0x22: 18, 0x24: 100, 0x26: 0, 0x28: 200, 0x2A: 1, 0x2C: 0, 0x2E: 1,
             0x30: transport, 0x32: 1234, 0x34: x, 0x36: y, 0x38: 1, 0xA8: 0xFFFF}
    for off, v in words.items():
        _w(b, off, v)
    for base in (ARMOUR_OFF, WEAPONS_OFF, SPELLS_OFF, TRANSPORTS_OFF):
        _w(b, base, 0xFFFF)
    _w(b, WEAPONS_OFF + 2, 1)                       # a dagger, readied
    _w(b, ARMOUR_OFF + 2, 1)                        # leather armour, worn
    _w(b, SPELLS_OFF + 2, 3)                        # three casts of Open
    _w(b, GEMS_OFF, 0)
    player_tile = O.TRANSPORT_TILES[transport]
    recs = [(player_tile, O.TILE_GRASS, x, y, 0)] + list(objects)
    for i, (tile, terrain, ox, oy, hits) in enumerate(recs):
        off = OBJECTS_OFF + 16 * i
        for k, v in enumerate((tile, terrain, ox, oy, hits)):
            _w(b, off + 2 * k, v)
    if transport:
        _w(b, TRANSPORTS_OFF + 2 * transport, 1)
    _w(b, 0xAA, len(recs) - 1)
    return bytes(b)
