"""Fixed Ultima I tables: races, classes, items, map tiles, places and quests.

Names are spelled as the game prints them (OUT.EXE). The numbers - tile
codes, quest givers and rewards, landmark rewards, what the shops sell - come
from the disassembly of the game's own code; see README.md. Where the places are on the map is not
stored here: that is read from the player's copy of the game (gamedata.py).
"""

from __future__ import annotations

RACES = ["Human", "Elf", "Dwarf", "Bobbit"]
CLASSES = ["Fighter", "Cleric", "Wizard", "Thief"]
SEXES = ["Male", "Female"]

# (field key, label) in save-file order, right after Hits
ATTRIBUTES = [("str", "Strength"), ("agi", "Agility"), ("sta", "Stamina"),
              ("cha", "Charisma"), ("wis", "Wisdom"), ("int", "Intelligence")]
ATTR_MAX = 99                   # the game never raises an attribute past 99
STAT_MAX = 9999                 # hits, food, coin and experience are clamped to this

# Inventory lists. Entry 0 is the thing everybody always has (bare hands, skin,
# prayer, feet); the save stores 0xFFFF for it and the game never shows it.
WEAPONS = ["Hands", "Dagger", "Mace", "Axe", "Rope & Spikes", "Sword", "Great Sword",
           "Bow & Arrows", "Amulet", "Wand", "Staff", "Triangle", "Pistol", "Light Sword",
           "Phazor", "Blaster"]
ARMOUR = ["Skin", "Leather armor", "Chain mail", "Plate mail", "Vacuum suit", "Reflect suit"]
SPELLS = ["Prayer", "Open", "Unlock", "Magic Missile", "Steal", "Ladder Down", "Ladder Up",
          "Blink", "Create", "Destroy", "Kill"]
TRANSPORTS = ["Foot", "Horse", "Cart", "Raft", "Frigate", "Aircar", "Shuttle", "Time Machine"]
GEMS = ["Red gem", "Green gem", "Blue gem", "White gem"]
ITEM_MAX = 255                  # the game stops adding to a pile at 255

SPELL_WORDS = {
    "Prayer": "POTENTIS-LAUDIS!", "Open": "APERTUS!", "Unlock": "PECUNIA!", "Magic Missile": "VASTO!",
    "Steal": "NUDO!", "Ladder Down": "INFERUS!", "Ladder Up": "ASCENDO!", "Blink": "DUCIS-EDUCO!",
    "Create": "STRUXI!", "Destroy": "DELIO!", "Kill": "INTERFICIO!",
}

# what each transport can do on the overworld (from the game's movement checks)
TRANSPORT_NOTES = [
    "Walks on grass and through woods.",
    "Faster on land.",
    "Faster on land.",
    "Water only; land at the shore.",
    "Water only; has cannons.",
    "Flies over land and water, but not over woods.",
    "Cannot move on the map: board it to launch into space.",
    "Cannot move on the map: board it to travel back in time.",
]

# --- map tiles (EGATILES.BIN order) ---------------------------------------------
TILE_WATER, TILE_GRASS, TILE_WOODS, TILE_MOUNTAINS = 0, 1, 2, 3
TILE_CASTLE, TILE_SIGNPOST, TILE_TOWN, TILE_DUNGEON = 4, 6, 7, 9
TILE_PLAYER = 10
TILE_FIRST_VEHICLE, TILE_LAST_VEHICLE = 11, 18
TILE_FIRST_MONSTER = 19
NUM_TILES = 52
TERRAIN_NAMES = {TILE_WATER: "Water", TILE_GRASS: "Grass", TILE_WOODS: "Woods",
                 TILE_MOUNTAINS: "Mountains", TILE_CASTLE: "Castle", 5: "Castle",
                 TILE_SIGNPOST: "Sign post", TILE_TOWN: "Town", 8: "Town", TILE_DUNGEON: "Dungeon"}
LAND_TILES = (TILE_GRASS, TILE_WOODS, TILE_CASTLE, TILE_SIGNPOST, TILE_TOWN, TILE_DUNGEON)

