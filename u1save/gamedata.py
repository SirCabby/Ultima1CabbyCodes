"""What the editor reads from the player's own copy of Ultima I.

Only two files are needed, and only for the map: MAP.BIN (the overworld) and
EGATILES.BIN (the pictures of the map tiles). Without them everything else
still works; the map is then drawn in plain colours or not at all.

MAP.BIN  168 x 156 squares, two per byte (high nibble first, 84 bytes a row).
         Nibbles 0-4 are tiles 0-4; 5, 6 and 7 are the sign post (6), town (7)
         and dungeon (9) tiles.
EGATILES.BIN  52 tiles of 16 x 16 pixels in 16 colours, 128 bytes each:
         for every pixel row, 2 bytes of each of the 4 colour planes in turn.
"""

from __future__ import annotations

import glob
import os
from typing import Optional

from . import objects as O

MAP_FILE = "MAP.BIN"
TILES_FILE = "EGATILES.BIN"
MAP_SIZE = O.MAP_W * O.MAP_H // 2
TILE_BYTES = 128
NIBBLE_TILE = [0, 1, 2, 3, 4, O.TILE_SIGNPOST, O.TILE_TOWN, O.TILE_DUNGEON] + [O.TILE_WATER] * 8


def find_ci(folder: str, name: str) -> Optional[str]:
    """Path of ``name`` inside ``folder`` regardless of letter case (DOS names), or None."""
    exact = os.path.join(folder, name)
    if os.path.exists(exact):
        return exact
    try:
        entries = os.listdir(folder)
    except OSError:
        return None
    low = name.lower()
    for e in entries:
        if e.lower() == low:
            return os.path.join(folder, e)
    return None


def is_game_dir(path: str) -> bool:
    """True for a folder holding Ultima I's MAP.BIN (recognised by its exact size)."""
    if not path or not os.path.isdir(path):
        return False
    found = find_ci(path, MAP_FILE)
    return found is not None and os.path.getsize(found) == MAP_SIZE


def probe_path(path: str) -> Optional[str]:
    """The Ultima I folder for ``path``: that folder, the folder of a file in it,
    or the game folder above a save folder (GOG's cloud_saves)."""
    if not path:
        return None
    path = os.path.abspath(path)
    if os.path.isfile(path):
        path = os.path.dirname(path)
    for cand in (path, os.path.dirname(path), os.path.dirname(os.path.dirname(path))):
        if is_game_dir(cand):
            return cand
    return None


def install_globs() -> list[str]:
    """Usual places for a GOG copy of Ultima I (Heroic, Galaxy, the offline installer)."""
    home = os.path.expanduser("~")
    names = ("Ultima 1*", "Ultima I*", "Ultima1*")
    out = []
    for name in names:
        out += [os.path.join(home, "Games", "Heroic", name),
                os.path.join(home, "Games", name),
                os.path.join(home, "GOG Games", name),
                f"C:/GOG Games/{name}",
                f"C:/Program Files (x86)/GOG Galaxy/Games/{name}",
                f"C:/Program Files/GOG Galaxy/Games/{name}"]
    return out


def discover(search_from: Optional[str] = None) -> Optional[str]:
    if search_from:
        found = probe_path(search_from)
        if found:
            return found
    for pat in install_globs():
        for cand in sorted(glob.glob(pat)):
            if is_game_dir(cand):
                return cand
    return None


