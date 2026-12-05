"""Core-library tests. Run:  python3 -m unittest discover -s tests

Most tests use a save built from scratch (u1testdata.synthetic_save), so they
need nothing from the game. Others read the real saves in $U1_SAVES and the game
files in $U1_GAME (see u1testdata); those are skipped when the files are missing.
"""

import contextlib
import io
import os
import re
import shutil
import tempfile
import time
import unittest

from u1testdata import game_dir, gamedata, real_save_paths, synthetic_save

from u1save import objects as O
from u1save.__main__ import main as cli
from u1save.gamedata import GameData, decode_map, find_ci, probe_path
from u1save.player import (FIELDS, MAX_OBJECTS, OBJECTS_OFF, MapObject, PlayerData,
                           SaveFormatError, item_key)
from u1save.savegame import BACKUP_DIR_NAME, KEEP_BACKUPS, SaveSlot, find_save_root, list_slot_files

REAL = real_save_paths()


def read(path: str) -> bytes:
    with open(path, "rb") as fh:
        return fh.read()


def changed_offsets(a: bytes, b: bytes) -> set:
    return {i for i in range(len(a)) if a[i] != b[i]}


class TableTests(unittest.TestCase):
    def test_places(self):
        self.assertEqual(len(O.PLACES), O.NUM_PLACES + 1)
        self.assertEqual(len(O.PLACE_XY), O.NUM_PLACES + 1)
        kinds = [O.place_kind(n) for n in range(1, O.NUM_PLACES + 1)]
        self.assertEqual([kinds.count(k) for k in O.PLACE_KINDS], [32, 8, 8, 36])
        self.assertEqual(len(set(O.PLACE_XY[1:])), O.NUM_PLACES)             # no two places share a square
        for n in range(1, O.NUM_PLACES + 1):
            x, y = O.PLACE_XY[n]
            self.assertTrue(0 <= x < O.MAP_W and 0 <= y < O.MAP_H)
        # eight towns in each land, two castles in each land
        for land in range(4):
            towns = [n for n in range(1, 33) if O.place_land(n) == land]
            self.assertEqual(len(towns), 8)
            self.assertEqual([k for k in range(1, 9) if O.land_of(*O.PLACE_XY[32 + k]) == land],
                             [2 * land + 1, 2 * land + 2])

    def test_quests(self):
        for k in range(1, 9):
            kind, target = O.QUEST_TARGETS[k]
            self.assertEqual(kind, "find" if k % 2 else "kill")
            if kind == "find":
                lm_land = O.place_land(O.FIRST_LANDMARK + target)
                self.assertNotEqual(lm_land, O.king_land(k), "a king sends you to another land")
                self.assertEqual(O.quest_for_landmark(target), k)
        self.assertEqual([O.quest_reward(k) for k in range(1, 9)],
                         ["strength", "red gem", "strength", "green gem", "strength", "blue gem", "strength",
                          "white gem"])
        self.assertEqual([O.gem_king(g) for g in range(4)], [2, 4, 6, 8])
        self.assertEqual([O.strength_reward(s) for s in (10, 91, 92, 98, 99, 100, 106, 107, 255)],
                         [11, 1, 1, 1, 0, 1, 1, -1, -19])

    def test_shops(self):
        self.assertEqual([O.weapons_on_sale(m) for m in (0, 1499, 1500, 2999, 3000, 3001, 10 ** 6)],
                         [2, 2, 3, 3, 4, 5, 5])
        self.assertEqual([O.WEAPONS[i] for i in O.town_weapons(1)],               # Britian
                         ["Mace", "Rope & Spikes", "Great Sword", "Amulet", "Staff"])
        self.assertEqual([O.WEAPONS[i] for i in O.town_weapons(2)],               # Moon
                         ["Dagger", "Axe", "Sword", "Bow & Arrows", "Wand"])
        self.assertEqual([O.weapon_on_sale_from(i) for i in range(1, len(O.WEAPONS))],
                         [0, 0, 0, 0, 1500, 1500, 3000, 3000, 3001, 3001] + [None] * 5)
        self.assertIn("2 of their five weapons (a third at 1,500 moves)", O.shops_text(0))
        self.assertIn("3 of their five weapons (a fourth at 3,000 moves)", O.shops_text(2999))
        self.assertIn("4 of their five weapons. After 3,000", O.shops_text(3000))
        self.assertTrue(O.shops_text(3001).startswith("The shops sell everything they stock"))

    def test_levels_and_coin(self):
        self.assertEqual([O.level_for_exp(e) for e in (0, 999, 1000, 6999, 7000, 9999)], [1, 1, 2, 7, 8, 10])
        self.assertEqual(O.level_for_exp(O.PRINCESS_EXP), 8)
        self.assertEqual(O.coin_breakdown(175), (1, 7, 5))
        self.assertEqual(O.coin_breakdown(9999), (99, 9, 9))

    def test_movement_rules(self):
        """The game's own refusals (OUT.EXE): woods stop aircars, boats need water, mountains stop all."""
        W, G, T, M, TOWN = O.TILE_WATER, O.TILE_GRASS, O.TILE_WOODS, O.TILE_MOUNTAINS, O.TILE_TOWN
        expect = {  # transport: (water, grass, woods, mountains, town)
            0: (False, True, True, False, True), 1: (False, True, True, False, True),
            2: (False, True, True, False, True), 3: (True, False, False, False, False),
            4: (True, False, False, False, False), 5: (True, True, False, False, True),
            6: (False, False, False, False, False), 7: (False, False, False, False, False),
        }
        for t, row in expect.items():
            got = tuple(O.can_enter(tile, t)[0] for tile in (W, G, T, M, TOWN))
            self.assertEqual(got, row, O.TRANSPORTS[t])
        self.assertFalse(O.can_enter(O.monster_tile(5), 0)[0])
        self.assertTrue(O.can_enter(14, 0)[0], "walking onto a frigate's square boards it")

    def test_tile_names(self):
        self.assertEqual(O.tile_name(11), "Horse")
        self.assertEqual(O.tile_name(15), "Frigate")
        self.assertEqual(O.tile_name(19), "Ness creature")
        self.assertEqual(O.tile_name(48), "Wandering warlock")
        self.assertEqual(O.slug("Rope & Spikes"), "rope_spikes")


