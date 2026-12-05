"""Dialogs: backups, about."""

from __future__ import annotations

import datetime as _dt
import os

from .qt import QtCore, QtGui, QtWidgets, Qt
from .widgets import button, label


class BackupsDialog(QtWidgets.QDialog):
    def __init__(self, slot, parent=None):
        super().__init__(parent)
        self.slot = slot
        self.chosen = None
        self.setWindowTitle(f"Backups of {slot.file_name}")
        self.resize(560, 420)
        lay = QtWidgets.QVBoxLayout(self)
        lay.addWidget(label(f"Backups are made automatically every time the editor saves.<br>"
                            f"<span style='opacity:.7'>{slot.backup_root}</span>", wrap=True))
        self.list = QtWidgets.QListWidget()
        lay.addWidget(self.list, 1)
        backups = slot.list_backups()
        for path in backups:
            name = os.path.basename(path)
            try:
                when = _dt.datetime.strptime(name[:15], "%Y%m%d-%H%M%S").strftime("%d %b %Y  %H:%M:%S")
            except ValueError:
                when = name
            summary = ""
            try:
                from u1save.player import PlayerData
                pd = PlayerData.load(os.path.join(path, slot.file_name))
                summary = f"    {pd.name}, {pd.describe().lower()}"
            except (OSError, ValueError):
                pass
            it = QtWidgets.QListWidgetItem(f"{when}{summary}")
            it.setData(Qt.ItemDataRole.UserRole, path)
            self.list.addItem(it)
        if self.list.count() == 0:
            it = QtWidgets.QListWidgetItem("No backups yet.")
            it.setFlags(Qt.ItemFlag.NoItemFlags)
            self.list.addItem(it)
        else:
            self.list.setCurrentRow(0)
        row = QtWidgets.QHBoxLayout()
        open_btn = button("Open folder")
        open_btn.clicked.connect(self._open_folder)
        row.addWidget(open_btn)
        row.addStretch(1)
        restore = button("Restore selected", primary=True)
        restore.clicked.connect(self._restore)
        restore.setEnabled(bool(backups))
        close = button("Close")
        close.clicked.connect(self.reject)
        row.addWidget(restore)
        row.addWidget(close)
        lay.addLayout(row)

    def _open_folder(self):
        os.makedirs(self.slot.backup_root, exist_ok=True)
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(self.slot.backup_root))

    def _restore(self):
        cur = self.list.currentItem()
        if cur is None or not cur.data(Qt.ItemDataRole.UserRole):
            return
        if QtWidgets.QMessageBox.question(
                self, "Restore backup",
                "Replace the save with this backup?\nThe current file is backed up first.") \
                != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        self.chosen = cur.data(Qt.ItemDataRole.UserRole)
        self.accept()


ABOUT = """
<h2>Ultima I Save Editor</h2>
<p>Edits the characters in Ultima I: The First Age of Darkness save games
(PLAYER1.U1-PLAYER4.U1, the 1986 PC version sold by GOG): name, race, class,
attributes, hits, food, coin, experience, weapons, armour, spells, gems,
vehicles, the kings' quests, and the character's place on the map.</p>
<p><b>Safety:</b> every save is written atomically and the previous file is kept in
<i>u1editor-backups</i> next to the saves. Quit the game (Q)uit &amp; save) before
editing, then start it again and continue the game.</p>
<p><b>Thanks to</b> the ModdingWiki's Ultima I save game page (TheAlmightyGuru and Daniel
D'Agostino) and FPSVlad's ultima1-save-editor, which worked out much of the format
first. The rest - quests, map objects, the movement rules - comes from the game's own code.</p>
<p>The map and its tiles are read from your own copy of the game.</p>
"""