# the player's map icon for each transport; a captured ship (tile 15) is a frigate too
TRANSPORT_TILES = [10, 11, 12, 13, 14, 16, 17, 18]
VEHICLE_TILE_TRANSPORT = {11: 1, 12: 2, 13: 3, 14: 4, 15: 4, 16: 5, 17: 6, 18: 7}

# overworld monsters: two animation frames each, tiles 19 + 2k and 20 + 2k
OVERWORLD_MONSTERS = ["Ness creature", "Giant squid", "Dragon turtle", "Pirate ship", "Hood", "Bear",
                      "Hidden archer", "Dark knight", "Evil trent", "Thief", "Orc", "Knight",
                      "Necromancer", "Evil ranger", "Wandering warlock"]
SEA_MONSTERS = {"Ness creature", "Giant squid", "Dragon turtle", "Pirate ship"}

MAP_W, MAP_H = 168, 156
# the 16 EGA colours the tiles are drawn in
EGA_PALETTE = [(0, 0, 0), (0, 0, 170), (0, 170, 0), (0, 170, 170), (170, 0, 0), (170, 0, 170),
               (170, 85, 0), (170, 170, 170), (85, 85, 85), (85, 85, 255), (85, 255, 85), (85, 255, 255),
               (255, 85, 85), (255, 85, 255), (255, 255, 85), (255, 255, 255)]
# a plain colour per tile, for drawing the map without the game's tile pictures
TILE_COLOURS = {TILE_WATER: (0, 0, 170), TILE_GRASS: (0, 130, 0), TILE_WOODS: (0, 80, 0),
                TILE_MOUNTAINS: (120, 120, 120), TILE_CASTLE: (255, 255, 255), 5: (255, 255, 255),
                TILE_SIGNPOST: (255, 255, 85), TILE_TOWN: (255, 85, 85), 8: (255, 85, 85),
                TILE_DUNGEON: (170, 0, 170)}
LANDS = ["Lands of Lord British", "Lands of the Feudal Lords", "Lands of the Dark Unknown",
         "Lands of Danger and Despair"]


def land_of(x: int, y: int) -> int:
    """Which of the four continents a map position is in (the game's own split)."""
    return (2 if y > 77 else 0) + (1 if x > 83 else 0)


def is_vehicle_tile(tile: int) -> bool:
    return TILE_FIRST_VEHICLE <= tile <= TILE_LAST_VEHICLE


def is_monster_tile(tile: int) -> bool:
    return TILE_FIRST_MONSTER <= tile < TILE_FIRST_MONSTER + 2 * len(OVERWORLD_MONSTERS)


