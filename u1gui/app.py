"""Main window and application entry point."""

from __future__ import annotations

import datetime as _dt
import glob
import os
import sys
from typing import Optional

from u1save import objects as O
from u1save.gamedata import GameData, install_globs, probe_path
from u1save.player import SaveFormatError
from u1save.savegame import SaveSlot, find_save_root, list_slot_files

from . import theme
from .dialogs import ABOUT, BackupsDialog
from .page_advanced import AdvancedPage
from .page_character import CharacterPage
from .page_inventory import InventoryPage
from .page_map import MapPage
from .page_quests import QuestsPage
from .qt import QT_API, ROLE_INFO, QtCore, QtGui, QtWidgets, Qt
from .widgets import TileCache, button, label

APP_NAME = "Ultima I Save Editor"
if getattr(sys, "frozen", False):            # PyInstaller build: look next to the .exe
    HERE = os.path.dirname(os.path.abspath(sys.executable))
else:
    HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Context:
    def __init__(self, gd: GameData):
        self.set_gamedata(gd)

    def set_gamedata(self, gd: GameData):
        self.gd = gd
        self.tiles = TileCache(gd)


# -- slot list ----------------------------------------------------------------------------

class SlotDelegate(QtWidgets.QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QtCore.QSize(220, 70)

    def paint(self, p: QtGui.QPainter, option, index):
        data = index.data(ROLE_INFO) or {}
        c = theme.CURRENT
        selected = bool(option.state & QtWidgets.QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QtWidgets.QStyle.StateFlag.State_MouseOver)
        r = QtCore.QRectF(option.rect).adjusted(6, 3, -6, -3)
        p.save()
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        if selected or hovered:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QtGui.QColor(c["accent"] if selected else c["panel2"]))
            p.drawRoundedRect(r, 8, 8)
        fg = QtGui.QColor(c["accent_text"] if selected else c["text"])
        dim = QtGui.QColor(c["accent_text"] if selected else c["dim"])
        x, y, w = r.left() + 10, r.top() + 6, r.width() - 20
        f = QtGui.QFont(option.font)
        f.setBold(True)
        p.setFont(f)
        p.setPen(fg)
        title = data.get("title", "")
        if data.get("modified"):
            title += "  •"
        fm = QtGui.QFontMetrics(f)
        p.drawText(QtCore.QRectF(x, y, w, fm.height()), Qt.AlignmentFlag.AlignLeft,
                   fm.elidedText(title, Qt.TextElideMode.ElideRight, int(w)))
        f.setBold(False)
        p.setFont(f)
        fm = QtGui.QFontMetrics(f)
        for k, line in enumerate((data.get("line1", ""), data.get("line2", ""))):
            p.setPen(fg if k == 0 else dim)
            p.drawText(QtCore.QRectF(x, y + (k + 1) * (fm.height() + 1), w, fm.height()), Qt.AlignmentFlag.AlignLeft,
                       fm.elidedText(line, Qt.TextElideMode.ElideRight, int(w)))
        p.restore()


# -- main window ------------------------------------------------------------------------------

