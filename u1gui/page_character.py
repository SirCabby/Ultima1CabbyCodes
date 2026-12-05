"""Character page: identity, attributes, hits, food, coin, experience, and moves (what the shops sell)."""

from __future__ import annotations

from u1save import objects as O
from u1save.player import FIELDS, NAME_LEN

from .qt import QtCore, QtGui, QtWidgets, Qt, Signal
from .widgets import Combo, SliderSpin, SpinBox, button, card, label


def _names(indices) -> str:
    """'dagger, axe, sword, bow & arrows and wand'"""
    names = [O.WEAPONS[i].lower() for i in indices]
    return ", ".join(names[:-1]) + " and " + names[-1]


MOVES_TIP = (
    "Turns taken: the game adds one for every command, anywhere.\n\n"
    "The town shops sell more as moves pass. A weapon shop stocks five weapons, either the\n"
    f"{_names(O.town_weapons(2))} or the {_names(O.town_weapons(1))},\n"
    f"and sells two at first, the third from {O.WEAPON_SHOP_STEP:,} moves, the fourth at "
    f"{2 * O.WEAPON_SHOP_STEP:,} and the fifth after {O.SHOP_MOVES:,}.\n"
    f"After {O.SHOP_MOVES:,} moves the armour shops also sell vacuum and reflect suits, and the transport\n"
    "shops aircars and shuttles (in towns with grass beside them).\n\n"
    f"The {_names(range(11, len(O.WEAPONS)))} are never sold.")


class Page(QtWidgets.QWidget):
    changed = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.slot = None

    @property
    def pd(self):
        return self.slot.player

    def load(self, slot):
        self.slot = slot

    def _scroll(self, inner: QtWidgets.QWidget) -> QtWidgets.QScrollArea:
        sa = QtWidgets.QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        sa.setWidget(inner)
        return sa

    def _set(self, key, value):
        if self.slot is None or value is None:
            return
        if self.pd.get(key) == value:
            return
        self.pd.set(key, value)
        self.after_set(key)
        self.changed.emit()

    def after_set(self, key):
        """Hook for pages that show values derived from what was just set."""


