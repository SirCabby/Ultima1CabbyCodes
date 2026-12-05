"""Command-line interface:  python3 -m u1save COMMAND ...

  list   [PATH]                 list the characters in the save folder
  show   SLOT                   print the character, inventory, quests and map
  set    SLOT key=value ...     change fields (a backup is made first)
  goto   SLOT PLACE             move the character next to a town, castle, landmark
                                or dungeon (name or number, see "places")
  check  [PATH]                 verify that every save reads and writes back identically
  fields                        list the field names usable with "set"
  places                        list the places on the map

SLOT is a PLAYERn.U1 file, or a save folder followed by the slot number
(e.g. "cloud_saves 1"). PATH defaults to the current folder.
"""

from __future__ import annotations

import os
import sys

from . import objects as O
from .gamedata import GameData
from .player import FIELDS, ITEM_LISTS, ITEM_TITLES, PlayerData
from .savegame import SaveSlot, find_save_root, list_slot_files


def _root(args) -> str:
    root = find_save_root(args[0] if args else os.getcwd())
    if not root:
        sys.exit("no PLAYER1.U1-PLAYER4.U1 found; pass the game's save folder (with GOG: cloud_saves)")
    return root


def _slot(args) -> tuple[SaveSlot, list]:
    """Parse 'FILE' or 'FOLDER N' from the front of args."""
    if not args:
        sys.exit("give a PLAYERn.U1 file, or a save folder and a slot number")
    if os.path.isfile(args[0]):
        return SaveSlot(args[0]), args[1:]
    root = _root(args[:1])
    rest = args[1:]
    files = list_slot_files(root)
    if rest and rest[0].isdigit():
        n = int(rest[0])
        rest = rest[1:]
        match = [f for f in files if SaveSlot(f).number == n]
        if not match:
            sys.exit(f"there is no slot {n} in {root}")
        return SaveSlot(match[0]), rest
    if len(files) == 1:
        return SaveSlot(files[0]), rest
    sys.exit(f"{root} holds {len(files)} saves; add the slot number")


def cmd_list(args):
    root = _root(args)
    print(f"Save folder: {root}")
    for path in list_slot_files(root):
        s = SaveSlot(path)
        print(f"  {s.label}  {s.file_name:11} {s.player.summary()}")


def cmd_show(args):
    s, _ = _slot(args)
    pd = s.player
    gd = GameData.load(search_from=s.root)
    print(f"{s.file_name}: {pd.name}, {pd.describe().lower()} ({O.SEXES[pd.get('sex') & 1].lower()})")
    print("  " + "  ".join(f"{label[:3].upper()} {pd.get(k)}" for k, label in O.ATTRIBUTES))
    gold, silver, copper = O.coin_breakdown(pd.get("coin"))
    print(f"  Hits {pd.get('hits')}  Food {pd.get('food')}  Experience {pd.get('exp')}  "
          f"Coin {pd.get('coin')} ({gold} gold, {silver} silver, {copper} copper)")
    for kind, (_, names) in ITEM_LISTS.items():
        have = [f"{names[i]}{' x' + str(pd.count(kind, i)) if pd.count(kind, i) > 1 else ''}"
                for i in pd.owned(kind)]
        print(f"  {ITEM_TITLES[kind]:11} {', '.join(have) or '-'}")
    print(f"  Ready: {O.WEAPONS[pd.get('ready_weapon') % 16]}, {O.ARMOUR[pd.get('ready_armour') % 6]}, "
          f"{O.SPELLS[pd.get('ready_spell') % 11]}")
    riding = pd.get("transport")
    here = gd.describe_square(pd.get("x"), pd.get("y"))
    print(f"  {pd.where()}{', at ' + here if here else ''}; "
          f"{'on foot' if riding == 0 else 'riding a ' + O.TRANSPORTS[riding % 8].lower()}")
    for k in range(1, 9):
        state = dict(O.QUEST_STATES).get(pd.quest(k), str(pd.quest(k)))
        if pd.quest(k):
            print(f"  Quest of {O.KINGS[k - 1]}: {O.quest_text(k)} - {state} (reward: {O.quest_reward(k)})")
    lm = pd.landmark()
    print(f"  Enemy vessels destroyed {pd.get('vessels')}{' (space ace)' if pd.is_space_ace() else ''}; "
          f"last landmark: {O.LANDMARKS[lm] if lm is not None else 'none'}")
    print(f"  Moves {pd.get('steps')}: {O.shops_text(pd.get('steps'))}")
    others = pd.objects()[1:]
    if others:
        print("  On the map: " + ", ".join(f"{o.name} at {o.x},{o.y}" for o in others))
    for w in pd.warnings():
        print("  WARNING:", w)


