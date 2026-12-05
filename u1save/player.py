"""Ultima I PLAYERn.U1 model.

The file is the game's 820-byte player record, written straight from memory
(no checksum, no encryption). All numbers are little-endian 16-bit words.
Offsets were found in the game's own code (OUT.EXE, SPACE.EXE, GEN.EXE) and
agree with the ModdingWiki page; see README.md for the full table.

    0x00  name, 14 characters + NUL          0x34  map X, map Y
    0x10  race, class, sex                   0x38  sound on/off
    0x16  hits, 6 attributes, coin,          0x3C  quest state of kings 1-8
          experience, food                   0x4C  4 gems
    0x2A  ready weapon, spell, armour        0x54  armour[0-5], weapons[0-15],
    0x30  transport being ridden                   spells[0-10], transports[0-7]
    0x32  dungeon seed                       0xA6  enemy vessels destroyed
                                             0xA8  last landmark visited
                                             0xAA  index of the last map object
                                             0xAC  moves (32 bits)
                                             0xB0  shuttle fuel, shields
                                             0xB4  40 map objects x 16 bytes
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from . import objects as O

SAVE_SIZE = 0x334
NAME_OFF = 0x00
NAME_LEN = 14                   # characters
NAME_FIELD = 15                 # bytes 0x00-0x0E: the name and its NUL; byte 0x0F is always 0
QUEST_OFF = 0x3A                # word k (1-8) belongs to king k; word 0 is unused
GEMS_OFF = 0x4C
ARMOUR_OFF = 0x54
WEAPONS_OFF = 0x60
SPELLS_OFF = 0x80
TRANSPORTS_OFF = 0x96
LAST_OBJECT_OFF = 0xAA
OBJECTS_OFF = 0xB4
OBJECT_SIZE = 16
MAX_OBJECTS = 40
ALWAYS = 0xFFFF                 # stored for hands / skin / prayer / foot
NO_LANDMARK = 0xFFFF


class SaveFormatError(Exception):
    pass


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    offset: int
    size: int = 2
    maximum: int = 0xFFFF       # largest value the editor will write
    soft_max: Optional[int] = None  # largest value the game itself produces
    signed: bool = False
    group: str = ""
    tip: str = ""

    @property
    def max_value(self) -> int:
        return self.maximum


FIELDS: dict[str, Field] = {}


def _f(key, label, offset, **kw) -> Field:
    f = Field(key, label, offset, **kw)
    FIELDS[key] = f
    return f


_STAT_TIP = "The game keeps this at 9999 or less."
_ATTR_TIP = "The game never raises an attribute past 99; higher values are allowed but unusual."

_f("race", "Race", 0x10, maximum=len(O.RACES) - 1, group="character")
_f("class", "Class", 0x12, maximum=len(O.CLASSES) - 1, group="character")
_f("sex", "Sex", 0x14, maximum=len(O.SEXES) - 1, group="character")
_f("hits", "Hits", 0x16, maximum=O.STAT_MAX, signed=True, group="character",
   tip="Hit points. At 0 the character dies. Kings sell more for coin. " + _STAT_TIP)
for _i, (_k, _label) in enumerate(O.ATTRIBUTES):
    _f(_k, _label, 0x18 + 2 * _i, maximum=255, soft_max=O.ATTR_MAX, group="character", tip=_ATTR_TIP)
_f("coin", "Coin", 0x24, maximum=O.STAT_MAX, signed=True, group="character",
   tip="Counted in copper pence: 10 make a silver piece, 100 a gold crown. " + _STAT_TIP)
_f("exp", "Experience", 0x26, maximum=O.STAT_MAX, signed=True, group="character",
   tip="Level = experience / 1000 + 1. " + _STAT_TIP)
_f("food", "Food", 0x28, maximum=O.STAT_MAX, signed=True, group="character",
   tip="Eaten as you travel; at 0 the character starves. " + _STAT_TIP)
_f("ready_weapon", "Ready weapon", 0x2A, maximum=len(O.WEAPONS) - 1, group="equipment")
_f("ready_spell", "Ready spell", 0x2C, maximum=len(O.SPELLS) - 1, group="equipment")
_f("ready_armour", "Ready armour", 0x2E, maximum=len(O.ARMOUR) - 1, group="equipment")
_f("transport", "Riding", 0x30, maximum=len(O.TRANSPORTS) - 1, group="map",
   tip="What the character is riding. Changing it boards or leaves a vehicle the way the game's "
       "B)oard and X-it commands do, so the map stays consistent.")
_f("seed", "Dungeon seed", 0x32, group="map",
   tip="Chosen when the character was made; every dungeon's layout is generated from it.")
_f("x", "Map X", 0x34, maximum=O.MAP_W - 1, group="map")
_f("y", "Map Y", 0x36, maximum=O.MAP_H - 1, group="map")
_f("sound", "Sound", 0x38, maximum=1, group="map", tip="1 = sound on (the game's S)ound command).")
for _k in range(1, 9):
    _f(f"quest_{_k}", f"Quest of {O.KINGS[_k - 1]}", QUEST_OFF + 2 * _k, group="quests",
       tip=f"{O.quest_text(_k)}. 0 = not given, 65535 = on the quest, 1 = done (reward waiting).")
for _i, _n in enumerate(O.GEMS):
    _f(f"gem_{O.slug(_n.split()[0])}", _n, GEMS_OFF + 2 * _i, maximum=O.ITEM_MAX, group="gems")
for _base, _names, _prefix, _group in ((ARMOUR_OFF, O.ARMOUR, "armour", "armour"),
                                       (WEAPONS_OFF, O.WEAPONS, "weapon", "weapons"),
                                       (SPELLS_OFF, O.SPELLS, "spell", "spells"),
                                       (TRANSPORTS_OFF, O.TRANSPORTS, "transport", "transports")):
    for _i, _n in enumerate(_names[1:], start=1):
        _f(f"{_prefix}_{O.slug(_n)}", _n, _base + 2 * _i, maximum=O.ITEM_MAX, group=_group)
_f("vessels", "Enemy vessels destroyed", 0xA6, maximum=O.STAT_MAX, soft_max=99, group="quests",
   tip=f"{O.ACE_VESSELS} or more make the character a space ace.")
_f("landmark", "Last landmark visited", 0xA8, group="quests",
   tip="0-7, or 65535 for none. A landmark gives nothing when it was also the last one visited.")
_f("last_object", "Last map object", LAST_OBJECT_OFF, maximum=MAX_OBJECTS - 1, group="map",
   tip="Index of the last live map object (object 0 is the character).")
_f("steps", "Moves", 0xAC, size=4, maximum=0x7FFFFFFF, group="map",
   tip=f"Turns taken: the game adds one for every command, anywhere. Weapon shops sell more weapons "
       f"from {O.WEAPON_SHOP_STEP} moves; after {O.SHOP_MOVES} the shops sell everything they stock.")
_f("fuel", "Shuttle fuel", 0xB0, maximum=O.STAT_MAX, group="map",
   tip="The space shuttle's fuel; the game fills it to 1000 when a shuttle is bought.")
_f("shields", "Shuttle shields", 0xB2, maximum=O.STAT_MAX, group="map",
   tip="The space shuttle's shields; the game sets them to 1000 when a shuttle is bought.")

ITEM_LISTS = {
    "weapon": (WEAPONS_OFF, O.WEAPONS),
    "armour": (ARMOUR_OFF, O.ARMOUR),
    "spell": (SPELLS_OFF, O.SPELLS),
    "transport": (TRANSPORTS_OFF, O.TRANSPORTS),
    "gem": (GEMS_OFF, O.GEMS),
}
ITEM_TITLES = {"weapon": "Weapons", "armour": "Armour", "spell": "Spells", "transport": "Vehicles",
               "gem": "Gems"}
READY_FIELD = {"weapon": "ready_weapon", "armour": "ready_armour", "spell": "ready_spell"}


def item_key(kind: str, index: int) -> str:
    """The FIELDS key of one inventory entry, e.g. ('weapon', 5) -> 'weapon_sword'."""
    names = ITEM_LISTS[kind][1]
    if kind == "gem":
        return f"gem_{O.slug(names[index].split()[0])}"
    return f"{kind}_{O.slug(names[index])}"


@dataclass
class MapObject:
    """One of the 40 overworld objects: the character (object 0), vehicles and monsters."""
    tile: int                   # what it is: its EGATILES.BIN tile
    terrain: int                # the tile it stands on
    x: int
    y: int
    hits: int = 0               # monsters only
    extra: tuple = (0, 0, 0)    # always 0 in the game

    @property
    def name(self) -> str:
        return O.tile_name(self.tile)

    @property
    def is_monster(self) -> bool:
        return O.is_monster_tile(self.tile)

    @property
    def is_vehicle(self) -> bool:
        return O.is_vehicle_tile(self.tile)

    def pack(self) -> bytes:
        words = (self.tile, self.terrain, self.x, self.y, self.hits) + tuple(self.extra)
        return b"".join((w & 0xFFFF).to_bytes(2, "little") for w in words)

    @classmethod
    def unpack(cls, raw: bytes) -> "MapObject":
        w = [int.from_bytes(raw[i:i + 2], "little") for i in range(0, OBJECT_SIZE, 2)]
        hits = w[4] - 0x10000 if w[4] >= 0x8000 else w[4]
        return cls(w[0], w[1], w[2], w[3], hits, tuple(w[5:8]))


class PlayerData:
    def __init__(self, raw: bytes):
        if len(raw) != SAVE_SIZE:
            raise SaveFormatError(f"an Ultima I save is {SAVE_SIZE} bytes; this file has {len(raw)}")
        self.original = bytes(raw)
        self.data = bytearray(raw)

    @classmethod
    def load(cls, path) -> "PlayerData":
        with open(path, "rb") as fh:
            return cls(fh.read(SAVE_SIZE + 1))

    # -- raw access ----------------------------------------------------------------------
    def read_word(self, offset: int) -> int:
        return int.from_bytes(self.data[offset:offset + 2], "little")

    def write_word(self, offset: int, value: int):
        self.data[offset:offset + 2] = (value & 0xFFFF).to_bytes(2, "little")

    def get(self, key: str) -> int:
        f = FIELDS[key]
        v = int.from_bytes(self.data[f.offset:f.offset + f.size], "little")
        if f.signed and v >= 1 << (8 * f.size - 1):
            v -= 1 << (8 * f.size)
        return v

    def set(self, key: str, value: int):
        """Set a field. Position and transport keep the character's map icon in step."""
        f = FIELDS[key]
        value = int(value)
        if not 0 <= value <= f.max_value:
            raise ValueError(f"{f.label} must be between 0 and {f.max_value}")
        if key == "transport":
            self.set_transport(value)
        elif key in ("x", "y"):
            x, y = (value, self.get("y")) if key == "x" else (self.get("x"), value)
            self.move_player(x, y)
        else:
            self._put(f, value)

    def set_raw(self, key: str, value: int):
        """Write a field exactly as given, without the side effects of set()."""
        f = FIELDS[key]
        value = int(value)
        lo = -(1 << (8 * f.size - 1)) if f.signed else 0
        if not lo <= value < 1 << (8 * f.size):
            raise ValueError(f"{f.label} does not fit in {f.size} bytes")
        self._put(f, value)

    def _put(self, f: Field, value: int):
        mask = (1 << (8 * f.size)) - 1
        self.data[f.offset:f.offset + f.size] = (value & mask).to_bytes(f.size, "little")

    # -- name ----------------------------------------------------------------------------
    @property
    def name(self) -> str:
        raw = bytes(self.data[NAME_OFF:NAME_OFF + NAME_FIELD])
        return raw.split(b"\0")[0].decode("latin-1")

    @name.setter
    def name(self, value: str):
        enc = value.encode("latin-1", errors="replace")
        if not enc:
            raise ValueError("the name cannot be empty")
        if len(enc) > NAME_LEN:
            raise ValueError(f"the name can be at most {NAME_LEN} characters")
        if not all(32 <= c < 127 for c in enc):
            raise ValueError("use plain letters, digits and punctuation in the name")
        cur = bytes(self.data[NAME_OFF:NAME_OFF + NAME_FIELD])
        new = bytearray(cur)
        new[:len(enc)] = enc
        new[len(enc)] = 0
        if len(enc) < len(cur.split(b"\0")[0]):        # no old letters may show through
            new[len(enc):] = bytes(NAME_FIELD - len(enc))
        self.data[NAME_OFF:NAME_OFF + NAME_FIELD] = new

    # -- inventory -----------------------------------------------------------------------
    def count(self, kind: str, index: int) -> int:
        base, names = ITEM_LISTS[kind]
        if not 0 <= index < len(names):
            raise IndexError(index)
        return self.read_word(base + 2 * index)

    def set_count(self, kind: str, index: int, value: int):
        base, names = ITEM_LISTS[kind]
        if kind != "gem" and index == 0:
            raise ValueError(f"{names[0]} is always there and cannot be changed")
        if not 0 <= value <= O.ITEM_MAX:
            raise ValueError(f"a count must be between 0 and {O.ITEM_MAX}")
        self.write_word(base + 2 * index, value)
        ready = READY_FIELD.get(kind)
        if ready and value == 0 and self.get(ready) == index:
            self._put(FIELDS[ready], 0)          # nobody can hold what they no longer have

    def owned(self, kind: str) -> list[int]:
        names = ITEM_LISTS[kind][1]
        first = 0 if kind == "gem" else 1
        return [i for i in range(first, len(names)) if self.count(kind, i) > 0]

    def ready(self, kind: str, index: int):
        """Ready a weapon, armour or spell, as the game's R)eady command does."""
        if index and self.count(kind, index) == 0:
            raise ValueError(f"the character has no {ITEM_LISTS[kind][1][index]}")
        self.set(READY_FIELD[kind], index)

    # -- quests --------------------------------------------------------------------------
    def quest(self, king: int) -> int:
        return self.get(f"quest_{king}")

    def set_quest(self, king: int, state: int):
        if state not in (O.QUEST_NONE, O.QUEST_ACTIVE, O.QUEST_DONE):
            raise ValueError("a quest is 0 (not given), 1 (done) or 65535 (on the quest)")
        self.set(f"quest_{king}", state)

    def landmark(self) -> Optional[int]:
        v = self.get("landmark")
        return v if 0 <= v < len(O.LANDMARKS) else None

    # -- map objects ---------------------------------------------------------------------
    @property
    def object_count(self) -> int:
        """Number of live map objects (the save holds the index of the last one)."""
        last = self.get("last_object")
        return last + 1 if 0 <= last < MAX_OBJECTS else 1

    def object(self, i: int) -> MapObject:
        if not 0 <= i < MAX_OBJECTS:
            raise IndexError(i)
        off = OBJECTS_OFF + OBJECT_SIZE * i
        return MapObject.unpack(bytes(self.data[off:off + OBJECT_SIZE]))

    def set_object(self, i: int, obj: MapObject):
        if not 0 <= i < MAX_OBJECTS:
            raise IndexError(i)
        off = OBJECTS_OFF + OBJECT_SIZE * i
        self.data[off:off + OBJECT_SIZE] = obj.pack()

    def objects(self) -> list[MapObject]:
        return [self.object(i) for i in range(self.object_count)]

    def object_at(self, x: int, y: int) -> int:
        """Index of the live vehicle or monster at (x, y); -1 if there is none."""
        for i in range(1, self.object_count):
            o = self.object(i)
            if o.x == x and o.y == y:
                return i
        return -1

    def add_object(self, obj: MapObject) -> int:
        """Add a vehicle or monster after the last live object; returns its index."""
        n = self.object_count
        if n >= MAX_OBJECTS:
            raise ValueError(f"the map already holds the most objects the game allows ({MAX_OBJECTS})")
        if self.object_at(obj.x, obj.y) >= 0:
            raise ValueError(f"there is already something at {obj.x}, {obj.y}")
        self.set_object(n, obj)
        self._put(FIELDS["last_object"], n)
        return n

    def remove_object(self, i: int):
        """Remove object i (not the character), shifting the later ones down as the
        game does. Like the game, the record left behind past the end is kept."""
        n = self.object_count
        if not 1 <= i < n:
            raise ValueError("only vehicles and monsters can be removed")
        for k in range(i, n - 1):
            self.set_object(k, self.object(k + 1))
        self._put(FIELDS["last_object"], n - 2)

    def player_object(self) -> MapObject:
        return self.object(0)

    def move_player(self, x: int, y: int, terrain: Optional[int] = None):
        """Put the character at (x, y). Whether they may stand there is for the caller
        to check (GameData.check_move); ``terrain`` is the map tile there, if known."""
        if not (0 <= x < O.MAP_W and 0 <= y < O.MAP_H):
            raise ValueError(f"the map is {O.MAP_W} x {O.MAP_H} squares; {x}, {y} is outside it")
        self._put(FIELDS["x"], x)
        self._put(FIELDS["y"], y)
        p = self.player_object()
        p.x, p.y = x, y
        if terrain is not None:
            p.terrain = terrain
        self.set_object(0, p)

    def set_transport(self, transport: int, terrain: Optional[int] = None):
        """Get on or off a vehicle the way the game's B)oard and X-it commands do.

        Getting off leaves the vehicle on the map at the character's square
        (``terrain`` is the map tile there, if known). Getting on boards a vehicle
        of that kind standing on the character's square if there is one, and
        otherwise conjures one, counting it as owned.
        """
        if not 0 <= transport < len(O.TRANSPORTS):
            raise ValueError(f"transport must be 0-{len(O.TRANSPORTS) - 1}")
        current = self.get("transport")
        if transport == current:
            return
        x, y = self.get("x"), self.get("y")
        p = self.player_object()
        if current != 0:                              # X-it
            vehicle = p.tile if O.is_vehicle_tile(p.tile) else O.TRANSPORT_TILES[current]
            under = terrain if terrain is not None else (p.terrain if p.terrain <= O.TILE_DUNGEON else 1)
            if self.object_at(x, y) < 0 and self.object_count < MAX_OBJECTS:
                self.add_object(MapObject(vehicle, under, x, y))
            p.terrain = vehicle
            p.tile = O.TILE_PLAYER
            self._put(FIELDS["transport"], 0)
        if transport != 0:                            # B)oard
            here = self.object_at(x, y)
            if here >= 0 and O.VEHICLE_TILE_TRANSPORT.get(self.object(here).tile) == transport:
                p.tile = self.object(here).tile
                self.remove_object(here)
            else:
                p.tile = O.TRANSPORT_TILES[transport]
                if self.count("transport", transport) == 0:
                    self.set_count("transport", transport, 1)
            self._put(FIELDS["transport"], transport)
        self.set_object(0, p)

    # -- derived -------------------------------------------------------------------------
    @property
    def level(self) -> int:
        return O.level_for_exp(self.get("exp"))

    @property
    def land(self) -> int:
        return O.land_of(self.get("x"), self.get("y"))

    def is_space_ace(self) -> bool:
        return self.get("vessels") >= O.ACE_VESSELS

    # -- validation ----------------------------------------------------------------------
    def looks_valid(self) -> bool:
        name = bytes(self.data[NAME_OFF:NAME_OFF + NAME_FIELD]).split(b"\0")
        return (len(name) > 1 and bool(name[0]) and all(32 <= c < 127 for c in name[0])
                and self.get("race") < len(O.RACES) and self.get("class") < len(O.CLASSES)
                and self.get("sex") < len(O.SEXES))

    def warnings(self) -> list[str]:
        w = []
        if not self.looks_valid():
            w.append("The name, race, class or sex cannot be read; this may not be an Ultima I save.")
        x, y = self.get("x"), self.get("y")
        if not (0 <= x < O.MAP_W and 0 <= y < O.MAP_H):
            w.append(f"The map position {x}, {y} is outside the map.")
        transport = self.get("transport")
        if transport >= len(O.TRANSPORTS):
            w.append(f"The character is riding transport {transport}, which does not exist.")
        if not 0 <= self.get("last_object") < MAX_OBJECTS:
            w.append(f"The map object count ({self.get('last_object')}) is out of range.")
        else:
            p = self.player_object()
            if (p.x, p.y) != (x, y):
                w.append("The character's map icon is not where the character is.")
            if transport < len(O.TRANSPORTS):
                ok = (p.tile == O.TILE_PLAYER if transport == 0
                      else O.VEHICLE_TILE_TRANSPORT.get(p.tile) == transport)
                if not ok:
                    w.append("The character's map icon does not match what they are riding.")
        for kind, (base, names) in ITEM_LISTS.items():
            if kind != "gem" and self.read_word(base) != ALWAYS:
                w.append(f"The '{names[0]}' entry is not the usual 65535.")
        for kind, ready in READY_FIELD.items():
            i = self.get(ready)
            names = ITEM_LISTS[kind][1]
            if i >= len(names):
                w.append(f"{FIELDS[ready].label} is {i}, which is not a known {kind}.")
            elif i and self.count(kind, i) == 0:
                w.append(f"{FIELDS[ready].label} is {names[i]}, but the character has none.")
        if self.get("hits") <= 0:
            w.append("Hits are 0 or less: the character is dead.")
        elif self.get("food") <= 0:
            w.append("Food is 0: the character is starving.")
        return w

    # -- output --------------------------------------------------------------------------
    def to_bytes(self) -> bytes:
        return bytes(self.data)

    def is_modified(self) -> bool:
        return bytes(self.data) != self.original

    def describe(self) -> str:
        race, cls = self.get("race"), self.get("class")
        race_s = O.RACES[race] if race < len(O.RACES) else f"race {race}"
        cls_s = O.CLASSES[cls] if cls < len(O.CLASSES) else f"class {cls}"
        return f"Level {self.level} {race_s} {cls_s}"

    def where(self) -> str:
        return f"{O.LANDS[self.land]} ({self.get('x')}, {self.get('y')})"

    def summary(self) -> str:
        return f"{self.name}, {self.describe().lower()} - {self.where()}"