class CharacterPage(Page):
    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        inner = QtWidgets.QWidget()
        root = QtWidgets.QVBoxLayout(inner)
        root.setContentsMargins(16, 12, 16, 16)
        root.setSpacing(12)

        grid = QtWidgets.QGridLayout()
        grid.setSpacing(12)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        root.addLayout(grid)
        root.addStretch(1)

        # identity ---------------------------------------------------------------------
        box, g = card("Identity")
        self.name = QtWidgets.QLineEdit()
        self.name.setMaxLength(NAME_LEN)
        self.name.setValidator(QtGui.QRegularExpressionValidator(
            QtCore.QRegularExpression(r"[ -~]{0,%d}" % NAME_LEN)))
        self.name.setToolTip(f"Up to {NAME_LEN} plain letters.")
        self.race = Combo([(n, i) for i, n in enumerate(O.RACES)])
        self.char_class = Combo([(n, i) for i, n in enumerate(O.CLASSES)])
        self.sex = Combo([(n, i) for i, n in enumerate(O.SEXES)])
        self.race.setToolTip("From the manual: humans are gifted with intellect, elves with agility, "
                             "dwarves with strength and bobbits with wisdom.")
        self.char_class.setToolTip("From the manual: a cleric's spells never fail, only wizards may buy the "
                                   "most powerful spells, and thieves steal and pick locks more easily.")
        for r, (text, w) in enumerate((("Name", self.name), ("Race", self.race), ("Class", self.char_class),
                                       ("Sex", self.sex))):
            g.addWidget(label(text), r, 0)
            g.addWidget(w, r, 1)
        g.setColumnStretch(1, 1)
        g.setRowStretch(4, 1)
        grid.addWidget(box, 0, 0)

        # attributes -------------------------------------------------------------------
        box, g = card("Attributes")
        self.attrs = {}
        for r, (key, text) in enumerate(O.ATTRIBUTES):
            w = SliderSpin(O.ATTR_MAX, FIELDS[key].max_value)
            lab = label(text)
            self.attrs[key] = w
            g.addWidget(lab, r, 0)
            g.addWidget(w, r, 1)
            w.valueChanged.connect(lambda v, k=key: self._set(k, v))
        g.addWidget(label("The game never raises an attribute past 99.", "hint", True), 6, 0, 1, 2)
        g.setColumnStretch(1, 1)
        grid.addWidget(box, 0, 1)

        # hits, food, coin -------------------------------------------------------------------
        box, g = card("Hits, food and coin")
        self.spins = {}
        for r, key in enumerate(("hits", "food", "coin")):
            s = SpinBox(0, O.STAT_MAX)
            s.setToolTip(FIELDS[key].tip)
            s.setMinimumWidth(96)
            self.spins[key] = s
            lab = label(FIELDS[key].label)
            lab.setToolTip(FIELDS[key].tip)
            g.addWidget(lab, r, 0)
            g.addWidget(s, r, 1, Qt.AlignmentFlag.AlignLeft)
        self.coin_hint = label("", "hint")
        g.addWidget(self.coin_hint, 2, 2)
        self.food_hint = label("", "hint")
        g.addWidget(self.food_hint, 1, 2)
        bar = QtWidgets.QHBoxLayout()
        fill = button("Fill up", tip="Hits, food and coin to 9999, the most the game keeps.")
        fill.clicked.connect(self.fill_up)
        bar.addWidget(fill)
        bar.addStretch(1)
        g.addLayout(bar, 3, 0, 1, 3)
        g.setColumnStretch(2, 1)
        grid.addWidget(box, 1, 0)

        # experience -------------------------------------------------------------------------
        box, g = card("Experience")
        self.exp = SpinBox(0, O.STAT_MAX)
        self.exp.setMinimumWidth(96)
        self.exp.setToolTip(FIELDS["exp"].tip)
        self.level = SpinBox(1, O.MAX_LEVEL)
        self.level.setToolTip("Level is worked out from experience (1000 a level); setting it "
                              "sets the experience to the start of that level.")
        self.exp_hint = label("", "hint", True)
        g.addWidget(label("Experience"), 0, 0)
        g.addWidget(self.exp, 0, 1, Qt.AlignmentFlag.AlignLeft)
        g.addWidget(label("Level"), 1, 0)
        g.addWidget(self.level, 1, 1, Qt.AlignmentFlag.AlignLeft)
        g.addWidget(self.exp_hint, 2, 0, 1, 2)
        g.setColumnStretch(1, 1)
        g.setRowStretch(3, 1)
        grid.addWidget(box, 1, 1)

        # where -------------------------------------------------------------------------------
        box, g = card("Whereabouts")
        self.where = label()
        self.riding = label()
        for r, (text, w) in enumerate((("Where", self.where), ("Riding", self.riding))):
            g.addWidget(label(text), r, 0)
            g.addWidget(w, r, 1)
        g.addWidget(label("Move the character, change vehicles and clear monsters on the Map tab.",
                          "hint", True), 2, 0, 1, 2)
        g.setColumnStretch(1, 1)
        g.setRowStretch(3, 1)
        grid.addWidget(box, 2, 0)

        # moves and shops ------------------------------------------------------------------------
        box, g = card("Moves and shops")
        self.moves = SpinBox(0, FIELDS["steps"].max_value)
        self.moves.setMinimumWidth(120)
        self.moves.setToolTip(MOVES_TIP)
        moves_label = label("Moves")
        moves_label.setToolTip(MOVES_TIP)
        self.unlock = button("Unlock all shop items",
                             tip=f"Set moves to {O.SHOP_MOVES + 1:,}, the fewest at which the shops sell "
                                 "everything they stock.")
        self.unlock.clicked.connect(self.unlock_shops)
        self.shop_hint = label("", "hint", True)
        g.addWidget(moves_label, 0, 0)
        g.addWidget(self.moves, 0, 1, Qt.AlignmentFlag.AlignLeft)
        g.addWidget(self.unlock, 0, 2, Qt.AlignmentFlag.AlignLeft)
        g.addWidget(self.shop_hint, 1, 0, 1, 3)
        g.setColumnStretch(2, 1)
        g.setRowStretch(2, 1)
        grid.addWidget(box, 2, 1)

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self._scroll(inner))

        # wiring -----------------------------------------------------------------------------
        self.name.editingFinished.connect(self._name_done)
        self.name.textEdited.connect(self._name_live)
        self.race.currentIndexChanged.connect(lambda _: self._set("race", self.race.currentData()))
        self.char_class.currentIndexChanged.connect(lambda _: self._set("class", self.char_class.currentData()))
        self.sex.currentIndexChanged.connect(lambda _: self._set("sex", self.sex.currentData()))
        for key, s in self.spins.items():
            s.valueChanged.connect(lambda v, k=key: self._set(k, v))
        self.exp.valueChanged.connect(lambda v: self._set("exp", v))
        self.level.valueChanged.connect(self._level_changed)
        self.moves.valueChanged.connect(lambda v: self._set("steps", v))

    # -- data in/out ----------------------------------------------------------------------
    def load(self, slot):
        super().load(slot)
        pd = self.pd
        self.name.setText(pd.name)
        self.race.set_data_silently(pd.get("race"))
        self.char_class.set_data_silently(pd.get("class"))
        self.sex.set_data_silently(pd.get("sex"))
        for key, w in self.attrs.items():
            w.set_silently(pd.get(key))
        for key, s in self.spins.items():
            s.set_silently(pd.get(key))
        self.exp.set_silently(pd.get("exp"))
        self.moves.set_silently(pd.get("steps"))
        self._refresh_hints()

    def after_set(self, key):
        self._refresh_hints()

    def _refresh_hints(self):
        pd = self.pd
        gold, silver, copper = O.coin_breakdown(pd.get("coin"))
        self.coin_hint.setText(f"{gold} gold crown{'' if gold == 1 else 's'}, {silver} silver, {copper} copper")
        food = pd.get("food")
        self.food_hint.setText("starving!" if food <= 0 else "")
        exp = pd.get("exp")
        self.level.set_silently(pd.level)
        if pd.level < O.MAX_LEVEL:
            nxt = pd.level * O.EXP_PER_LEVEL
            self.exp_hint.setText(f"Level {pd.level + 1} at {nxt} experience ({nxt - max(exp, 0)} to go).")
        else:
            self.exp_hint.setText("Highest level the game counts.")
        x, y = pd.get("x"), pd.get("y")
        here = self.ctx.gd.describe_square(x, y)
        self.where.setText(f"{pd.where()}{'  -  ' + here if here else ''}")
        t = pd.get("transport")
        self.riding.setText("On foot" if t == 0 else (O.TRANSPORTS[t] if t < len(O.TRANSPORTS) else f"#{t}"))
        moves = pd.get("steps")
        self.shop_hint.setText(O.shops_text(moves))
        self.unlock.setEnabled(moves <= O.SHOP_MOVES)

    def _level_changed(self, level: int):
        if self.slot is None or level == self.pd.level:
            return
        self._set("exp", min((level - 1) * O.EXP_PER_LEVEL, O.STAT_MAX))
        self.exp.set_silently(self.pd.get("exp"))

    def _name_live(self, text: str):
        """Apply the name as it is typed (so Ctrl+S right after typing saves it)."""
        text = text.strip()
        if text and text != self.pd.name:
            try:
                self.pd.name = text
            except ValueError:
                return
            self.changed.emit()

    def _name_done(self):
        text = self.name.text().strip()
        if not text:
            self.name.setText(self.pd.name)
            return
        if text != self.pd.name:
            try:
                self.pd.name = text
            except ValueError as e:
                QtWidgets.QMessageBox.warning(self, "Name", str(e))
                self.name.setText(self.pd.name)
                return
            self.changed.emit()

    # -- actions -----------------------------------------------------------------------------
    def fill_up(self):
        for key in ("hits", "food", "coin"):
            self.pd.set(key, O.STAT_MAX)
        self.load(self.slot)
        self.changed.emit()

    def unlock_shops(self):
        """Raise moves to the fewest at which the shops sell everything (never lower them)."""
        if self.pd.get("steps") <= O.SHOP_MOVES:
            self.moves.setValue(O.SHOP_MOVES + 1)
