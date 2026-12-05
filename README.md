# Ultima1CabbyCodes – Ultima I Save Editor

A modern, cross-platform (Linux and Windows) save-game editor for
*Ultima I: The First Age of Darkness* – the 1986 PC version sold by GOG. It edits
the characters in `PLAYER1.U1`…`PLAYER4.U1` without needing DOSBox.

* **Character** – name, race, class, sex; strength, agility, stamina,
  charisma, wisdom and intelligence; hits, food and coin (shown as gold,
  silver and copper); experience and level; moves, the turn count that decides
  what the town shops sell, with *Unlock all shop items*.
* **Inventory** – every weapon, armour, spell (number of casts), the four
  gems and the vehicles owned, with *Give all* / *None* per list; what is
  readied (only things the character has can be readied, as in the game).
* **Quests** – the eight kings' quests (not given / on the quest / done,
  reward waiting) and what each king gives, the last landmark visited and what
  each landmark gives,
  enemy vessels destroyed, shuttle fuel and shields, and a checklist toward the
  time machine (space ace, 8th level, four gems).
* **Map** – the whole overworld drawn with the game's own tiles, the
  character, vehicles and monsters on it. Click a square (or pick one of the 84
  towns, castles, landmarks and dungeons) and move the character there; get on
  or off vehicles; put a vehicle down; remove monsters. Moves are checked with
  the game's own rules, so the character never ends up in the sea or inside a
  mountain.
* **Advanced** – every field as a raw number, the 40 map-object records, and a
  hex view of the save with your changes highlighted.

## Running it

### Linux

Needs Python 3.9+ and Qt for Python: `sudo pacman -S pyside6` (Arch/CachyOS),
`sudo apt install python3-pyside6.qtwidgets` (Debian/Ubuntu) or
`pip install PySide6`. PyQt6 works too.

```sh
python3 u1editor.py "/path/to/folder with PLAYER1.U1"
```

With GOG (Heroic or Galaxy) the saves are in the game's `cloud_saves` folder;
passing the game folder works too. Without an argument the editor reopens the
last folder, or looks next to itself and in the usual install places.

### Windows

