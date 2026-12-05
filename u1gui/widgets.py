"""Small reusable widgets and the map-tile picture cache."""

from __future__ import annotations

from typing import Optional

from u1save import objects as O

from .qt import QtCore, QtGui, QtWidgets, Qt, Signal


class TileCache:
    """The game's 16 x 16 map tiles (EGATILES.BIN) as Qt images, scaled with crisp pixels.

    Without the game's tile file, plain coloured squares (terrain) and lettered
    discs (the character, vehicles, monsters) stand in for them.
    """

    def __init__(self, gamedata):
        self.gd = gamedata
        self._images: dict[int, QtGui.QImage] = {}
        self._pixmaps: dict[tuple, QtGui.QPixmap] = {}
        self._table = [QtGui.qRgb(*rgb) for rgb in O.EGA_PALETTE]

    @property
    def real(self) -> bool:
        return bool(self.gd and self.gd.has_tiles)

    def image(self, tile: int) -> QtGui.QImage:
        img = self._images.get(tile)
        if img is None:
            if self.real and 0 <= tile < len(self.gd.tiles):
                raw = self.gd.tiles[tile]
                img = QtGui.QImage(raw, 16, 16, 16, QtGui.QImage.Format.Format_Indexed8)
                img.setColorTable(self._table)
                img = img.convertToFormat(QtGui.QImage.Format.Format_ARGB32)
            else:
                img = self._stand_in(tile)
            self._images[tile] = img
        return img

    def _stand_in(self, tile: int) -> QtGui.QImage:
        img = QtGui.QImage(16, 16, QtGui.QImage.Format.Format_ARGB32)
        if tile in O.TILE_COLOURS:
            img.fill(QtGui.QColor(*O.TILE_COLOURS[tile]))
            return img
        img.fill(Qt.GlobalColor.transparent)
        p = QtGui.QPainter(img)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        if tile == O.TILE_PLAYER:
            colour = QtGui.QColor(255, 255, 255)
        elif O.is_vehicle_tile(tile):
            colour = QtGui.QColor(255, 255, 85)
        else:
            colour = QtGui.QColor(255, 85, 85)
        p.setBrush(colour)
        p.setPen(QtGui.QColor(0, 0, 0))
        p.drawEllipse(QtCore.QRectF(1.5, 1.5, 13, 13))
        f = p.font()
        f.setPixelSize(10)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QtCore.QRectF(0, 0, 16, 16), Qt.AlignmentFlag.AlignCenter, O.tile_name(tile)[:1])
        p.end()
        return img

    def pixmap(self, tile: int, size: int = 32) -> QtGui.QPixmap:
        key = (tile, size)
        pm = self._pixmaps.get(key)
        if pm is None:
            mode = (Qt.TransformationMode.SmoothTransformation if size < 16
                    else Qt.TransformationMode.FastTransformation)
            img = self.image(tile).scaled(size, size, Qt.AspectRatioMode.IgnoreAspectRatio, mode)
            pm = QtGui.QPixmap.fromImage(img)
            self._pixmaps[key] = pm
        return pm

    def icon(self, tile: int, size: int = 32) -> QtGui.QIcon:
        return QtGui.QIcon(self.pixmap(tile, size))


def card(title: str, layout_cls=QtWidgets.QGridLayout) -> tuple[QtWidgets.QGroupBox, QtWidgets.QLayout]:
    box = QtWidgets.QGroupBox(title)
    lay = layout_cls(box)
    lay.setContentsMargins(12, 16, 12, 12)
    if isinstance(lay, QtWidgets.QGridLayout):
        lay.setHorizontalSpacing(12)
        lay.setVerticalSpacing(8)
    return box, lay


def label(text: str = "", role: Optional[str] = None, wrap: bool = False) -> QtWidgets.QLabel:
    lab = QtWidgets.QLabel(text)
    if role:
        lab.setProperty("role", role)
    lab.setWordWrap(wrap)
    return lab


def set_role(w: QtWidgets.QWidget, role: Optional[str]):
    if w.property("role") != role:
        w.setProperty("role", role)
        repolish(w)


