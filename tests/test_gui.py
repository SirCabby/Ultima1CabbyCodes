"""GUI tests, run headless (QT_QPA_PLATFORM=offscreen). Needs PySide6 or PyQt6.

Works in a temporary folder on a copy of the first real save (when there is
one in $U1_SAVES) and on a save built from scratch, so real saves are never
touched. The map tests use the game files from $U1_GAME when they are found.
"""

import os
import shutil
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from u1testdata import gamedata, real_save_paths, synthetic_save    # noqa: E402

try:
    from u1gui.qt import QtCore, QtWidgets, Qt
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

from u1save import objects as O                        # noqa: E402
from u1save.gamedata import GameData                    # noqa: E402
from u1save.player import MapObject, PlayerData        # noqa: E402
from u1save.savegame import BACKUP_DIR_NAME            # noqa: E402

_APP = None


def app():
    global _APP
    if _APP is None:
        _APP = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    return _APP


def read(path: str) -> bytes:
    with open(path, "rb") as fh:
        return fh.read()


@unittest.skipUnless(HAVE_QT, "Qt for Python not installed")
class GuiTests(unittest.TestCase):
    gd = None

    @classmethod
    def setUpClass(cls):
        from u1gui import theme
        theme.apply(app(), "dark")
        cls.gd = gamedata() or GameData(None)

    def make_window(self, gd):
        from u1gui import app as A
        win = A.MainWindow(A.Context(gd), self.settings)
        self.assertTrue(win.open_root(self.saves))
        return win

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="u1editor-gui-")
        self.saves = os.path.join(self.tmp, "cloud_saves")
        os.makedirs(self.saves)
        real = real_save_paths()
        first = read(real[0]) if real else synthetic_save(name=b"Copy")
        self.p1 = os.path.join(self.saves, "PLAYER1.U1")
        self.p2 = os.path.join(self.saves, "PLAYER2.U1")
        for path, raw in ((self.p1, first), (self.p2, synthetic_save())):
            with open(path, "wb") as fh:
                fh.write(raw)
        self.settings = QtCore.QSettings(os.path.join(self.tmp, "test.ini"), QtCore.QSettings.Format.IniFormat)
        self.settings.setValue("last_slot", self.p2)
        self.win = self.make_window(self.gd)
        self.pd = self.win.slot.player
        # never block on dialogs during tests
        self._saved = (QtWidgets.QMessageBox.question, QtWidgets.QMessageBox.warning,
                       QtWidgets.QMessageBox.critical)
        self.warnings = []
        QtWidgets.QMessageBox.question = staticmethod(lambda *a, **k: QtWidgets.QMessageBox.StandardButton.Yes)
        QtWidgets.QMessageBox.warning = staticmethod(lambda *a, **k: self.warnings.append(a[2] if len(a) > 2 else a))
        QtWidgets.QMessageBox.critical = staticmethod(lambda *a, **k: self.fail(a[2] if len(a) > 2 else a))

    def close_window(self):
        self.win.slot = None
        self.win._loaded_slots.clear()
        self.win.close()
        self.win.deleteLater()                     # or later theme changes restyle every old window
        QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete.value)

    def tearDown(self):
        (QtWidgets.QMessageBox.question, QtWidgets.QMessageBox.warning,
         QtWidgets.QMessageBox.critical) = self._saved
        self.close_window()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def show(self, key):
        page = self.win.pages[key]
        self.win.tabs.setCurrentWidget(page)
        return page

    # -- tests ---------------------------------------------------------------------------------
    def test_loaded(self):
        self.assertEqual(self.win.slot_list.count(), 2)
        self.assertEqual(self.win.slot.path, self.p2, "the last slot used is reopened")
        self.assertEqual(self.win.h_title.text(), "Tester")
        self.assertFalse(self.win.save_btn.isEnabled())
        self.win.slot_list.setCurrentRow(0)
        self.assertEqual(self.win.slot.path, self.p1)

    def test_character_page(self):
        page = self.show("character")
        page.attrs["str"].setValue(77)
        self.assertEqual(self.pd.get("str"), 77)
        self.assertTrue(self.win.save_btn.isEnabled())
        page.spins["coin"].setValue(1234)
        self.assertEqual(page.coin_hint.text(), "12 gold crowns, 3 silver, 4 copper")
        page.exp.setValue(7000)
        self.assertEqual(page.level.value(), 8)
        page.level.setValue(3)
        self.assertEqual(self.pd.get("exp"), 2000)
        page.name.setText("Iolo")
        page._name_done()
        self.assertEqual(self.pd.name, "Iolo")
        self.assertEqual(self.win.h_title.text(), "Iolo")
        page.race.setCurrentIndex(page.race.findData(3))
        self.assertEqual(self.pd.get("race"), 3)
        page.fill_up()
        self.assertEqual((self.pd.get("hits"), self.pd.get("food")), (9999, 9999))

    def test_moves_and_shops(self):
        page = self.show("character")
        self.assertEqual(page.moves.value(), 0)
        self.assertIn("2 of their five weapons", page.shop_hint.text())
        page.moves.setValue(1500)
        self.assertEqual(self.pd.get("steps"), 1500)
        self.assertIn("3 of their five weapons", page.shop_hint.text())
        self.assertTrue(self.win.save_btn.isEnabled())
        page.unlock_shops()
        self.assertEqual(self.pd.get("steps"), O.SHOP_MOVES + 1)
        self.assertIn("everything they stock", page.shop_hint.text())
        self.assertFalse(page.unlock.isEnabled())
        page.moves.setValue(50000)
        page.unlock_shops()
        self.assertEqual(self.pd.get("steps"), 50000, "unlocking never lowers the moves")

    def test_inventory_page(self):
        page = self.show("inventory")
        page.spins[("weapon", 15)].setValue(3)
        self.assertEqual(self.pd.count("weapon", 15), 3)
        combo = page.ready["weapon"]
        combo.setCurrentIndex(combo.findData(15))
        self.assertEqual(self.pd.get("ready_weapon"), 15)
        page.spins[("weapon", 15)].setValue(0)
        self.assertEqual(self.pd.get("ready_weapon"), 0)
        self.assertEqual(combo.currentData(), 0)
        self.assertEqual(combo.findData(15), -1, "only owned weapons can be readied")
        page.amount.setValue(5)
        page.give_all("spell")
        self.assertTrue(all(self.pd.count("spell", i) >= 5 for i in range(1, len(O.SPELLS))))
        page.give_all("gem")
        page.clear("gem")
        self.assertEqual(self.pd.owned("gem"), [])

    def test_quests_page(self):
        page = self.show("quests")
        self.assertEqual(page.rewards[1].text(), "+9 strength", "Lord British: (99 - 25) / 8")
        self.assertEqual([page.rewards[k].text() for k in (2, 4, 6, 8)],
                         ["a red gem", "a green gem", "a blue gem", "a white gem"])
        self.pd.set("str", 99)
        self.show("character")
        self.show("quests")
        self.assertEqual(page.rewards[3].text(), "+0 strength")
        combo = page.states[2]
        combo.setCurrentIndex(combo.findData(O.QUEST_ACTIVE))
        self.assertEqual(self.pd.quest(2), O.QUEST_ACTIVE)
        page.all_done()
        self.assertEqual([self.pd.quest(k) for k in range(1, 9)], [O.QUEST_DONE] * 8)
        page.vessels.setValue(20)
        self.assertTrue(page.checks["ace"].text().startswith("✓"))
        page.landmark.setCurrentIndex(page.landmark.findData(3))
        self.assertEqual(self.pd.landmark(), 3)

    def test_map_move_and_vehicles(self):
        page = self.show("map")
        pd = self.pd                                        # the made-up save, on grass at 45, 36
        page._select(47, 36)
        self.assertTrue(page.move_btn.isEnabled())
        page.move_here()
        self.assertEqual((pd.get("x"), pd.get("y"), pd.object(0).x), (47, 36, 47))
        if self.gd.has_map:
            page._select(48, 36)
            page.put_kind.setCurrentIndex(page.put_kind.findData(1))
            self.assertTrue(page.put_btn.isEnabled())
            page.put_vehicle()
            i = pd.object_at(48, 36)
            self.assertEqual(pd.object(i).name, "Horse")
            self.assertEqual(pd.count("transport", 1), 1)
            page._activated(48, 36)                         # double-click: walk onto the horse
            self.assertEqual(pd.get("x"), 48)
            page.riding.setCurrentIndex(page.riding.findData(1))
            self.assertEqual((pd.get("transport"), pd.object(0).tile), (1, 11))
            self.assertEqual(pd.object_at(48, 36), -1, "boarded, so no longer a separate object")
            page.riding.setCurrentIndex(page.riding.findData(0))
            self.assertEqual(pd.object(pd.object_at(48, 36)).name, "Horse", "X-it leaves the horse")
            page._select(37, 38)
            self.assertFalse(page.move_btn.isEnabled(), "no walking on water")
            page.riding.setCurrentIndex(page.riding.findData(4))
            self.assertEqual(pd.get("transport"), 0, "no frigate on grass")
            self.assertTrue(self.warnings)
        moon = next(page.places.item(i) for i in range(page.places.count())
                    if page.places.item(i).data(Qt.ItemDataRole.UserRole) == 2)
        page.places.setCurrentItem(moon)
        self.assertEqual(page.view.selected, O.PLACE_XY[2])
        page.move_here()
        self.assertEqual((pd.get("x"), pd.get("y")), O.PLACE_XY[2])
        pd.add_object(MapObject(O.monster_tile(3), 1, 60, 60, 20))
        page.refresh()
        self.assertTrue(page.clear_btn.isEnabled())
        page.remove_monsters()
        self.assertFalse(any(o.is_monster for o in pd.objects()))
        self.assertEqual(pd.warnings(), [])

    def test_map_view_draws(self):
        page = self.show("map")
        for z, _ in ((4, ""), (16, ""), (32, "")):
            page.zoom.setCurrentIndex(page.zoom.findData(z))
            self.assertEqual(page.view.width(), O.MAP_W * z)
            img = page.view.grab()
            self.assertFalse(img.isNull())
        self.assertEqual(page.view.base is not None, self.gd.has_map)

    def test_advanced_page(self):
        page = self.show("advanced")
        row = page._keys.index("food")
        page.fields.item(row, 2).setText("4321")
        self.assertEqual(self.pd.get("food"), 4321)
        page.objs.item(0, 3).setText("50")                  # object 0's X, raw
        self.assertEqual(self.pd.object(0).x, 50)
        self.assertIn("icon is not where", " ".join(self.pd.warnings()))
        self.assertIn("font-weight:700", page.raw.toHtml().replace(" ", ""))
        page.fields.item(row, 2).setText("lots")
        self.assertTrue(self.warnings)
        self.assertEqual(self.pd.get("food"), 4321)

    def test_save_writes_file_and_backup(self):
        page = self.show("character")
        original = read(self.p2)
        page.attrs["wis"].setValue(55)
        self.win.save()
        self.assertEqual(PlayerData.load(self.p2).get("wis"), 55)
        backups = os.path.join(self.saves, BACKUP_DIR_NAME, "PLAYER2")
        (stamp,) = os.listdir(backups)
        self.assertEqual(read(os.path.join(backups, stamp, "PLAYER2.U1")), original)
        self.assertFalse(self.win.save_btn.isEnabled())
        page.attrs["wis"].setValue(60)
        self.win.revert()
        self.assertEqual(self.win.slot.player.get("wis"), 55)
        from u1gui.dialogs import BackupsDialog
        dlg = BackupsDialog(self.win.slot, self.win)
        self.assertEqual(dlg.list.count(), 1)
        self.assertIn("Tester", dlg.list.item(0).text())

    def test_untouched_save_stays_identical(self):
        before = read(self.p2)
        for key in self.win.pages:
            self.show(key)
        self.assertFalse(self.win.slot.modified)
        self.win.save()
        self.assertEqual(read(self.p2), before)

    def test_make_legend(self):
        self.win.make_legend()
        pd = self.win.slot.player
        self.assertEqual([pd.get(k) for k, _ in O.ATTRIBUTES], [99] * 6)
        self.assertEqual(pd.get("ready_weapon"), 15)
        self.assertEqual(pd.owned("gem"), [0, 1, 2, 3])
        self.assertEqual(pd.warnings(), [])

    def test_theme_switch(self):
        self.win.set_theme("light")
        self.win.set_theme("dark")
        self.assertEqual(self.settings.value("theme"), "dark")

    def test_without_game_files(self):
        self.win._set_gamedata(GameData(None))       # as if the game files were nowhere to be found
        self.win._reload_pages()
        page = self.show("map")
        self.assertTrue(page.no_map.isVisibleTo(self.win))
        self.assertIsNone(page.view.base)
        page._select(*O.PLACE_XY[2])
        self.assertTrue(page.move_btn.isEnabled(), "places can still be reached")
        page.move_here()
        self.assertEqual((self.win.slot.player.get("x"), self.win.slot.player.get("y")), O.PLACE_XY[2])


if __name__ == "__main__":
    unittest.main()