class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, ctx: Context, settings: QtCore.QSettings):
        super().__init__()
        self.ctx = ctx
        self.settings = settings
        self.root: Optional[str] = None
        self.slot: Optional[SaveSlot] = None
        self._loaded_slots: dict[str, SaveSlot] = {}
        self.setWindowTitle(APP_NAME)
        self.resize(1400, 900)
        self.setMinimumSize(1180, 700)

        central = QtWidgets.QWidget()
        outer = QtWidgets.QHBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.setCentralWidget(central)

        # sidebar --------------------------------------------------------------------------
        side = QtWidgets.QFrame()
        side.setProperty("role", "sidebar")
        side.setFixedWidth(250)
        sl = QtWidgets.QVBoxLayout(side)
        sl.setContentsMargins(10, 14, 10, 12)
        sl.setSpacing(8)
        sl.addWidget(label("Ultima I", "section"))
        sl.addWidget(label("Characters", "title"))
        self.folder_label = label("", "hint", True)
        sl.addWidget(self.folder_label)
        change = button("Choose save folder...", flat=True)
        change.clicked.connect(self.choose_folder)
        sl.addWidget(change, 0, Qt.AlignmentFlag.AlignLeft)
        self.slot_list = QtWidgets.QListWidget()
        self.slot_list.setItemDelegate(SlotDelegate(self.slot_list))
        self.slot_list.setMouseTracking(True)
        self.slot_list.setStyleSheet("QListWidget { background: transparent; border: none; }")
        self.slot_list.currentRowChanged.connect(self._slot_row_changed)
        sl.addWidget(self.slot_list, 1)
        self.data_label = label("", "hint", True)
        sl.addWidget(self.data_label)
        locate = button("Locate game files...", flat=True)
        locate.clicked.connect(self.locate_gamedata)
        sl.addWidget(locate, 0, Qt.AlignmentFlag.AlignLeft)
        outer.addWidget(side)

        # main area --------------------------------------------------------------------------
        self.stack = QtWidgets.QStackedWidget()
        outer.addWidget(self.stack, 1)

        welcome = QtWidgets.QWidget()
        wl = QtWidgets.QVBoxLayout(welcome)
        wl.addStretch(1)
        t = label("Open your Ultima I save folder", "title")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        wl.addWidget(t)
        s = label("Choose the folder that contains PLAYER1.U1 ... PLAYER4.U1 (with GOG this is the game's "
                  "cloud_saves folder; the game folder itself works too).", "subtitle", True)
        s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        wl.addWidget(s)
        b = button("Choose folder...", primary=True)
        b.clicked.connect(self.choose_folder)
        wl.addWidget(b, 0, Qt.AlignmentFlag.AlignCenter)
        wl.addStretch(2)
        self.stack.addWidget(welcome)

        editor = QtWidgets.QWidget()
        el = QtWidgets.QVBoxLayout(editor)
        el.setContentsMargins(0, 0, 0, 0)
        el.setSpacing(0)
        header = QtWidgets.QFrame()
        header.setProperty("role", "header")
        hl = QtWidgets.QHBoxLayout(header)
        hl.setContentsMargins(20, 14, 16, 12)
        titles = QtWidgets.QVBoxLayout()
        self.h_title = label("", "title")
        self.h_sub = label("", "subtitle")
        titles.addWidget(self.h_title)
        titles.addWidget(self.h_sub)
        hl.addLayout(titles, 1)
        self.revert_btn = button("Revert")
        self.revert_btn.clicked.connect(self.revert)
        self.save_btn = button("Save", primary=True)
        self.save_btn.clicked.connect(self.save)
        self.save_btn.setMinimumWidth(96)
        hl.addWidget(self.revert_btn, 0, Qt.AlignmentFlag.AlignBottom)
        hl.addWidget(self.save_btn, 0, Qt.AlignmentFlag.AlignBottom)
        el.addWidget(header)

        self.warn = QtWidgets.QLabel()
        self.warn.setWordWrap(True)
        self.warn.setContentsMargins(20, 6, 20, 6)
        el.addWidget(self.warn)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setDocumentMode(True)
        self.pages = {
            "character": CharacterPage(ctx),
            "inventory": InventoryPage(ctx),
            "quests": QuestsPage(ctx),
            "map": MapPage(ctx),
            "advanced": AdvancedPage(ctx),
        }
        for key, title in (("character", "Character"), ("inventory", "Inventory"), ("quests", "Quests"),
                           ("map", "Map"), ("advanced", "Advanced")):
            self.tabs.addTab(self.pages[key], title)
            self.pages[key].changed.connect(self._on_changed)
        self.tabs.currentChanged.connect(self._tab_changed)
        el.addWidget(self.tabs, 1)
        self.stack.addWidget(editor)

        self._build_menus()
        self.statusBar().showMessage("Ready")
        self._update_data_label()

    # -- menus ----------------------------------------------------------------------------------
    def _act(self, menu, text, slot, shortcut=None) -> QtGui.QAction:
        a = QtGui.QAction(text, self)
        if shortcut is not None:
            a.setShortcut(QtGui.QKeySequence(shortcut))
        a.triggered.connect(lambda *_: slot())
        menu.addAction(a)
        return a

    def _build_menus(self):
        mb = self.menuBar()
        SK = QtGui.QKeySequence.StandardKey
        m = mb.addMenu("&File")
        self._act(m, "Choose save folder...", self.choose_folder, SK.Open)
        self.act_save = self._act(m, "Save", self.save, SK.Save)
        self.act_revert = self._act(m, "Revert to saved", self.revert)
        self._act(m, "Backups...", self.show_backups)
        m.addSeparator()
        self._act(m, "Locate game files...", self.locate_gamedata)
        m.addSeparator()
        self._act(m, "Quit", self.close, SK.Quit)
        m = mb.addMenu("&Character")
        self._act(m, "Fill up hits, food and coin", lambda: self._page_action("character", "fill_up"))
        self._act(m, "Mark every quest done", lambda: self._page_action("quests", "all_done"))
        self._act(m, "Remove all monsters from the map", lambda: self._page_action("map", "remove_monsters"))
        m.addSeparator()
        self._act(m, "Make a legend...", self.make_legend)
        m = mb.addMenu("&View")
        group = QtGui.QActionGroup(self)
        for mode, text in (("system", "Follow system theme"), ("dark", "Dark"), ("light", "Light")):
            a = self._act(m, text, lambda mode=mode: self.set_theme(mode))
            a.setCheckable(True)
            a.setChecked(self.settings.value("theme", "system") == mode)
            group.addAction(a)
        m = mb.addMenu("&Help")
        self._act(m, "About", self.about)
        for i in range(len(self.pages)):
            sc = QtGui.QShortcut(QtGui.QKeySequence(f"Ctrl+{i + 1}"), self)
            sc.activated.connect(lambda *_, i=i: self.tabs.setCurrentIndex(i))

    def _page_action(self, page: str, method: str):
        if self.slot is not None:
            getattr(self.pages[page], method)()
            self._reload_pages()

    # -- folders and slots ----------------------------------------------------------------------
    def open_root(self, path: str) -> bool:
        root = find_save_root(path)
        if root is None:
            return False
        if not self.maybe_keep_changes():
            return True
        self.root = root
        self.slot = None
        self._loaded_slots.clear()
        self.settings.setValue("save_root", root)
        home = os.path.expanduser("~")
        shown = "~" + root[len(home):] if root.startswith(home + os.sep) else root
        self.folder_label.setText(shown)
        self.folder_label.setToolTip(root)
        if not self.ctx.gd.has_game_files:
            gd = GameData.load(search_from=root)
            if gd.has_game_files:
                self._set_gamedata(gd)
        self._fill_slot_list()
        if self.slot_list.count():
            last = self.settings.value("last_slot", "")
            row = next((i for i in range(self.slot_list.count())
                        if self.slot_list.item(i).data(Qt.ItemDataRole.UserRole) == last), 0)
            self.slot_list.setCurrentRow(row)
            if self.slot is None:
                self._slot_row_changed(row)
            self.stack.setCurrentIndex(1)
        return True

    def _fill_slot_list(self):
        self.slot_list.blockSignals(True)
        self.slot_list.clear()
        for path in list_slot_files(self.root):
            it = QtWidgets.QListWidgetItem()
            it.setData(Qt.ItemDataRole.UserRole, path)
            self.slot_list.addItem(it)
            self._describe_slot_item(it)
        self.slot_list.blockSignals(False)

    def _describe_slot_item(self, it: QtWidgets.QListWidgetItem):
        path = it.data(Qt.ItemDataRole.UserRole)
        slot = self._loaded_slots.get(path)
        try:
            s = slot or SaveSlot(path)
            pd = s.player
            when = _dt.datetime.fromtimestamp(os.path.getmtime(s.path)).strftime("%d %b %Y %H:%M")
            data = {
                "title": f"{pd.name or '(nameless)'}",
                "line1": pd.describe(),
                "line2": f"{s.label} · {when}",
                "modified": bool(slot and slot.modified),
            }
        except (OSError, SaveFormatError) as e:
            data = {"title": os.path.basename(path), "line1": "Cannot read this save", "line2": str(e)}
        it.setData(ROLE_INFO, data)

    def _slot_row_changed(self, row: int):
        if row < 0:
            return
        path = self.slot_list.item(row).data(Qt.ItemDataRole.UserRole)
        if self.slot is not None and self.slot.path == path:
            return
        self.load_slot(path)

    def load_slot(self, path: str):
        slot = self._loaded_slots.get(path)
        if slot is None:
            try:
                slot = SaveSlot(path)
            except (OSError, SaveFormatError) as e:
                QtWidgets.QMessageBox.critical(self, APP_NAME, f"Cannot open {path}:\n{e}")
                return
            if not slot.player.looks_valid():
                QtWidgets.QMessageBox.warning(
                    self, APP_NAME, f"{slot.file_name} does not look like an Ultima I save. "
                                    "Saving is turned off for it to be safe.")
            self._loaded_slots[path] = slot
        self.slot = slot
        self.settings.setValue("last_slot", path)
        for page in self.pages.values():
            page.load(slot)
        self._refresh_header()
        self.stack.setCurrentIndex(1)

    def _refresh_header(self):
        slot = self.slot
        if slot is None:
            return
        pd = slot.player
        self.h_title.setText(pd.name or "(nameless)")
        sex = O.SEXES[pd.get("sex")].lower() if pd.get("sex") < len(O.SEXES) else ""
        self.h_sub.setText(f"{pd.describe()}{', ' + sex if sex else ''}  ·  {pd.where()}  ·  "
                           f"{slot.label} ({slot.file_name})")
        modified = slot.modified
        valid = pd.looks_valid()
        self.save_btn.setEnabled(modified and valid)
        self.revert_btn.setEnabled(modified)
        self.act_save.setEnabled(modified and valid)
        self.act_revert.setEnabled(modified)
        self.setWindowTitle(f"{APP_NAME} - {pd.name or slot.file_name}{' *' if modified else ''}")
        warnings = pd.warnings()
        if warnings:
            self.warn.setText("⚠ " + "  ".join(warnings))
            self.warn.setStyleSheet(f"color: {theme.CURRENT['danger']};")
            self.warn.show()
        else:
            self.warn.hide()
        row = self.slot_list.currentRow()
        if row >= 0:
            self._describe_slot_item(self.slot_list.item(row))
            self.slot_list.viewport().update()

    def _on_changed(self):
        self._refresh_header()

    def _tab_changed(self, idx: int):
        page = self.tabs.widget(idx)
        if page is not None and self.slot is not None:
            page.load(self.slot)

    def _reload_pages(self):
        if self.slot is not None:
            for page in self.pages.values():
                page.load(self.slot)
            self._refresh_header()

    # -- actions --------------------------------------------------------------------------------
    def choose_folder(self):
        start = self.root or os.path.expanduser("~")
        path = QtWidgets.QFileDialog.getExistingDirectory(self, "Choose the folder with PLAYER1.U1-PLAYER4.U1",
                                                          start)
        if path and not self.open_root(path):
            QtWidgets.QMessageBox.warning(self, APP_NAME, "No PLAYER1.U1-PLAYER4.U1 save files were found there.")

    def maybe_keep_changes(self) -> bool:
        """Ask about unsaved edits. Returns False if the user cancelled."""
        dirty = [s for s in self._loaded_slots.values() if s.modified]
        if not dirty:
            return True
        names = ", ".join(f"{s.player.name} ({s.file_name})" for s in dirty)
        r = QtWidgets.QMessageBox.question(
            self, APP_NAME, f"Save your changes to {names}?",
            QtWidgets.QMessageBox.StandardButton.Save | QtWidgets.QMessageBox.StandardButton.Discard |
            QtWidgets.QMessageBox.StandardButton.Cancel)
        if r == QtWidgets.QMessageBox.StandardButton.Cancel:
            return False
        if r == QtWidgets.QMessageBox.StandardButton.Save:
            for s in dirty:
                if not self._save_slot(s):
                    return False
        return True

    def _save_slot(self, slot: SaveSlot) -> bool:
        if not slot.player.looks_valid():
            QtWidgets.QMessageBox.warning(self, APP_NAME, f"{slot.file_name} does not look like an Ultima I "
                                                          "save, so it is not written.")
            return False
        if slot.changed_on_disk():
            r = QtWidgets.QMessageBox.warning(
                self, APP_NAME, f"{slot.file_name} was changed on disk after it was opened here (did the game "
                                "save to it?).\n\nOverwrite it with your edits?",
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No)
            if r != QtWidgets.QMessageBox.StandardButton.Yes:
                return False
        try:
            backup = slot.save()
        except Exception as e:  # noqa: BLE001 - report anything, keep the editor alive
            QtWidgets.QMessageBox.critical(self, APP_NAME, f"Saving {slot.file_name} failed:\n{e}")
            return False
        self.statusBar().showMessage(f"Saved {slot.file_name}. Previous version backed up to {backup}", 12000)
        return True

    def save(self):
        if self.slot is None or not self.slot.modified:
            return
        if self._save_slot(self.slot):
            self._reload_pages()

    def revert(self):
        if self.slot is None or not self.slot.modified:
            return
        if QtWidgets.QMessageBox.question(self, APP_NAME, f"Discard all changes to {self.slot.file_name}?") \
                != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        self.slot.reload()
        self._reload_pages()
        self.statusBar().showMessage("Changes discarded", 5000)

    def show_backups(self):
        if self.slot is None:
            return
        dlg = BackupsDialog(self.slot, self)
        if dlg.exec() and dlg.chosen:
            try:
                self.slot.restore(dlg.chosen)
            except (OSError, SaveFormatError) as e:
                QtWidgets.QMessageBox.critical(self, APP_NAME, f"Restore failed:\n{e}")
                return
            self._reload_pages()
            self.statusBar().showMessage(f"Restored {self.slot.file_name} from {dlg.chosen}", 10000)

    def make_legend(self):
        if self.slot is None:
            return
        if QtWidgets.QMessageBox.question(
                self, "Make a legend",
                "Set all six attributes to 99 and hits, food and coin to 9999, give one of every weapon, "
                "armour and gem and ten casts of every spell, and ready the blaster and the reflect suit?\n\n"
                "You can still revert before saving.") != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        pd = self.slot.player
        for key, _ in O.ATTRIBUTES:
            pd.set(key, O.ATTR_MAX)
        for key in ("hits", "food", "coin"):
            pd.set(key, O.STAT_MAX)
        for kind, names, amount in (("weapon", O.WEAPONS, 1), ("armour", O.ARMOUR, 1), ("spell", O.SPELLS, 10)):
            for i in range(1, len(names)):
                pd.set_count(kind, i, max(pd.count(kind, i), amount))
        for i in range(len(O.GEMS)):
            pd.set_count("gem", i, max(pd.count("gem", i), 1))
        pd.ready("weapon", len(O.WEAPONS) - 1)
        pd.ready("armour", len(O.ARMOUR) - 1)
        self._reload_pages()

    def locate_gamedata(self):
        start = self.root or os.path.expanduser("~")
        path = QtWidgets.QFileDialog.getExistingDirectory(
            self, "The Ultima I game folder (the one with MAP.BIN and OUT.EXE)", start)
        if not path:
            return
        folder = probe_path(path)
        if folder is None:
            QtWidgets.QMessageBox.warning(self, APP_NAME, "The Ultima I game files (MAP.BIN) were not found there.")
            return
        gd = GameData(folder)
        if gd.problems:
            QtWidgets.QMessageBox.warning(self, APP_NAME, "Those game files look unusual:\n" + "\n".join(gd.problems))
        self.settings.setValue("gamedata", folder)
        self._set_gamedata(gd)
        self._reload_pages()

    def _set_gamedata(self, gd: GameData):
        self.ctx.set_gamedata(gd)
        self._update_data_label()
        self.pages["map"].refresh_tiles()

    def _update_data_label(self):
        gd = self.ctx.gd
        if gd.has_game_files:
            self.data_label.setText(f"Game files: {os.path.basename(gd.source) or gd.source}")
            self.data_label.setToolTip(gd.source + ("\n" + "\n".join(gd.problems) if gd.problems else ""))
        else:
            self.data_label.setText("Game files not found: the map cannot be drawn or checked. "
                                    "Use 'Locate game files' to show it.")
            self.data_label.setToolTip("")

    def set_theme(self, mode: str):
        self.settings.setValue("theme", mode)
        theme.apply(QtWidgets.QApplication.instance(), mode)
        self._reload_pages()

    def about(self):
        QtWidgets.QMessageBox.about(self, f"About {APP_NAME}", ABOUT + f"<p style='opacity:.7'>Qt binding: {QT_API}</p>")

    def closeEvent(self, e):
        if not self.maybe_keep_changes():
            e.ignore()
            return
        self.settings.setValue("geometry", self.saveGeometry())
        e.accept()


def default_roots() -> list[str]:
    pats = [HERE, os.path.join(HERE, ".."), os.getcwd()] + install_globs()
    out = []
    for pat in pats:
        out.extend(sorted(glob.glob(pat)))
    return out


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    QtWidgets.QApplication.setApplicationName(APP_NAME)
    QtWidgets.QApplication.setOrganizationName("u1-save-editor")
    app = QtWidgets.QApplication(argv)
    settings = QtCore.QSettings()
    theme.apply(app, str(settings.value("theme", "system")))

    arg_path = next((a for a in argv[1:] if not a.startswith("-")), None)
    candidates = ([arg_path] if arg_path else []) + [settings.value("save_root", "") or ""] + default_roots()
    root = next((r for r in (find_save_root(c) for c in candidates if c) if r), None)
    gd = GameData.load(path=settings.value("gamedata", "") or None, search_from=root or HERE)

    win = MainWindow(Context(gd), settings)
    geo = settings.value("geometry")
    if geo is not None:
        win.restoreGeometry(geo)
    if root:
        win.open_root(root)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