class FieldTests(unittest.TestCase):
    def setUp(self):
        self.raw = synthetic_save()
        self.pd = PlayerData(self.raw)

    def test_size_is_checked(self):
        with self.assertRaises(SaveFormatError):
            PlayerData(self.raw[:-1])
        with self.assertRaises(SaveFormatError):
            PlayerData(self.raw + b"\0")

    def test_fields_do_not_overlap(self):
        used = {}
        for key, f in FIELDS.items():
            for i in range(f.offset, f.offset + f.size):
                self.assertNotIn(i, used, f"{key} overlaps {used.get(i)}")
                used[i] = key
        self.assertLess(max(used), OBJECTS_OFF)

    def test_every_field_round_trips_and_touches_only_its_bytes(self):
        for key, f in FIELDS.items():
            if key in ("x", "y", "transport"):
                continue                                  # these keep the map object in step too
            with self.subTest(field=key):
                pd = PlayerData(self.raw)
                v = min(f.max_value, 7 if f.max_value >= 7 else f.max_value)
                if pd.get(key) == v:
                    v = 0 if v else 1
                pd.set(key, v)
                self.assertEqual(pd.get(key), v)
                self.assertTrue(changed_offsets(self.raw, pd.to_bytes()) <= set(range(f.offset, f.offset + f.size)))
                self.assertEqual(PlayerData(pd.to_bytes()).get(key), v)

    def test_known_offsets(self):
        """Spot checks against the ModdingWiki table."""
        expect = {"hits": 0x16, "str": 0x18, "int": 0x22, "coin": 0x24, "exp": 0x26, "food": 0x28,
                  "x": 0x34, "y": 0x36, "quest_1": 0x3C, "quest_8": 0x4A, "gem_red": 0x4C, "gem_white": 0x52,
                  "armour_leather_armor": 0x56, "weapon_dagger": 0x62, "weapon_blaster": 0x7E,
                  "spell_open": 0x82, "spell_kill": 0x94, "transport_horse": 0x98,
                  "transport_time_machine": 0xA4, "vessels": 0xA6}
        for key, off in expect.items():
            self.assertEqual(FIELDS[key].offset, off, key)
        self.assertEqual(item_key("weapon", 4), "weapon_rope_spikes")

    def test_ranges(self):
        with self.assertRaises(ValueError):
            self.pd.set("hits", O.STAT_MAX + 1)
        with self.assertRaises(ValueError):
            self.pd.set("race", 4)
        with self.assertRaises(ValueError):
            self.pd.set("str", -1)
        self.pd.set_raw("hits", -5)                       # raw writes may go outside the normal range
        self.assertEqual(self.pd.get("hits"), -5)
        self.assertIn("dead", " ".join(self.pd.warnings()))

    def test_name(self):
        pd = self.pd
        pd.name = "Lord Kalamazoo"                        # 14 letters, the most
        self.assertEqual(pd.name, "Lord Kalamazoo")
        self.assertEqual(pd.data[14], 0)
        pd.name = "Al"
        self.assertEqual(pd.name, "Al")
        self.assertEqual(bytes(pd.data[2:15]), bytes(13), "no letters of the old name are left")
        for bad in ("", "x" * 15, "Zoë"):
            with self.assertRaises(ValueError):
                pd.name = bad
        self.assertEqual(pd.data[15], 0)

    def test_name_keeps_bytes_after_terminator_when_growing(self):
        raw = bytearray(self.raw)
        raw[10:13] = b"xyz"                               # junk the game left after the name
        pd = PlayerData(bytes(raw))
        pd.name = "Testers"
        self.assertEqual(bytes(pd.data[10:13]), b"xyz")

    def test_inventory(self):
        pd = self.pd
        pd.set_count("weapon", 15, 2)
        self.assertEqual(pd.get("weapon_blaster"), 2)
        self.assertEqual(pd.owned("weapon"), [1, 15])
        pd.ready("weapon", 15)
        self.assertEqual(pd.get("ready_weapon"), 15)
        pd.set_count("weapon", 15, 0)                     # cannot hold what you no longer have
        self.assertEqual(pd.get("ready_weapon"), 0)
        with self.assertRaises(ValueError):
            pd.ready("armour", 5)
        with self.assertRaises(ValueError):
            pd.set_count("spell", 0, 3)                   # prayer is always known
        with self.assertRaises(ValueError):
            pd.set_count("gem", 0, 256)
        pd.set_count("gem", 0, 1)
        self.assertEqual(pd.owned("gem"), [0])
        for kind in ("weapon", "armour", "spell", "transport"):
            self.assertEqual(pd.count(kind, 0), 0xFFFF)

    def test_quests(self):
        pd = self.pd
        pd.set_quest(3, O.QUEST_ACTIVE)
        self.assertEqual(pd.read_word(0x3A + 6), 0xFFFF)
        pd.set_quest(3, O.QUEST_DONE)
        self.assertEqual(pd.quest(3), 1)
        with self.assertRaises(ValueError):
            pd.set_quest(3, 2)
        self.assertIsNone(pd.landmark())
        pd.set("landmark", 7)
        self.assertEqual(pd.landmark(), 7)

    def test_level_and_where(self):
        pd = self.pd
        pd.set("exp", 7000)
        self.assertEqual(pd.level, 8)
        self.assertEqual(pd.land, 0)
        self.assertIn("Lands of Lord British (45, 36)", pd.summary())
        self.assertEqual(pd.warnings(), [])