Install Python 3.9+ from [python.org](https://www.python.org/downloads/)
(tick *Add python.exe to PATH*) and double-click **`Ultima 1 Save Editor.bat`**.
The first run installs PySide6 for you.

To get a single `.exe` that runs without Python, run
`tools\build_windows_exe.bat` once on a Windows machine; it produces
`dist\Ultima1SaveEditor.exe` (PyInstaller).

### Installing a ready-to-run copy

```sh
cp config.mk.example config.mk     # then set SAVES, GAME and INSTALL_DIR in it
make install
```

`make install` copies the editor to `INSTALL_DIR` (by default a
`u1-save-editor` folder inside your save folder, where it finds the saves and
the game files by itself) and verifies every copied file. Run the installed copy
with `python3 u1editor.py` or `Ultima 1 Save Editor.bat` from that folder.

### Game files

The map is drawn from your own copy of the game: `MAP.BIN` (the overworld) and
`EGATILES.BIN` (its tiles). The editor finds the game folder by itself (it is
the folder above GOG's `cloud_saves`), or you can point it there with
*Locate game files…*. Without them everything except the map still works; the
map then shows only the places, and the character can only be moved onto them.

## Safety

* Quit the game with **Q)uit & save** before editing, then start it again and
  continue the game. A game that is still running saves over your edits when
  you quit it. (`INUSE.U1` is only the game's hand-over file between the
  overworld and the space and endgame programs; the editor leaves it alone.)
* Before every save the previous file is copied to
  `u1editor-backups/PLAYERn/<date-time>/` next to the saves (the newest 25 are
  kept). *File → Backups…* restores one.
* Files are written atomically, re-read and checked before they replace the
  original. A save you open and save without changes is byte-for-byte
  identical.
* If the game writes to a save after you opened it in the editor, you are
  warned before anything is overwritten.
* Values outside the game's normal range (attributes above 99) are allowed but
  highlighted; hits, food, coin and experience stop at 9999 as in the game.

Note: with GOG/Heroic cloud saves enabled, everything in `cloud_saves` –
including an editor installed there and the backups folder – is synchronised
as well. The game itself ignores the extra folders.

## Command line

```sh
python3 -m u1save list SAVES_FOLDER                 # list the characters
python3 -m u1save show SAVES_FOLDER/PLAYER1.U1      # character, inventory, quests, map
python3 -m u1save set SAVES_FOLDER 1 str=99 coin=9999 weapon_blaster=1 name=Hero
python3 -m u1save goto SAVES_FOLDER/PLAYER1.U1 "castle of shamino"
python3 -m u1save check SAVES_FOLDER                # verify every save round-trips
python3 -m u1save fields                            # names usable with "set"
python3 -m u1save places                            # the 84 places and where they are
```

## Development

| Path | |
| --- | --- |
| `u1save/` | the save-format library: fields, inventory, quests, map objects (`player.py`), the game's tables (`objects.py`), map and tiles (`gamedata.py`), save slots and backups (`savegame.py`), the command line; no dependencies |
| `u1gui/` | the Qt user interface (PySide6, or PyQt6) |
| `tests/` | unit tests and headless GUI tests |
| `tools/` | `install.py`, `build_windows_exe.bat` |

```sh
make run      # start the editor on SAVES
make test     # unit + headless GUI tests
make check    # verify every save in SAVES reads and writes back identically
U1EDITOR_QT=pyqt6 make test      # run against PyQt6 instead of PySide6
```

Most tests use a save built from scratch. The rest read the real saves in
`SAVES` (read-only) and the game files in `GAME` – among other things they
check the built-in place coordinates and item names against `OUT.EXE` – and are
skipped when those are missing. GUI tests work on temporary copies.

## File format notes

`PLAYERn.U1` is the game's 820-byte player record written straight from
memory: no checksum, no encryption, every number a little-endian 16-bit word.

| Offset | Contents |
| --- | --- |
| `0x00` | name, up to 14 letters, NUL-terminated (`0x0F` is always 0) |
| `0x10` `0x12` `0x14` | race (Human, Elf, Dwarf, Bobbit), class (Fighter, Cleric, Wizard, Thief), sex |
| `0x16` | hits |
| `0x18`–`0x22` | strength, agility, stamina, charisma, wisdom, intelligence |
| `0x24` `0x26` `0x28` | coin (copper pence: 10 = 1 silver, 100 = 1 gold), experience, food; the game keeps all of these and hits at 9999 or less. Level = experience / 1000 + 1 |
| `0x2A` `0x2C` `0x2E` | ready weapon, spell, armour |
| `0x30` | transport being ridden: 0 foot, 1 horse, 2 cart, 3 raft, 4 frigate, 5 aircar, 6 shuttle, 7 time machine |
| `0x32` | dungeon seed (picked when the character is made) |
| `0x34` `0x36` | map X (0–167), map Y (0–155) |
| `0x38` | sound on |
| `0x3C`–`0x4A` | quest of king 1–8: 0 not given, `0xFFFF` on the quest, 1 done and the reward waiting |
| `0x4C`–`0x52` | red, green, blue, white gems |
| `0x54` `0x60` `0x80` `0x96` | counts of the 6 armours, 16 weapons, 11 spells and 8 transports; entry 0 (skin, hands, prayer, foot) is always `0xFFFF` |
| `0xA6` | enemy vessels destroyed (20 make a space ace) |
| `0xA8` | last landmark visited (0–7, `0xFFFF` none); a landmark gives nothing when it was also the last one |
| `0xAA` | index of the last live map object |
| `0xAC` | moves (32 bits; field `steps`): the game adds one every turn, anywhere; see the shops below |
| `0xB0` `0xB2` | shuttle fuel, shields (1000 each when a shuttle is bought) |
| `0xB4` | 40 map objects of 16 bytes: tile, tile it stands on, X, Y, hits, 3 unused words. Object 0 is the character (tile 10 on foot, else the vehicle's tile); records past the last live one are left-overs the game ignores |

The kings, by castle: Lord British, the Lost King, Barataria, Rondorin,
Olympus, the Black Dragon, the White Dragon and Shamino. The odd ones want a
landmark found (the Grave of the Lost Soul, the Southern Sign Post, the Pillar
of Ozymandias, the Tower of Knowledge) and give (99 − strength) ÷ 8 strength,
at least 1 (none at 99); the even ones want a gelatinous cube, carrion
creeper, lich or balron killed and give the gem of their land (red, green,
blue, white). Giving the reward sets the quest back to 0, so a king will hand
out the same quest again.

The town shops sell more as moves pass. Each weapon shop stocks five weapons
(odd-numbered towns the mace, rope & spikes, great sword, amulet and staff, the
others the dagger, axe, sword, bow & arrows and wand) and offers two at first, a
third from 1500 moves, a fourth at 3000 and all five after 3000. After 3000
moves the armour shops add the vacuum and reflect suits, and the transport
shops the aircar and shuttle (only in towns with grass beside them). The
triangle, pistol, light sword, phazor and blaster are never sold. Nothing else
reads the move count.

Map objects follow the game's B)oard and X-it commands: boarding takes the
vehicle off the object list and makes it the character's icon; X-it (only on
water, grass or woods, with land within two squares) puts it back. Overworld
moves follow the game's checks: mountains stop everyone, only rafts, frigates
and aircars cross water, boats stay on water, aircars can't pass woods, and the
shuttle and time machine can't move on the map at all.

`MAP.BIN` holds the 168 × 156 overworld, two squares a byte (nibbles 0–4 are
tiles 0–4; 5, 6, 7 are a sign post, town and dungeon). `EGATILES.BIN` holds
52 16 × 16 tiles in 16 colours, 128 bytes each, the four colour planes
interleaved per pixel row.

Thanks to the people who worked the format out first: the ModdingWiki's
[Ultima I Save Game Format](https://moddingwiki.shikadi.net/wiki/Ultima_I_Save_Game_Format)
page (TheAlmightyGuru and Daniel D'Agostino) and FPSVlad's
[ultima1-save-editor](https://github.com/FPSVlad/ultima1-save-editor). The
quest, reward, landmark, shop, map-object and movement details come from
disassembling the game's own `OUT.EXE`.