def banner(text: str, warn: bool = False) -> QtWidgets.QFrame:
    fr = QtWidgets.QFrame()
    fr.setProperty("role", "banner-warn" if warn else "banner")
    lay = QtWidgets.QHBoxLayout(fr)
    lay.setContentsMargins(12, 8, 12, 8)
    lab = QtWidgets.QLabel(text)
    lab.setWordWrap(True)
    lab.setTextFormat(Qt.TextFormat.RichText)
    lay.addWidget(lab, 1)
    fr.label = lab
    return fr


def button(text: str, primary: bool = False, flat: bool = False, tip: str = "") -> QtWidgets.QPushButton:
    b = QtWidgets.QPushButton(text)
    if primary:
        b.setProperty("primary", True)
    if flat:
        b.setProperty("flat", True)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
    if tip:
        b.setToolTip(tip)
    return b


def repolish(w: QtWidgets.QWidget):
    w.style().unpolish(w)
    w.style().polish(w)


class SpinBox(QtWidgets.QSpinBox):
    """Spin box that ignores the mouse wheel unless focused and flags 'unusual' values."""

    def __init__(self, minimum=0, maximum=255, soft_max: Optional[int] = None, parent=None):
        super().__init__(parent)
        self.setRange(minimum, maximum)
        self.soft_max = soft_max
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.setMinimumWidth(72)
        self.valueChanged.connect(self._update_warn)

    def wheelEvent(self, e):
        if self.hasFocus():
            super().wheelEvent(e)
        else:
            e.ignore()

    def _update_warn(self, v):
        warn = self.soft_max is not None and v > self.soft_max
        if bool(self.property("warn")) != warn:
            self.setProperty("warn", warn)
            repolish(self)

    def set_silently(self, v: int):
        self.blockSignals(True)
        self.setValue(v)
        self.blockSignals(False)
        self._update_warn(self.value())


class SliderSpin(QtWidgets.QWidget):
    """A slider for the normal range plus a spin box for the full range."""

    valueChanged = Signal(int)

    def __init__(self, soft_max=99, maximum=255, parent=None):
        super().__init__(parent)
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.slider = QtWidgets.QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, soft_max)
        self.slider.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.slider.wheelEvent = lambda e: e.ignore()
        self.spin = SpinBox(0, maximum, soft_max)
        self.spin.setMinimumWidth(64)
        lay.addWidget(self.slider, 1)
        lay.addWidget(self.spin)
        self.slider.valueChanged.connect(self._from_slider)
        self.spin.valueChanged.connect(self._from_spin)

    def _from_slider(self, v):
        if self.spin.value() != v and not (v == self.slider.maximum() and self.spin.value() > v):
            self.spin.setValue(v)

    def _from_spin(self, v):
        self.slider.blockSignals(True)
        self.slider.setValue(min(v, self.slider.maximum()))
        self.slider.blockSignals(False)
        self.valueChanged.emit(v)

    def value(self) -> int:
        return self.spin.value()

    def setValue(self, v: int):
        self.spin.setValue(v)

    def set_silently(self, v: int):
        self.spin.set_silently(v)
        self.slider.blockSignals(True)
        self.slider.setValue(min(max(v, 0), self.slider.maximum()))
        self.slider.blockSignals(False)


class Combo(QtWidgets.QComboBox):
    def __init__(self, items=(), parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        for text, data in items:
            self.addItem(text, data)

    def wheelEvent(self, e):
        if self.hasFocus():
            super().wheelEvent(e)
        else:
            e.ignore()

    def set_data_silently(self, data):
        self.blockSignals(True)
        idx = self.findData(data)
        self.setCurrentIndex(idx if idx >= 0 else 0)
        self.blockSignals(False)

    def set_items(self, items, current=None):
        """Replace the entries without emitting signals; keep ``current`` selected."""
        self.blockSignals(True)
        self.clear()
        for item in items:
            text, data = item[0], item[1]
            if len(item) > 2 and item[2] is not None:
                self.addItem(item[2], text, data)
            else:
                self.addItem(text, data)
        idx = self.findData(current)
        self.setCurrentIndex(idx if idx >= 0 else 0)
        self.blockSignals(False)


def rule() -> QtWidgets.QFrame:
    fr = QtWidgets.QFrame()
    fr.setProperty("role", "rule")
    return fr