class MapObjectTests(unittest.TestCase):
    def setUp(self):
        self.raw = synthetic_save(objects=[(11, 1, 46, 36, 0), (O.monster_tile(10), 1, 50, 40, 20),
                                           (14, 0, 38, 38, 0)])
        self.pd = PlayerData(self.raw)

    def test_objects(self):
        pd = self.pd
        self.assertEqual(pd.object_count, 4)
        self.assertEqual([o.name for o in pd.objects()], ["Player", "Horse", "Orc", "Frigate"])
        self.assertEqual(pd.object_at(50, 40), 2)
        self.assertEqual(pd.object_at(45, 36), -1, "the character is not counted")
        self.assertTrue(pd.object(2).is_monster)
        self.assertEqual(MapObject.unpack(pd.object(2).pack()), pd.object(2))

    def test_remove_shifts_down_like_the_game(self):
        pd = self.pd
        last = pd.object(3)
        pd.remove_object(1)
        self.assertEqual(pd.object_count, 3)
        self.assertEqual([o.name for o in pd.objects()], ["Player", "Orc", "Frigate"])
        self.assertEqual(pd.object(3), last, "the record past the end is left as it was")
        with self.assertRaises(ValueError):
            pd.remove_object(0)

    def test_add_and_limit(self):
        pd = self.pd
        with self.assertRaises(ValueError):
            pd.add_object(MapObject(12, 1, 46, 36))      # the horse's square
        n = pd.object_count
        for i in range(MAX_OBJECTS - n):
            pd.add_object(MapObject(12, 1, 60 + i, 60))
        self.assertEqual(pd.object_count, MAX_OBJECTS)
        with self.assertRaises(ValueError):
            pd.add_object(MapObject(12, 1, 100, 100))

    def test_move_keeps_icon_in_step(self):
        pd = self.pd
        pd.move_player(41, 38, terrain=O.TILE_GRASS)
        self.assertEqual((pd.get("x"), pd.get("y")), (41, 38))
        self.assertEqual((pd.object(0).x, pd.object(0).y), (41, 38))
        pd.set("x", 44)
        self.assertEqual(pd.object(0).x, 44)
        with self.assertRaises(ValueError):
            pd.move_player(168, 0)
        self.assertEqual(pd.warnings(), [])

    def test_board_existing_and_exit(self):
        pd = self.pd
        pd.move_player(46, 36)                            # onto the horse
        pd.set_transport(1)
        self.assertEqual(pd.get("transport"), 1)
        self.assertEqual(pd.object(0).tile, 11)
        self.assertEqual(pd.object_count, 3, "the boarded horse leaves the object list")
        self.assertEqual(pd.warnings(), [])
        pd.move_player(47, 36)
        pd.set_transport(0, terrain=O.TILE_GRASS)         # X-it leaves it where it stands
        self.assertEqual(pd.object(0).tile, O.TILE_PLAYER)
        self.assertEqual(pd.object(0).terrain, 11, "the character now stands on the horse")
        i = pd.object_at(47, 36)
        self.assertEqual((pd.object(i).tile, pd.object(i).terrain), (11, O.TILE_GRASS))
        self.assertEqual(pd.warnings(), [])

    def test_conjured_vehicle_is_owned(self):
        pd = self.pd
        self.assertEqual(pd.count("transport", 5), 0)
        pd.set_transport(5)
        self.assertEqual(pd.object(0).tile, 16)
        self.assertEqual(pd.count("transport", 5), 1)
        pd.set("transport", 2)                            # straight from aircar to cart
        self.assertEqual(pd.object(0).tile, 12)
        self.assertGreaterEqual(pd.object_at(45, 36), 1, "the aircar was left behind")

    def test_captured_ship_counts_as_frigate(self):
        pd = PlayerData(synthetic_save(objects=[(15, 0, 46, 36, 0)]))
        pd.move_player(46, 36)
        pd.set_transport(4)
        self.assertEqual(pd.object(0).tile, 15)
        self.assertEqual(pd.warnings(), [])


