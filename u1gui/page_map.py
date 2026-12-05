"""Map page: the overworld drawn from the game's own files, teleporting, vehicles, monsters."""

from __future__ import annotations

from typing import Optional

from u1save import objects as O
from u1save.player import MAX_OBJECTS, MapObject

from . import theme
from .page_character import Page
from .qt import QtCore, QtGui, QtWidgets, Qt, Signal
from .widgets import Combo, SpinBox, button, card, label, set_role

BASE = 16                       # pixels per square in the pre-rendered map (the tiles' own size)
ZOOMS = [(4, "25%"), (8, "50%"), (16, "100%"), (24, "150%"), (32, "200%")]
DEFAULT_ZOOM = 16


class MapView(QtWidgets.QWidget):
    """The 168 x 156 overworld. Click selects a square, double-click asks to go there."""

    squareClicked = Signal(int, int)
    squareActivated = Signal(int, int)
    squareHovered = Signal(int, int)

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.pd = None
        self.zoom = DEFAULT_ZOOM
        self.selected: Optional[tuple[int, int]] = None
        self.base: Optional[QtGui.QPixmap] = None
        self._gd = None
        self._hover = (-1, -1)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._resize()

    def _resize(self):
        self.setFixedSize(O.MAP_W * self.zoom, O.MAP_H * self.zoom)

    def set_zoom(self, z: int):
        self.zoom = z
        self._resize()
        self.update()

    def rebuild(self):
        """Render the terrain once at the tiles' own size (only when the game data changes)."""
        gd = self.ctx.gd
        self._gd = gd
        if not gd.has_map:
            self.base = None
            self.update()
            return
        img = QtGui.QImage(O.MAP_W * BASE, O.MAP_H * BASE, QtGui.QImage.Format.Format_RGB32)
        p = QtGui.QPainter(img)
        tiles = {t: self.ctx.tiles.image(t) for t in set(gd.map)}
        for y in range(O.MAP_H):
            row = gd.map[y * O.MAP_W:(y + 1) * O.MAP_W]
            for x, t in enumerate(row):
                p.drawImage(x * BASE, y * BASE, tiles[t])
        p.end()
        self.base = QtGui.QPixmap.fromImage(img)
        self.update()

    def ensure_current(self):
        if self._gd is not self.ctx.gd:
            self.rebuild()

    def square_rect(self, x: int, y: int) -> QtCore.QRect:
        z = self.zoom
        return QtCore.QRect(x * z, y * z, z, z)

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        z = self.zoom
        r = e.rect()
        c = theme.CURRENT
        if z < BASE:
            p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        if self.base is not None:
            s = BASE / z
            p.drawPixmap(QtCore.QRectF(r), self.base, QtCore.QRectF(r.x() * s, r.y() * s, r.width() * s,
                                                                      r.height() * s))
        else:
            p.fillRect(r, QtGui.QColor(c["base"]))
            for n in range(1, O.NUM_PLACES + 1):
                x, y = O.PLACE_XY[n]
                p.drawPixmap(self.square_rect(x, y), self.ctx.tiles.pixmap(O.PLACE_KIND_TILE[O.place_kind(n)], z))
        if self.pd is None:
            return
        for o in self.pd.objects()[1:]:
            p.drawPixmap(self.square_rect(o.x, o.y), self.ctx.tiles.pixmap(o.tile, z))
        px, py = self.pd.get("x"), self.pd.get("y")
        player = self.pd.player_object()
        tile = player.tile if (player.tile == O.TILE_PLAYER or O.is_vehicle_tile(player.tile)) else O.TILE_PLAYER
        p.drawPixmap(self.square_rect(px, py), self.ctx.tiles.pixmap(tile, z))
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        pen = QtGui.QPen(QtGui.QColor(c["accent"]), max(2.0, z / 6))
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        centre = QtCore.QPointF((px + 0.5) * z, (py + 0.5) * z)
        p.drawEllipse(centre, z * 1.1, z * 1.1)
        if self.selected is not None:
            sx, sy = self.selected
            pen = QtGui.QPen(QtGui.QColor("#ffffff"), max(1.5, z / 8))
            p.setPen(pen)
            p.drawRect(QtCore.QRectF(sx * z, sy * z, z, z).adjusted(-1, -1, 1, 1))
            pen.setColor(QtGui.QColor("#000000"))
            pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawRect(QtCore.QRectF(sx * z, sy * z, z, z).adjusted(-1, -1, 1, 1))

    def _square(self, e) -> tuple[int, int]:
        pos = e.position().toPoint() if hasattr(e, "position") else e.pos()
        return pos.x() // self.zoom, pos.y() // self.zoom

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            x, y = self._square(e)
            if 0 <= x < O.MAP_W and 0 <= y < O.MAP_H:
                self.squareClicked.emit(x, y)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            x, y = self._square(e)
            if 0 <= x < O.MAP_W and 0 <= y < O.MAP_H:
                self.squareActivated.emit(x, y)

    def mouseMoveEvent(self, e):
        sq = self._square(e)
        if sq != self._hover and 0 <= sq[0] < O.MAP_W and 0 <= sq[1] < O.MAP_H:
            self._hover = sq
            self.squareHovered.emit(*sq)


