"""Advanced page: every field as a raw number, the 40 map-object records, and a hex view."""

from __future__ import annotations

import html

from u1save import objects as O
from u1save.player import FIELDS, MAX_OBJECTS, OBJECT_SIZE, MapObject

from . import theme
from .page_character import Page
from .qt import QtGui, QtWidgets, Qt
from .widgets import banner, card, label

OBJ_COLUMNS = ["Tile", "What", "Stands on", "X", "Y", "Hits", "+10", "+12", "+14"]
OBJ_WORD = {0: 0, 2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 6, 8: 7}     # table column -> word in the record


class AdvancedPage(Page):
    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self._loading = False
        inner = QtWidgets.QWidget()
        root = QtWidgets.QVBoxLayout(inner)
        root.setContentsMargins(16, 12, 16, 16)
        root.setSpacing(12)
        root.addWidget(banner("<b>Raw values.</b> Numbers typed here go into the save exactly as given, "
                              "without the checks and the keeping-in-step the other tabs do (for example, "
                              "changing X here does not move the character's map icon). The editor makes a "
                              "backup on every save.", warn=True))

        row = QtWidgets.QHBoxLayout()
        row.setSpacing(12)
        box, g = card("Fields", QtWidgets.QVBoxLayout)
        self.fields = QtWidgets.QTableWidget(len(FIELDS), 3)
        self.fields.setHorizontalHeaderLabels(["Offset", "Field", "Value"])
        self.fields.verticalHeader().hide()
        self.fields.setAlternatingRowColors(True)
        self.fields.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.fields.setMinimumHeight(420)
        mono = QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.SystemFont.FixedFont)
        self._keys = list(FIELDS)
        for r, key in enumerate(self._keys):
            f = FIELDS[key]
            off = QtWidgets.QTableWidgetItem(f"{f.offset:#06x}")
            off.setFont(mono)
            off.setFlags(Qt.ItemFlag.ItemIsEnabled)
            name = QtWidgets.QTableWidgetItem(f"{f.label}  ({key})")
            name.setFlags(Qt.ItemFlag.ItemIsEnabled)
            name.setToolTip(f.tip)
            self.fields.setItem(r, 0, off)
            self.fields.setItem(r, 1, name)
            self.fields.setItem(r, 2, QtWidgets.QTableWidgetItem(""))
        self.fields.itemChanged.connect(self._field_edited)
        g.addWidget(self.fields)
        row.addWidget(box, 1)

        box, g = card("Map objects", QtWidgets.QVBoxLayout)
        g.addWidget(label("Object 0 is the character. Records after the last live one are left-overs the "
                          "game ignores (shown dimmed).", "hint", True))
        self.objs = QtWidgets.QTableWidget(MAX_OBJECTS, len(OBJ_COLUMNS))
        self.objs.setHorizontalHeaderLabels(OBJ_COLUMNS)
        self.objs.setVerticalHeaderLabels([str(i) for i in range(MAX_OBJECTS)])
        self.objs.setAlternatingRowColors(True)
        hh = self.objs.horizontalHeader()
        hh.setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.objs.setMinimumHeight(420)
        for r in range(MAX_OBJECTS):
            for c in range(len(OBJ_COLUMNS)):
                it = QtWidgets.QTableWidgetItem("")
                if c == 1:
                    it.setFlags(Qt.ItemFlag.ItemIsEnabled)
                self.objs.setItem(r, c, it)
        self.objs.itemChanged.connect(self._object_edited)
        g.addWidget(self.objs)
        row.addWidget(box, 1)
        root.addLayout(row)

        box, g = card("Raw save data", QtWidgets.QVBoxLayout)
        g.addWidget(label("Read-only. Bytes changed since the save was loaded are highlighted.", "hint"))
        self.raw = QtWidgets.QTextEdit()
        self.raw.setReadOnly(True)
        self.raw.setFont(mono)
        self.raw.setMinimumHeight(360)
        self.raw.setLineWrapMode(QtWidgets.QTextEdit.LineWrapMode.NoWrap)
        g.addWidget(self.raw)
        root.addWidget(box)
        root.addStretch(1)

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self._scroll(inner))

    def load(self, slot):
        super().load(slot)
        self._loading = True
        pd = self.pd
        for r, key in enumerate(self._keys):
            self.fields.item(r, 2).setText(str(pd.get(key)))
        dim = QtGui.QColor(theme.CURRENT["dim"])
        text = QtGui.QColor(theme.CURRENT["text"])
        live = pd.object_count
        for r in range(MAX_OBJECTS):
            o = pd.object(r)
            values = [o.tile, o.name, o.terrain, o.x, o.y, o.hits, *o.extra]
            if r >= live:
                values[1] = "(not in use)"
            for c, v in enumerate(values):
                it = self.objs.item(r, c)
                it.setText(str(v) if c != 2 else f"{v} {O.TERRAIN_NAMES.get(v, O.tile_name(v))}")
                it.setForeground(text if r < live else dim)
        self._loading = False
        self.refresh_raw()

    def refresh_raw(self):
        if self.slot is None:
            return
        pd = self.pd
        cur, orig = pd.data, pd.original
        accent = theme.CURRENT["accent"]
        dim = theme.CURRENT["dim"]
        lines = []
        for row in range(0, len(cur), 16):
            cells, text = [], []
            for i in range(row, min(row + 16, len(cur))):
                b = cur[i]
                h = f"{b:02x}"
                ch = html.escape(chr(b)) if 32 <= b < 127 else "."
                if b != orig[i]:
                    h = f"<span style='color:{accent};font-weight:700'>{h}</span>"
                    ch = f"<span style='color:{accent};font-weight:700'>{ch}</span>"
                cells.append(h)
                text.append(ch)
            lines.append(f"<span style='color:{dim}'>{row:04x}</span>  {' '.join(cells)}  {''.join(text)}")
        self.raw.setHtml("<pre style='margin:0'>" + "<br>".join(lines) + "</pre>")

    def _parse(self, text: str):
        text = text.strip().split()[0] if text.strip() else ""
        return int(text, 0)

    def _field_edited(self, it: QtWidgets.QTableWidgetItem):
        if self._loading or self.slot is None or it.column() != 2:
            return
        key = self._keys[it.row()]
        try:
            v = self._parse(it.text())
            if v != self.pd.get(key):
                self.pd.set_raw(key, v)
                self.changed.emit()
        except ValueError as e:
            QtWidgets.QMessageBox.warning(self, "Field", f"{FIELDS[key].label}: {e or 'not a number'}")
        self.load(self.slot)

    def _object_edited(self, it: QtWidgets.QTableWidgetItem):
        if self._loading or self.slot is None or it.column() not in OBJ_WORD:
            return
        r = it.row()
        try:
            v = self._parse(it.text())
            if not -0x8000 <= v <= 0xFFFF:
                raise ValueError("a word is -32768 to 65535")
        except ValueError as e:
            QtWidgets.QMessageBox.warning(self, "Map object", str(e) or "not a number")
            self.load(self.slot)
            return
        o = self.pd.object(r)
        words = [o.tile, o.terrain, o.x, o.y, o.hits, *o.extra]
        w = OBJ_WORD[it.column()]
        if words[w] != v:
            words[w] = v
            self.pd.set_object(r, MapObject(words[0], words[1], words[2], words[3], words[4], tuple(words[5:8])))
            self.changed.emit()
        self.load(self.slot)


assert OBJECT_SIZE == 16