@unittest.skipUnless(REAL, "no real saves found ($U1_SAVES)")
class RealSaveTests(unittest.TestCase):
    def test_round_trip_is_byte_identical(self):
        for path in REAL:
            with self.subTest(save=os.path.basename(path)):
                raw = read(path)
                pd = PlayerData(raw)
                self.assertEqual(pd.to_bytes(), raw)
                self.assertFalse(pd.is_modified())
                self.assertTrue(pd.looks_valid())

    def test_icon_matches_position(self):
        for path in REAL:
            pd = PlayerData.load(path)
            p = pd.player_object()
            self.assertEqual((p.x, p.y), (pd.get("x"), pd.get("y")))


@unittest.skipUnless(game_dir(), "Ultima I game files not found ($U1_GAME)")
class GameDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gd = gamedata()

    def test_map_matches_places(self):
        gd = self.gd
        self.assertTrue(gd.has_map and gd.has_tiles)
        self.assertEqual(gd.problems, [])
        self.assertEqual(len(gd.tiles), O.NUM_TILES)
        self.assertEqual(gd.tile_at(40, 38), O.TILE_CASTLE)
        self.assertEqual(gd.describe_square(39, 39), "Britian")
        self.assertEqual(gd.tile_at(45, 36), O.TILE_GRASS)
        self.assertEqual(gd.tile_at(38, 38), O.TILE_WATER)

    def test_tables_match_the_game(self):
        """The built-in place coordinates and item names are the game's own (OUT.EXE)."""
        exe = read(find_ci(game_dir(), "OUT.EXE"))
        xs = bytes(x for x, _ in O.PLACE_XY[1:])
        ys = bytes(y for _, y in O.PLACE_XY[1:])
        self.assertIn(xs + ys, exe)
        for names in (O.WEAPONS, O.SPELLS[1:], O.ARMOUR[1:], O.TRANSPORTS[1:]):
            self.assertIn(b"\0".join(n.encode() for n in names), exe)
        for name in O.TOWNS + O.CASTLES + O.LANDMARKS + O.DUNGEONS:
            self.assertIn(name.encode(), exe)

    def test_quests_match_the_game(self):
        """OUT.EXE: odd kings want a landmark found and give strength, even kings want a
        monster slain and give a gem; the same king number decides both."""
        exe = read(find_ci(game_dir(), "OUT.EXE"))
        img = exe[int.from_bytes(exe[8:10], "little") * 16:]          # the program after its header
        ds = int.from_bytes(img[1:3], "little") * 16                    # it starts: mov ax, DGROUP

        def mov_ax(text: bytes) -> bytes:                               # mov ax, offset of that message
            start = img.rindex(b"\0", ds, img.index(text, ds)) + 1
            return b"\xb8" + (start - ds).to_bytes(2, "little")

        def target(after: int, rel: bytes) -> int:                      # where a near jmp or call goes
            return (after + int.from_bytes(rel, "little")) & 0xFFFF

        # giving a quest: test [king], 1; je kill; jmp find
        (give,) = re.finditer(rb"\xf7\x06(..)\x01\x00\x74\x03\xe9(..)", img, re.S)
        self.assertEqual(img[give.end():give.end() + 3], mov_ax(b"Go now and kill a"))
        find = target(give.end(), give.group(2))
        self.assertEqual(img[find:find + 3], mov_ax(b"Go forth and find"))
        # the reward: test [king], 1; je even; call odd_reward; jmp; call even_reward
        (reward,) = re.finditer(rb"\xf7\x06(..)\x01\x00\x74\x05\xe8(..)\xeb\x03\xe8(..)", img, re.S)
        self.assertEqual(reward.group(1), give.group(1))
        odd = target(reward.start() + 11, reward.group(2))
        even = target(reward.start() + 16, reward.group(3))
        odd_code, even_code = (img[fn:img.index(b"\x5d\xc3", fn)] for fn in (odd, even))  # to pop bp; ret
        self.assertIn(mov_ax(b" of strength."), odd_code)
        for gem in O.GEMS:
            self.assertIn(mov_ax(gem.lower().encode()), even_code)
            self.assertNotIn(mov_ax(gem.lower().encode()), odd_code)
        for k in range(1, 9):
            self.assertEqual((O.QUEST_TARGETS[k][0], O.quest_reward(k) == "strength"),
                             ("find", True) if k % 2 else ("kill", False), O.KINGS[k - 1])

    def test_shops_match_the_game(self):
        """OUT.EXE: the weapon, armour and transport shops compare the move count with
        SHOP_MOVES, and the weapon shop divides it by WEAPON_SHOP_STEP."""
        exe = read(find_ci(game_dir(), "OUT.EXE"))

        def long_op(n: int) -> bytes:                                   # xor cx, cx; mov dx, n; call
            return b"\x33\xc9\xba" + n.to_bytes(2, "little") + b"\xe8"
        self.assertEqual(exe.count(long_op(O.SHOP_MOVES)), 3)
        self.assertEqual(exe.count(long_op(O.WEAPON_SHOP_STEP)), 1)

    def test_check_move(self):
        gd = self.gd
        pd = PlayerData(synthetic_save(objects=[(14, 0, 38, 38, 0), (O.monster_tile(5), 1, 46, 36, 30)]))
        self.assertTrue(gd.check_move(pd, 41, 38)[0])
        self.assertFalse(gd.check_move(pd, 37, 38)[0], "water")
        self.assertTrue(gd.check_move(pd, 38, 38)[0], "a frigate on the water can be walked onto")
        self.assertFalse(gd.check_move(pd, 46, 36)[0], "a bear is there")
        self.assertFalse(gd.check_move(pd, 30, 30)[0], "mountains")
        self.assertEqual(gd.nearest_free(pd, 37, 38), (38, 38), "the frigate's square is nearest")
        self.assertEqual(gd.nearest_free(PlayerData(synthetic_save()), 37, 38), (39, 38))

    def test_leaving_vehicles(self):
        gd = self.gd
        self.assertTrue(gd.can_leave_vehicle(45, 36)[0])
        self.assertFalse(gd.can_leave_vehicle(40, 38)[0], "not on a castle")
        self.assertTrue(gd.can_leave_vehicle(38, 38)[0], "water next to land")
        ocean = next((x, y) for y in range(O.MAP_H) for x in range(O.MAP_W)
                     if all(gd.tile_at(x + dx, y + dy) == 0 for dx in range(-2, 3) for dy in range(-2, 3)))
        self.assertFalse(gd.can_leave_vehicle(*ocean)[0], "no land within two squares")
        pd = PlayerData(synthetic_save())
        self.assertFalse(gd.check_transport(pd, 4)[0], "no frigate on grass")
        self.assertTrue(gd.check_transport(pd, 1)[0])

    def test_without_map_only_places_are_known(self):
        gd = GameData(None)
        self.assertFalse(gd.has_map)
        self.assertEqual(gd.tile_at(39, 39), O.TILE_TOWN)
        self.assertIsNone(gd.tile_at(45, 36))
        pd = PlayerData(synthetic_save())
        self.assertTrue(gd.check_move(pd, 39, 39)[0])

    def test_decode_map(self):
        raw = bytes([0x01, 0x23, 0x45, 0x67]) + bytes(13100)
        tiles = decode_map(raw)
        self.assertEqual(list(tiles[:8]), [0, 1, 2, 3, 4, O.TILE_SIGNPOST, O.TILE_TOWN, O.TILE_DUNGEON])

    def test_probe(self):
        self.assertEqual(probe_path(os.path.join(game_dir(), "OUT.EXE")), game_dir())


class SlotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="u1editor-test-")
        self.game = os.path.join(self.tmp, "Ultima 1")
        self.saves = os.path.join(self.game, "cloud_saves")
        os.makedirs(self.saves)
        self.raw = synthetic_save()
        for name in ("PLAYER1.U1", "player3.u1"):
            with open(os.path.join(self.saves, name), "wb") as fh:
                fh.write(self.raw)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_find(self):
        self.assertEqual(find_save_root(self.game), self.saves, "cloud_saves wins over the game folder")
        self.assertEqual(find_save_root(self.saves), self.saves)
        self.assertEqual(find_save_root(os.path.join(self.saves, "PLAYER1.U1")), self.saves)
        inside = os.path.join(self.saves, "u1-save-editor")
        os.makedirs(inside)
        self.assertEqual(find_save_root(inside), self.saves, "an editor installed in the save folder")
        self.assertIsNone(find_save_root(self.tmp))
        self.assertEqual([os.path.basename(p) for p in list_slot_files(self.saves)], ["PLAYER1.U1", "player3.u1"])
        self.assertEqual(SaveSlot(os.path.join(self.saves, "player3.u1")).number, 3)

    def test_save_backup_restore(self):
        path = os.path.join(self.saves, "PLAYER1.U1")
        slot = SaveSlot(path)
        slot.player.set("str", 99)
        backup = slot.save()
        self.assertTrue(os.path.isfile(os.path.join(backup, "PLAYER1.U1")))
        self.assertEqual(read(os.path.join(backup, "PLAYER1.U1")), self.raw)
        self.assertEqual(PlayerData.load(path).get("str"), 99)
        self.assertFalse(slot.modified)
        self.assertEqual([e for e in os.listdir(self.saves) if "tmp" in e], [])
        self.assertTrue(backup.startswith(os.path.join(self.saves, BACKUP_DIR_NAME, "PLAYER1")))
        slot.restore(backup)
        self.assertEqual(read(path), self.raw)
        self.assertEqual(len(slot.list_backups()), 2, "restoring backs up the current file first")

    def test_backups_are_pruned(self):
        slot = SaveSlot(os.path.join(self.saves, "PLAYER1.U1"))
        for _ in range(KEEP_BACKUPS + 3):
            slot.backup()
        self.assertEqual(len(slot.list_backups()), KEEP_BACKUPS)

    def test_changed_on_disk(self):
        path = os.path.join(self.saves, "PLAYER1.U1")
        slot = SaveSlot(path)
        self.assertFalse(slot.changed_on_disk())
        time.sleep(0.01)
        with open(path, "r+b") as fh:
            fh.write(b"Other")
        os.utime(path, (time.time() + 5, time.time() + 5))
        self.assertTrue(slot.changed_on_disk())

    def test_restore_refuses_non_saves(self):
        slot = SaveSlot(os.path.join(self.saves, "PLAYER1.U1"))
        bad = os.path.join(self.tmp, "bad")
        os.makedirs(bad)
        with open(os.path.join(bad, "PLAYER1.U1"), "wb") as fh:
            fh.write(b"not a save")
        with self.assertRaises(SaveFormatError):
            slot.restore(bad)
        self.assertEqual(read(slot.path), self.raw)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="u1editor-cli-")
        self.path = os.path.join(self.tmp, "PLAYER2.U1")
        with open(self.path, "wb") as fh:
            fh.write(synthetic_save())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_cli(self, *args) -> str:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            try:
                cli(list(args))
            except SystemExit as e:
                if e.code not in (0, None):
                    raise
        return out.getvalue()

    def test_list_show_fields_places(self):
        self.assertIn("Tester", self.run_cli("list", self.tmp))
        shown = self.run_cli("show", self.path)
        self.assertIn("STR 25", shown)
        self.assertIn("Dagger", shown)
        self.assertIn("Moves 0: Weapon shops sell 2 of their five weapons", shown)
        self.assertIn("weapon_blaster", self.run_cli("fields"))
        self.assertIn("The Castle of Shamino", self.run_cli("places"))

    def test_set_and_check(self):
        self.run_cli("set", self.tmp, "2", "str=40", "coin=9999", "name=Hero", "quest_2=65535", "steps=3001")
        pd = PlayerData.load(self.path)
        self.assertEqual((pd.get("str"), pd.get("coin"), pd.name, pd.quest(2), pd.get("steps")),
                         (40, 9999, "Hero", 0xFFFF, 3001))
        self.assertIn("Kill a Gelatinous Cube - On the quest (reward: red gem)", self.run_cli("show", self.path))
        self.assertTrue(os.path.isdir(os.path.join(self.tmp, BACKUP_DIR_NAME, "PLAYER2")))
        self.assertIn("OK", self.run_cli("check", self.tmp))
        with self.assertRaises(SystemExit):
            self.run_cli("set", self.path, "hits=10000")

    @unittest.skipUnless(game_dir(), "Ultima I game files not found ($U1_GAME)")
    def test_goto(self):
        game_files = os.path.join(self.tmp, "game")
        shutil.copytree(game_dir(), game_files, ignore=lambda d, names: [n for n in names if n.upper() not in
                                                                         ("MAP.BIN", "EGATILES.BIN", "OUT.EXE")])
        path = os.path.join(game_files, "PLAYER1.U1")
        shutil.copy(self.path, path)
        out = self.run_cli("goto", path, "moon")
        pd = PlayerData.load(path)
        self.assertEqual((pd.get("x"), pd.get("y")), O.PLACE_XY[2])
        self.assertIn("Moon", out)


if __name__ == "__main__":
    unittest.main()