class MapPage(Page):
    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        outer = QtWidgets.QHBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 16)
        outer.setSpacing(12)

        # the map --------------------------------------------------------------------------
        left = QtWidgets.QVBoxLayout()
        left.setSpacing(8)
        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(label("Zoom"))
        self.zoom = Combo([(text, z) for z, text in ZOOMS])
        self.zoom.set_data_silently(DEFAULT_ZOOM)
        self.zoom.currentIndexChanged.connect(self._zoom_changed)
        bar.addWidget(self.zoom)
        find = button("Show the character", flat=True)
        find.clicked.connect(self.centre_on_player)
        bar.addWidget(find)
        bar.addStretch(1)
        self.hover = label("", "dim")
        bar.addWidget(self.hover)
        left.addLayout(bar)
        self.view = MapView(ctx)
        self.scroll = QtWidgets.QScrollArea()
        self.scroll.setProperty("role", "map")
        self.scroll.setWidget(self.view)
        self.scroll.setWidgetResizable(False)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        left.addWidget(self.scroll, 1)
        self.no_map = label("", "hint", True)
        left.addWidget(self.no_map)
        left.addWidget(label("Click a square to select it, double-click to move the character there. "
                             "Edit with the game closed (Q)uit & save first).", "hint", True))
        outer.addLayout(left, 1)

        # side panel -----------------------------------------------------------------------
        side_inner = QtWidgets.QWidget()
        side = QtWidgets.QVBoxLayout(side_inner)
        side.setContentsMargins(0, 0, 4, 0)
        side.setSpacing(12)

        box, g = card("Character")
        self.pos_label = label("", wrap=True)
        self.riding = Combo([("On foot", 0)] + [(n, i) for i, n in enumerate(O.TRANSPORTS) if i])
        self.riding.setToolTip("Boards or leaves a vehicle the way the game's B)oard and X-it commands do. "
                               "A vehicle standing on the character's square is boarded; otherwise one "
                               "appears (and is counted as owned).")
        self.riding.currentIndexChanged.connect(self._riding_changed)
        self.riding_note = label("", "hint", True)
        g.addWidget(self.pos_label, 0, 0, 1, 2)
        g.addWidget(label("Riding"), 1, 0)
        g.addWidget(self.riding, 1, 1)
        g.addWidget(self.riding_note, 2, 0, 1, 2)
        g.setColumnStretch(1, 1)
        side.addWidget(box)

        box, g = card("Selected square")
        self.sel_x = SpinBox(0, O.MAP_W - 1)
        self.sel_y = SpinBox(0, O.MAP_H - 1)
        self.sel_x.setMinimumWidth(60)
        self.sel_y.setMinimumWidth(60)
        xy = QtWidgets.QHBoxLayout()
        xy.addWidget(label("X"))
        xy.addWidget(self.sel_x)
        xy.addSpacing(8)
        xy.addWidget(label("Y"))
        xy.addWidget(self.sel_y)
        xy.addStretch(1)
        g.addLayout(xy, 0, 0, 1, 2)
        self.sel_desc = label("", wrap=True)
        g.addWidget(self.sel_desc, 1, 0, 1, 2)
        self.sel_status = label("", wrap=True)
        g.addWidget(self.sel_status, 2, 0, 1, 2)
        self.move_btn = button("Move the character here", primary=True)
        self.move_btn.clicked.connect(self.move_here)
        g.addWidget(self.move_btn, 3, 0, 1, 2)
        self.remove_here = button("Remove it", tip="A removed vehicle is also taken off the vehicles owned.")
        self.remove_here.clicked.connect(self._remove_selected_square)
        g.addWidget(self.remove_here, 4, 0, 1, 2)
        self.put_kind = Combo([(n, i) for i, n in enumerate(O.TRANSPORTS) if i])
        self.put_kind.currentIndexChanged.connect(lambda _: self._describe_selection())
        self.put_btn = button("Put here", tip="Leave a vehicle of this kind on the selected square. "
                                              "It is added to the vehicles owned (Inventory tab).")
        self.put_btn.clicked.connect(self.put_vehicle)
        g.addWidget(self.put_kind, 5, 0)
        g.addWidget(self.put_btn, 5, 1)
        self.put_note = label("", "hint", True)
        g.addWidget(self.put_note, 6, 0, 1, 2)
        g.setColumnStretch(0, 1)
        side.addWidget(box)
        self.sel_x.valueChanged.connect(lambda _: self._select(self.sel_x.value(), self.sel_y.value(), centre=True))
        self.sel_y.valueChanged.connect(lambda _: self._select(self.sel_x.value(), self.sel_y.value(), centre=True))

        box, g = card("Places", QtWidgets.QVBoxLayout)
        self.place_filter = QtWidgets.QLineEdit()
        self.place_filter.setPlaceholderText("Find a town, castle, landmark or dungeon...")
        self.place_filter.setClearButtonEnabled(True)
        self.place_filter.textChanged.connect(self._filter_places)
        g.addWidget(self.place_filter)
        self.places = QtWidgets.QListWidget()
        self.places.setIconSize(QtCore.QSize(16, 16))
        self.places.setMinimumHeight(180)
        self.places.currentItemChanged.connect(self._place_chosen)
        self.places.itemDoubleClicked.connect(lambda it: self.move_here())
        g.addWidget(self.places, 1)
        g.addWidget(label("Double-click a place to go there. Enter it in the game with E.", "hint", True))
        side.addWidget(box, 1)

        box, g = card("On the map", QtWidgets.QVBoxLayout)
        self.obj_count = label("", "hint")
        g.addWidget(self.obj_count)
        self.objects = QtWidgets.QListWidget()
        self.objects.setIconSize(QtCore.QSize(16, 16))
        self.objects.setMinimumHeight(130)
        self.objects.currentItemChanged.connect(self._object_chosen)
        g.addWidget(self.objects, 1)
        row = QtWidgets.QHBoxLayout()
        self.remove_btn = button("Remove", tip="A removed vehicle is also taken off the vehicles owned.")
        self.remove_btn.clicked.connect(self.remove_selected_object)
        self.clear_btn = button("Remove all monsters")
        self.clear_btn.clicked.connect(self.remove_monsters)
        row.addWidget(self.remove_btn)
        row.addWidget(self.clear_btn)
        row.addStretch(1)
        g.addLayout(row)
        side.addWidget(box, 1)

        side_scroll = self._scroll(side_inner)
        side_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        side_scroll.setFixedWidth(350)
        outer.addWidget(side_scroll)

        self.view.squareClicked.connect(lambda x, y: self._select(x, y))
        self.view.squareActivated.connect(self._activated)
        self.view.squareHovered.connect(self._hovered)
        self._fill_places()

    # -- data in/out ----------------------------------------------------------------------------
    def load(self, slot):
        first = self.slot is not slot
        super().load(slot)
        self.view.pd = slot.player
        self.view.ensure_current()
        self.no_map.setText("" if self.ctx.gd.has_map else
                            "The map needs the game's MAP.BIN: use 'Locate game files...'. Without it only "
                            "the places are shown and the terrain cannot be checked.")
        self.no_map.setVisible(not self.ctx.gd.has_map)
        if first or self.view.selected is None:
            self._select(self.pd.get("x"), self.pd.get("y"), centre=False)
        self.refresh()
        if first:
            QtCore.QTimer.singleShot(0, self.centre_on_player)

    def refresh(self):
        pd = self.pd
        gd = self.ctx.gd
        x, y = pd.get("x"), pd.get("y")
        here = gd.describe_square(x, y)
        self.pos_label.setText(f"<b>{x}, {y}</b> in the {O.LANDS[pd.land]}" + (f"<br>at {here}" if here else ""))
        t = pd.get("transport")
        if self.riding.findData(t) < 0:
            self.riding.addItem(f"Unknown ({t})", t)
        self.riding.set_data_silently(t)
        self.riding_note.setText(O.TRANSPORT_NOTES[t] if t < len(O.TRANSPORT_NOTES) else "")
        self._fill_objects()
        self._describe_selection()
        self.view.update()

    def _fill_places(self):
        self.places.clear()
        for n in range(1, O.NUM_PLACES + 1):
            x, y = O.PLACE_XY[n]
            it = QtWidgets.QListWidgetItem(f"{O.PLACES[n]}  ({x}, {y})")
            it.setData(Qt.ItemDataRole.UserRole, n)
            it.setToolTip(f"{O.place_kind(n).capitalize()} in the {O.LANDS[O.land_of(x, y)]}")
            self.places.addItem(it)
        self._place_icons()

    def _place_icons(self):
        for i in range(self.places.count()):
            it = self.places.item(i)
            n = it.data(Qt.ItemDataRole.UserRole)
            it.setIcon(self.ctx.tiles.icon(O.PLACE_KIND_TILE[O.place_kind(n)], 16))

    def _filter_places(self, text: str):
        text = text.strip().lower()
        for i in range(self.places.count()):
            it = self.places.item(i)
            n = it.data(Qt.ItemDataRole.UserRole)
            hay = f"{O.PLACES[n]} {O.place_kind(n)} {O.LANDS[O.place_land(n)]}".lower()
            it.setHidden(bool(text) and text not in hay)

    def _fill_objects(self):
        pd = self.pd
        cur = self.objects.currentItem()
        cur_xy = cur.data(Qt.ItemDataRole.UserRole + 1) if cur else None
        self.objects.blockSignals(True)
        self.objects.clear()
        for i, o in enumerate(pd.objects()):
            if i == 0:
                continue
            extra = f", hits {o.hits}" if o.is_monster else ""
            it = QtWidgets.QListWidgetItem(self.ctx.tiles.icon(o.tile, 16), f"{o.name} at {o.x}, {o.y}{extra}")
            it.setData(Qt.ItemDataRole.UserRole, i)
            it.setData(Qt.ItemDataRole.UserRole + 1, (o.x, o.y))
            self.objects.addItem(it)
            if cur_xy == (o.x, o.y):
                self.objects.setCurrentItem(it)
        self.objects.blockSignals(False)
        n = pd.object_count - 1
        monsters = sum(1 for o in pd.objects()[1:] if o.is_monster)
        self.obj_count.setText(f"{n} vehicle(s) and monster(s); the game keeps at most {MAX_OBJECTS - 1}.")
        self.remove_btn.setEnabled(self.objects.currentItem() is not None)
        self.clear_btn.setEnabled(monsters > 0)

    # -- selection ---------------------------------------------------------------------------------
    def _select(self, x: int, y: int, centre: bool = False):
        x = max(0, min(O.MAP_W - 1, x))
        y = max(0, min(O.MAP_H - 1, y))
        old = self.view.selected
        self.view.selected = (x, y)
        for s, v in ((self.sel_x, x), (self.sel_y, y)):
            s.set_silently(v)
        if old is not None:
            self.view.update(self.view.square_rect(*old).adjusted(-4, -4, 4, 4))
        self.view.update(self.view.square_rect(x, y).adjusted(-4, -4, 4, 4))
        if centre:
            self.centre_on(x, y)
        if self.slot is not None:
            self._describe_selection()

    def _describe_selection(self):
        if self.view.selected is None or self.slot is None:
            return
        pd, gd = self.pd, self.ctx.gd
        x, y = self.view.selected
        parts = [f"<b>{x}, {y}</b>"]
        desc = gd.describe_square(x, y)
        if desc:
            parts.append(desc)
        i = pd.object_at(x, y)
        obj = pd.object(i) if i >= 0 else None
        if obj is not None:
            parts.append(f"{obj.name}" + (f" (hits {obj.hits})" if obj.is_monster else ""))
        parts.append(O.LANDS[O.land_of(x, y)])
        self.sel_desc.setText(" · ".join(parts))
        if (x, y) == (pd.get("x"), pd.get("y")):
            ok, why = False, "The character is here."
            self.sel_status.setText(why)
            set_role(self.sel_status, "dim")
        else:
            ok, why = gd.check_move(pd, x, y)
            if ok:
                self.sel_status.setText("✓ The character can stand here." + (f" ({why})" if why else ""))
                set_role(self.sel_status, "ok")
            else:
                self.sel_status.setText(f"✗ Not here: {why}.")
                set_role(self.sel_status, "bad")
        self.move_btn.setEnabled(ok)
        self.remove_here.setVisible(obj is not None)
        if obj is not None:
            self.remove_here.setText(f"Remove the {obj.name.lower()}")
        # putting a vehicle down
        tile = gd.tile_at(x, y)
        kind = self.put_kind.currentData()
        if obj is not None or (x, y) == (pd.get("x"), pd.get("y")):
            can, note = False, "The square is taken."
        elif pd.object_count >= MAX_OBJECTS:
            can, note = False, "The map already holds as many objects as the game allows."
        elif tile is None:
            can, note = False, "Needs the game's MAP.BIN to check the ground."
        else:
            can, note = O.can_park(tile, kind)
            note = "" if can else f"Not here: {note}."
        self.put_btn.setEnabled(can)
        self.put_note.setText(note)

    def _hovered(self, x: int, y: int):
        desc = self.ctx.gd.describe_square(x, y)
        if self.pd is not None:
            i = self.pd.object_at(x, y)
            if i >= 0:
                desc = (desc + ", " if desc else "") + self.pd.object(i).name
            if (x, y) == (self.pd.get("x"), self.pd.get("y")):
                desc = (desc + ", " if desc else "") + self.pd.name
        self.hover.setText(f"{x}, {y}  {desc}")

    def centre_on(self, x: int, y: int):
        z = self.view.zoom
        vp = self.scroll.viewport()
        self.scroll.horizontalScrollBar().setValue(int((x + 0.5) * z - vp.width() / 2))
        self.scroll.verticalScrollBar().setValue(int((y + 0.5) * z - vp.height() / 2))

    def centre_on_player(self):
        if self.slot is not None:
            self.centre_on(self.pd.get("x"), self.pd.get("y"))

    def _zoom_changed(self):
        vp = self.scroll.viewport()
        old = self.view.zoom
        cx = (self.scroll.horizontalScrollBar().value() + vp.width() / 2) / old
        cy = (self.scroll.verticalScrollBar().value() + vp.height() / 2) / old
        self.view.set_zoom(self.zoom.currentData())
        self.centre_on(int(cx), int(cy))

    def _place_chosen(self, cur, _prev=None):
        if cur is None:
            return
        n = cur.data(Qt.ItemDataRole.UserRole)
        self._select(*O.PLACE_XY[n], centre=True)

    def _object_chosen(self, cur, _prev=None):
        self.remove_btn.setEnabled(cur is not None)
        if cur is not None:
            self._select(*cur.data(Qt.ItemDataRole.UserRole + 1), centre=True)

    def _activated(self, x: int, y: int):
        self._select(x, y)
        if self.move_btn.isEnabled():
            self.move_here()

    # -- edits ---------------------------------------------------------------------------------------
    def move_here(self):
        if self.slot is None or self.view.selected is None:
            return
        x, y = self.view.selected
        ok, why = self.ctx.gd.check_move(self.pd, x, y)
        if not ok:
            QtWidgets.QMessageBox.warning(self, "Move", f"The character cannot stand at {x}, {y}: {why}.")
            return
        self.pd.move_player(x, y, terrain=self.ctx.gd.tile_at(x, y))
        self.refresh()
        self.changed.emit()

    def _riding_changed(self):
        t = self.riding.currentData()
        if self.slot is None or t is None or t == self.pd.get("transport"):
            return
        ok, why = self.ctx.gd.check_transport(self.pd, t)
        if not ok:
            QtWidgets.QMessageBox.warning(self, "Riding", why[0].upper() + why[1:] + ".")
            self.refresh()
            return
        x, y = self.pd.get("x"), self.pd.get("y")
        self.pd.set_transport(t, terrain=self.ctx.gd.tile_at(x, y))
        self.refresh()
        self.changed.emit()

    def put_vehicle(self):
        if self.slot is None or self.view.selected is None:
            return
        x, y = self.view.selected
        kind = self.put_kind.currentData()
        tile = self.ctx.gd.tile_at(x, y)
        try:
            self.pd.add_object(MapObject(O.TRANSPORT_TILES[kind], tile if tile is not None else 1, x, y))
        except ValueError as e:
            QtWidgets.QMessageBox.warning(self, "Vehicle", str(e))
            return
        if self.pd.count("transport", kind) < 255:
            self.pd.set_count("transport", kind, self.pd.count("transport", kind) + 1)
        self.refresh()
        self.changed.emit()

    def _remove_index(self, i: int):
        obj = self.pd.object(i)
        self.pd.remove_object(i)
        kind = O.VEHICLE_TILE_TRANSPORT.get(obj.tile)
        if kind and self.pd.count("transport", kind) > 0:
            self.pd.set_count("transport", kind, self.pd.count("transport", kind) - 1)

    def _remove_selected_square(self):
        if self.slot is None or self.view.selected is None:
            return
        i = self.pd.object_at(*self.view.selected)
        if i >= 0:
            self._remove_index(i)
            self.refresh()
            self.changed.emit()

    def remove_selected_object(self):
        cur = self.objects.currentItem()
        if self.slot is None or cur is None:
            return
        self._remove_index(cur.data(Qt.ItemDataRole.UserRole))
        self.refresh()
        self.changed.emit()

    def remove_monsters(self):
        if self.slot is None:
            return
        removed = 0
        i = 1
        while i < self.pd.object_count:
            if self.pd.object(i).is_monster:
                self.pd.remove_object(i)
                removed += 1
            else:
                i += 1
        if removed:
            self.refresh()
            self.changed.emit()

    def refresh_tiles(self):
        """The tile pictures changed (theme or game files): redraw everything."""
        self.view.rebuild()
        self._place_icons()
        if self.slot is not None:
            self.refresh()