def _find_place(text: str) -> int:
    if text.isdigit() and 1 <= int(text) <= O.NUM_PLACES:
        return int(text)
    low = text.lower()
    exact = [n for n in range(1, O.NUM_PLACES + 1) if O.PLACES[n].lower() in (low, "the " + low)]
    if exact:
        return exact[0]
    hits = [n for n in range(1, O.NUM_PLACES + 1) if low in O.PLACES[n].lower()]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        sys.exit(f"no place called {text!r}; see 'places'")
    sys.exit(f"{text!r} could be: " + ", ".join(O.PLACES[n] for n in hits))


def cmd_goto(args):
    s, rest = _slot(args)
    if not rest:
        sys.exit("usage: goto SLOT PLACE")
    n = _find_place(" ".join(rest))
    gd = GameData.load(search_from=s.root)
    pd = s.player
    if not gd.has_map:
        sys.exit("the game's MAP.BIN is needed to find a safe square; run this from the game folder")
    px, py = O.PLACE_XY[n]
    spot = gd.nearest_free(pd, px, py, radius=1) if pd.get("transport") == 0 else None
    if spot is None:
        sys.exit("no square next to that place can be reached with the current transport; get off first")
    pd.move_player(*spot, terrain=gd.tile_at(*spot))
    backup = s.save()
    print(f"moved to {spot[0]},{spot[1]} at {O.PLACES[n]}\nsaved {s.path}\nbackup in {backup}")


def cmd_set(args):
    s, rest = _slot(args)
    if not rest:
        sys.exit("usage: set SLOT key=value [key=value ...]")
    pd = s.player
    gd = None
    for pair in rest:
        key, _, value = pair.partition("=")
        try:
            if key == "name":
                pd.name = value
            elif key in ("x", "y", "transport"):
                gd = gd or GameData.load(search_from=s.root)
                v = int(value, 0)
                if key == "transport":
                    pd.set_transport(v, terrain=gd.tile_at(pd.get("x"), pd.get("y")))
                else:
                    x, y = (v, pd.get("y")) if key == "x" else (pd.get("x"), v)
                    pd.move_player(x, y, terrain=gd.tile_at(x, y))
            elif key in FIELDS:
                pd.set(key, int(value, 0))
            else:
                sys.exit(f"unknown field {key!r}; see 'fields'")
        except ValueError as e:
            sys.exit(f"{key}: {e}")
    if gd is not None and gd.has_map:
        ok, why = gd.check_move(pd, pd.get("x"), pd.get("y"))
        if not ok:
            sys.exit(f"not saved: the character cannot stand at {pd.get('x')},{pd.get('y')} ({why})")
    if not s.modified:
        print("nothing changed")
        return
    backup = s.save()
    print(f"saved {s.path}\nbackup in {backup}")


def cmd_check(args):
    root = _root(args)
    ok = True
    for path in list_slot_files(root):
        s = SaveSlot(path)
        pd = s.player
        same = pd.to_bytes() == pd.original and PlayerData(pd.to_bytes()).to_bytes() == pd.original
        warnings = pd.warnings()
        status = "OK" if same and pd.looks_valid() else "PROBLEM"
        ok &= status == "OK"
        print(f"{s.file_name}: {status}  round-trip={same}  {pd.summary()}")
        for w in warnings:
            print("    note:", w)
    sys.exit(0 if ok else 1)


def cmd_fields(_args):
    for k, f in FIELDS.items():
        print(f"  {k:24} {f.label} (0-{f.max_value})")
    print("  name                     character name (up to 14 letters)")


def cmd_places(_args):
    for n in range(1, O.NUM_PLACES + 1):
        x, y = O.PLACE_XY[n]
        print(f"  {n:2}  {O.place_kind(n):8} {O.PLACES[n]:32} {x:3},{y:3}  {O.LANDS[O.land_of(x, y)]}")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return
    cmds = {"list": cmd_list, "show": cmd_show, "set": cmd_set, "goto": cmd_goto, "check": cmd_check,
            "fields": cmd_fields, "places": cmd_places}
    if argv[0] not in cmds:
        sys.exit(f"unknown command {argv[0]!r}\n{__doc__}")
    cmds[argv[0]](argv[1:])


if __name__ == "__main__":
    main()