def decode_tiles(raw: bytes) -> list[bytes]:
    """EGATILES.BIN -> one 256-byte list of colour numbers (0-15) per tile."""
    tiles = []
    for t in range(len(raw) // TILE_BYTES):
        base = t * TILE_BYTES
        px = bytearray(256)
        for y in range(16):
            row = base + y * 8
            for x in range(16):
                bit = 7 - (x & 7)
                half = x >> 3
                c = 0
                for plane in range(4):
                    c |= ((raw[row + plane * 2 + half] >> bit) & 1) << plane
                px[y * 16 + x] = c
        tiles.append(bytes(px))
    return tiles


def decode_map(raw: bytes) -> bytes:
    """MAP.BIN -> one tile number per square, row by row."""
    out = bytearray(O.MAP_W * O.MAP_H)
    for i, b in enumerate(raw[:MAP_SIZE]):
        out[2 * i] = NIBBLE_TILE[b >> 4]
        out[2 * i + 1] = NIBBLE_TILE[b & 15]
    return bytes(out)


class GameData:
    def __init__(self, folder: Optional[str] = None):
        self.folder = folder
        self.map: Optional[bytes] = None
        self.tiles: Optional[list[bytes]] = None
        self.problems: list[str] = []
        if folder:
            self._read()

    def _read(self):
        path = find_ci(self.folder, MAP_FILE)
        if path:
            with open(path, "rb") as fh:
                raw = fh.read()
            if len(raw) >= MAP_SIZE:
                self.map = decode_map(raw)
                bad = [O.PLACES[n] for n in range(1, O.NUM_PLACES + 1)
                       if self.tile_at(*O.PLACE_XY[n]) != O.PLACE_KIND_TILE[O.place_kind(n)]]
                if bad:
                    self.problems.append(f"{MAP_FILE} does not match the known places "
                                         f"({len(bad)} differ, e.g. {bad[0]}).")
            else:
                self.problems.append(f"{MAP_FILE} is too short ({len(raw)} bytes).")
        path = find_ci(self.folder, TILES_FILE)
        if path:
            with open(path, "rb") as fh:
                raw = fh.read()
            if len(raw) >= O.NUM_TILES * TILE_BYTES:
                self.tiles = decode_tiles(raw[:O.NUM_TILES * TILE_BYTES])
            else:
                self.problems.append(f"{TILES_FILE} is too short ({len(raw)} bytes).")

    @classmethod
    def load(cls, path: Optional[str] = None, search_from: Optional[str] = None) -> "GameData":
        folder = probe_path(path) if path else None
        folder = folder or discover(search_from)
        return cls(folder)

    @property
    def has_map(self) -> bool:
        return self.map is not None

    @property
    def has_tiles(self) -> bool:
        return self.tiles is not None

    @property
    def has_game_files(self) -> bool:
        return self.has_map

    @property
    def source(self) -> str:
        return self.folder or ""

    # -- the map -------------------------------------------------------------------------
    def tile_at(self, x: int, y: int) -> Optional[int]:
        """The map tile at (x, y). Without MAP.BIN only the places' squares are known."""
        if not (0 <= x < O.MAP_W and 0 <= y < O.MAP_H):
            return None
        if self.map is None:
            place = O.place_at(x, y)
            return O.PLACE_KIND_TILE[O.place_kind(place)] if place else None
        return self.map[y * O.MAP_W + x]

    def describe_square(self, x: int, y: int) -> str:
        place = O.place_at(x, y)
        if place:
            return O.PLACES[place]
        tile = self.tile_at(x, y)
        return O.tile_name(tile) if tile is not None else ""

    def check_move(self, pd, x: int, y: int) -> tuple[bool, str]:
        """Could the character, riding what they ride now, stand at (x, y)?

        Follows the game's movement rules, which test the top tile of a square:
        a vehicle there can be walked onto (to board it), a monster blocks.
        Returns (allowed, reason). Squares MAP.BIN would be needed for are
        allowed with a note when it is missing.
        """
        if not (0 <= x < O.MAP_W and 0 <= y < O.MAP_H):
            return False, "outside the map"
        transport = pd.get("transport")
        if transport >= len(O.TRANSPORTS):
            return False, "the character is riding something unknown"
        i = pd.object_at(x, y)
        if i >= 0:
            obj = pd.object(i)
            if obj.is_vehicle:
                if transport == 0:
                    return True, f"onto the {obj.name.lower()} (board it with B, or pick it under Riding)"
                return False, f"a {obj.name.lower()} is there; get off first to board it"
            return O.can_enter(obj.tile, transport)
        tile = self.tile_at(x, y)
        if tile is None:
            return True, "terrain not checked: the game's MAP.BIN was not found"
        return O.can_enter(tile, transport)

    def can_leave_vehicle(self, x: int, y: int) -> tuple[bool, str]:
        """The game's X-it rule: only on water, grass or woods, with land within two squares."""
        if self.map is None:
            return True, "not checked: the game's MAP.BIN was not found"
        tile = self.tile_at(x, y)
        if tile is None or tile > O.TILE_WOODS:
            return False, "Thy canst not leave it here! (only on water, grass or woods)"
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                t = self.tile_at(x + dx, y + dy)
                if t is not None and t != O.TILE_WATER:
                    return True, ""
        return False, "Thy canst not leave it here! (no land within two squares)"

    def check_transport(self, pd, transport: int) -> tuple[bool, str]:
        """Could the character switch to ``transport`` where they stand?"""
        current = pd.get("transport")
        if transport == current:
            return True, ""
        x, y = pd.get("x"), pd.get("y")
        if current != 0:
            ok, why = self.can_leave_vehicle(x, y)
            if not ok:
                return ok, why
        if transport == 0:
            return True, ""
        here = pd.object_at(x, y)
        if here >= 0 and O.VEHICLE_TILE_TRANSPORT.get(pd.object(here).tile) == transport:
            return True, ""
        tile = self.tile_at(x, y)
        if tile is None:
            return True, "terrain not checked: the game's MAP.BIN was not found"
        ok, why = O.can_park(tile, transport)
        return ok, (f"a {O.TRANSPORTS[transport].lower()} can't be here: {why}" if not ok else "")

    def nearest_free(self, pd, x: int, y: int, radius: int = 4) -> Optional[tuple[int, int]]:
        """The closest square to (x, y) the character may stand on, or None."""
        best = None
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                nx, ny = x + dx, y + dy
                d = dx * dx + dy * dy
                if best is not None and d >= best[0]:
                    continue
                ok, _ = self.check_move(pd, nx, ny)
                if ok:
                    best = (d, nx, ny)
        return (best[1], best[2]) if best else None