def tile_name(tile: int) -> str:
    if tile in TERRAIN_NAMES:
        return TERRAIN_NAMES[tile]
    if tile == TILE_PLAYER:
        return "Player"
    if is_vehicle_tile(tile):
        return TRANSPORTS[VEHICLE_TILE_TRANSPORT[tile]]
    if is_monster_tile(tile):
        return OVERWORLD_MONSTERS[(tile - TILE_FIRST_MONSTER) // 2]
    return f"Tile {tile}"


def monster_tile(index: int) -> int:
    return TILE_FIRST_MONSTER + 2 * index


def can_enter(tile: int, transport: int) -> tuple[bool, str]:
    """The game's own rule for moving onto ``tile`` while riding ``transport``."""
    if is_monster_tile(tile):
        return False, f"blocked by a {tile_name(tile).lower()}"
    if tile == TILE_MOUNTAINS:
        return False, "mountains are impassable"
    if tile == TILE_WATER:
        if transport in (3, 4, 5):
            return True, ""
        return False, "you can't walk on water" if transport == 0 else f"a {TRANSPORTS[transport].lower()} can't cross water"
    if tile == TILE_WOODS and transport == 5:
        return False, "aircars can't pass woods"
    if transport in (3, 4):
        return False, "boats need water"
    if transport >= 6:
        return False, f"a {TRANSPORTS[transport].lower()} can't move on land"
    return True, ""


def can_park(tile: int, transport: int) -> tuple[bool, str]:
    """Can a vehicle of this kind be left on ``tile``? The game only ever leaves one
    on water (boats) or on grass and woods (everything else; aircars not in woods)."""
    if transport in (3, 4):
        return (True, "") if tile == TILE_WATER else (False, "boats need water")
    if tile == TILE_WATER:
        return False, "it would sink"
    if tile not in (TILE_GRASS, TILE_WOODS):
        return False, "vehicles are left on grass or in woods"
    if transport == 5 and tile == TILE_WOODS:
        return False, "aircars can't pass woods"
    return True, ""


# --- levels -----------------------------------------------------------------------
EXP_PER_LEVEL = 1000
MAX_LEVEL = 10
ACE_VESSELS = 20                # enemy vessels destroyed to become a space ace
PRINCESS_EXP = 7000             # experience the princess wants (level 8) before she tells of the time machine


def level_for_exp(exp: int) -> int:
    return max(0, min(exp, STAT_MAX)) // EXP_PER_LEVEL + 1


# --- places -------------------------------------------------------------------------
# The game numbers its places 1-84: 32 towns, 8 castles, 8 landmarks, 36 dungeons.
TOWNS = ["Britian", "Moon", "Fawn", "Paws", "Montor", "Yew", "Tune", "Grey",
         "Arnold", "Linda", "Helen", "Owen", "John", "Gerry", "Wolf", "The Snake",
         "Nassau", "Clear Lagoon", "Stout", "Gauntlet", "Imagination", "Ponder", "Wealth", "Poor",
         "Gorlab", "Dextron", "Magic", "Wheeler", "Bulldozer", "The Brother", "Turtle", "Lost Friends"]
CASTLES = ["The Castle of Lord British", "The Castle of the Lost King", "The Castle Barataria",
           "The Castle Rondorin", "The Castle of Olympus", "The Black Dragon's Castle",
           "The White Dragon's Castle", "The Castle of Shamino"]
LANDMARKS = ["The Pillars of Protection", "The Tower of Knowledge", "The Pillars of the Argonauts",
             "The Pillar of Ozymandias", "The Sign Post", "The Southern Sign Post",
             "The Eastern Sign Post", "The Grave of the Lost Soul"]
DUNGEONS = ["The Unholy Hole", "The Dungeon of Perinia", "The Dungeon of Montor", "The Mines of Mt. Drash",
            "Mondain's Gate to Hell", "The Lost Caverns", "The Dungeon of Doubt", "The Mines of Mt. Drash II",
            "Death's Awakening", "The Savage Place", "Scorpion Hole", "Advari's Hole",
            "The Dead Warrior's Fight", "The Horror of the Harpies", "The Labyrinth", "Where Hercules Died",
            "The Horror of the Harpies II", "The Gorgon Hole", "The Tramp of Doom", "The Viper's Pit",
            "The Long Death", "The End...", "The Viper's Pit II", "The Slow Death", "The Guild of Death",
            "The Metal Twister", "The Troll's Hole", "The Skull Smasher", "The Spine Breaker",
            "The Dungeon of Doom", "The Dead Cat's Life", "The Morbid Adventure", "Free Death Hole",
            "Dead Man's Walk", "The Dead Cat's Life II", "The Hole to Hades"]
PLACES = [""] + TOWNS + CASTLES + LANDMARKS + DUNGEONS          # index = the game's place number
NUM_PLACES = 84
# where each place is on the map (the game's own table in OUT.EXE), by place number
PLACE_XY = [None,
            (39, 39), (66, 41), (25, 61), (46, 28), (52, 63), (18, 34), (70, 63), (64, 22),
            (126, 36), (128, 63), (148, 22), (115, 43), (150, 49), (121, 15), (150, 67), (109, 61),
            (42, 119), (44, 92), (64, 133), (31, 112), (66, 106), (37, 140), (66, 88), (25, 94),
            (128, 117), (101, 119), (142, 139), (121, 106), (115, 141), (149, 112), (97, 141), (103, 100),
            (40, 38), (32, 27), (125, 37), (114, 29), (41, 118), (30, 126), (127, 116), (135, 105),
            (36, 9), (69, 10), (96, 33), (97, 66), (13, 89), (12, 122), (131, 87), (98, 88),
            (48, 11), (18, 13), (53, 22), (59, 29), (29, 37), (13, 43), (62, 49), (39, 60), (38, 68),
            (130, 10), (100, 15), (124, 26), (155, 35), (147, 36), (98, 45), (109, 50), (116, 56), (136, 59),
            (52, 96), (32, 99), (25, 105), (14, 110), (63, 119), (71, 120), (40, 129), (16, 140), (46, 145),
            (119, 89), (149, 91), (114, 100), (108, 107), (138, 115), (154, 121), (105, 127), (128, 138),
            (129, 146)]
FIRST_CASTLE, FIRST_LANDMARK, FIRST_DUNGEON = 33, 41, 49
PLACE_KINDS = ("town", "castle", "landmark", "dungeon")
PLACE_KIND_TILE = {"town": TILE_TOWN, "castle": TILE_CASTLE, "landmark": TILE_SIGNPOST,
                   "dungeon": TILE_DUNGEON}


def place_at(x: int, y: int):
    """The number of the place at (x, y), or None."""
    for n in range(1, NUM_PLACES + 1):
        if PLACE_XY[n] == (x, y):
            return n
    return None


def place_land(number: int) -> int:
    return land_of(*PLACE_XY[number])


def place_kind(number: int) -> str:
    if number < FIRST_CASTLE:
        return "town"
    if number < FIRST_LANDMARK:
        return "castle"
    if number < FIRST_DUNGEON:
        return "landmark"
    return "dungeon"


# What a landmark gives when visited (but not when it was also the last landmark
# visited): the attribute it raises, a weapon the character lacks, or nothing.
LANDMARK_REWARDS = ["Agility", "Intelligence", "a weapon you lack", "Wisdom", "Stamina", "Charisma",
                    "nothing", "Stamina"]

# --- the eight kings ------------------------------------------------------------------
# King k (1-8) lives in castle 32 + k. Odd kings send you to a landmark and give
# strength; even kings send you to kill a dungeon monster and give a gem (the colour
# of their land). The save holds one word per king: 0 none, 0xFFFF on the quest,
# 1 done (go back to the king for the reward). Giving the reward sets it back to 0,
# so a king hands out the same quest again.
KINGS = ["Lord British", "the Lost King", "the King of Barataria", "the King of Rondorin",
         "the King of Olympus", "the Black Dragon", "the White Dragon", "Shamino"]
QUEST_TARGETS = {1: ("find", 7), 2: ("kill", "Gelatinous Cube"), 3: ("find", 5), 4: ("kill", "Carrion Creeper"),
                 5: ("find", 3), 6: ("kill", "Lich"), 7: ("find", 1), 8: ("kill", "Balron")}
QUEST_NONE, QUEST_DONE, QUEST_ACTIVE = 0, 1, 0xFFFF
QUEST_STATES = [(QUEST_NONE, "Not given"), (QUEST_ACTIVE, "On the quest"), (QUEST_DONE, "Done - reward waiting")]


def king_castle(k: int) -> str:
    return CASTLES[k - 1]


def king_land(k: int) -> int:
    return (k - 1) // 2


def quest_text(k: int) -> str:
    kind, target = QUEST_TARGETS[k]
    if kind == "find":
        return f"Find {LANDMARKS[target]}"
    return f"Kill a {target}"


def quest_reward(k: int) -> str:
    """What king k gives when his quest is done: strength for a landmark found, the
    gem of his land for a monster slain ('strength' or e.g. 'red gem')."""
    if QUEST_TARGETS[k][0] == "find":
        return "strength"
    return GEMS[king_land(k)].lower()


def strength_reward(strength: int) -> int:
    """Strength a king adds for a found landmark: (99 - strength) / 8, at least 1,
    none at 99. The game divides toward zero, so from 107 up it takes strength away."""
    gain = (99 - strength) // 8 if strength <= 99 else -((strength - 99) // 8)
    return 1 if gain == 0 and strength != 99 else gain


def gem_king(gem: int) -> int:
    """The king (1-8) whose quest gives this gem (0-3)."""
    return next(k for k in QUEST_TARGETS if quest_reward(k) == GEMS[gem].lower())


def quest_for_landmark(landmark: int):
    """The king whose 'find' quest a landmark (0-7) completes, or None."""
    for k, (kind, target) in QUEST_TARGETS.items():
        if kind == "find" and target == landmark:
            return k
    return None


# --- shops ----------------------------------------------------------------------------------
# The save's move counter (the game adds one every turn, anywhere) decides what the
# town shops sell. Each weapon shop stocks five weapons and offers two at first, a
# third from 1500 moves, a fourth at 3000 and all five after 3000. After 3000 moves
# the armour shops add the vacuum and reflect suits, and the transport shops the
# aircar and shuttle (only in towns with grass beside them). The triangle, pistol,
# light sword, phazor and blaster are never sold.
SHOP_MOVES = 3000               # after this many moves the shops sell everything they stock
WEAPON_SHOP_STEP = 1500         # moves for each further weapon until then
LATE_ARMOUR = (4, 5)            # vacuum and reflect suits: only after SHOP_MOVES
LATE_TRANSPORTS = (5, 6)        # aircar and shuttle: only after SHOP_MOVES


def weapons_on_sale(moves: int) -> int:
    """How many of its five weapons a weapon shop offers after this many moves."""
    if moves > SHOP_MOVES:
        return 5
    return 2 + max(moves, 0) // WEAPON_SHOP_STEP


def town_weapons(town: int) -> list[int]:
    """The five weapons (WEAPONS indices) the weapon shop of town 1-32 stocks, in the
    order the shop offers them: odd-numbered towns the mace, rope & spikes, great
    sword, amulet and staff, the others the dagger, axe, sword, bow & arrows and wand."""
    first = 2 if town % 2 else 1
    return list(range(first, first + 10, 2))


def weapon_on_sale_from(weapon: int):
    """The fewest moves at which weapon shops sell this weapon (1-15); None if never."""
    for stock in (town_weapons(1), town_weapons(2)):
        if weapon in stock:
            place = stock.index(weapon)
            return next(m for m in (0, WEAPON_SHOP_STEP, 2 * WEAPON_SHOP_STEP, SHOP_MOVES + 1)
                        if weapons_on_sale(m) > place)
    return None


def shops_text(moves: int) -> str:
    """What the town shops sell after this many moves, in a sentence or two."""
    n = weapons_on_sale(moves)
    everything = "all five weapons, vacuum and reflect suits, aircars and shuttles"
    if n == 5:
        return f"The shops sell everything they stock: {everything}."
    soon = (f" (a {['third', 'fourth'][n - 2]} at {(n - 1) * WEAPON_SHOP_STEP:,} moves)"
            if n < 4 else "")
    return (f"Weapon shops sell {n} of their five weapons{soon}. After {SHOP_MOVES:,} moves "
            f"the shops sell everything: {everything}.")


def coin_breakdown(coin: int) -> tuple[int, int, int]:
    """(gold crowns, silver pieces, copper pence) as the game's inventory shows them."""
    coin = max(0, coin)
    return coin // 100, (coin // 10) % 10, coin % 10


def slug(text: str) -> str:
    """'Rope & Spikes' -> 'rope_spikes' (for command-line field names)."""
    out, last = [], "_"
    for ch in text.lower():
        if ch.isalnum():
            out.append(ch)
            last = ch
        elif last != "_":
            out.append("_")
            last = "_"
    return "".join(out).strip("_")
