"""Inventory page: weapons, armour, spells, gems and owned vehicles, and what is readied."""

from __future__ import annotations

from u1save import objects as O
from u1save.player import ITEM_LISTS, ITEM_TITLES, READY_FIELD

from .page_character import Page
from .qt import QtWidgets, Qt
from .widgets import Combo, SpinBox, button, card, label

ITEM_TIPS = {
    ("spell", i): f"Casting words: {O.SPELL_WORDS[n]}" for i, n in enumerate(O.SPELLS)
}
ITEM_TIPS.update({("transport", i): f"Vehicles owned. {O.TRANSPORT_NOTES[i]}"
                  for i in range(1, len(O.TRANSPORTS))})


def _gem_tip(gem: int) -> str:
    k = O.gem_king(gem)
    king = O.KINGS[k - 1]
    return f"{king[0].upper()}{king[1:]} gives one for slaying a {O.QUEST_TARGETS[k][1]}."


def _shop_tip(kind: str, i: int) -> str:
    """When the town shops sell this item, where that depends on the moves."""
    late = f"Shops sell it only after {O.SHOP_MOVES:,} moves (see the Character tab)."
    if kind == "weapon":
        start = O.weapon_on_sale_from(i)
        if start is None:
            return "Never sold in shops."
        if start > O.SHOP_MOVES:
            return late
        return f"Shops sell it from {start:,} moves (see the Character tab)." if start else ""
    if (kind == "armour" and i in O.LATE_ARMOUR) or (kind == "transport" and i in O.LATE_TRANSPORTS):
        return late
    return ""


ITEM_TIPS.update({("gem", i): _gem_tip(i) for i in range(len(O.GEMS))})
for _kind in ("weapon", "armour", "transport"):
    for _i in range(1, len(ITEM_LISTS[_kind][1])):
        _tip = _shop_tip(_kind, _i)
        if _tip:
            ITEM_TIPS[(_kind, _i)] = f"{ITEM_TIPS.get((_kind, _i), '')} {_tip}".strip()
FIRST = {"weapon": 1, "armour": 1, "spell": 1, "transport": 1, "gem": 0}
KIND_HINT = {
    "weapon": "",
    "armour": "",
    "spell": "Each count is a number of casts. Prayer is always known.",
    "transport": "How many of each the character owns. To ride one, use the Map tab.",
    "gem": "The time machine needs all four gems to launch.",
}


class InventoryPage(Page):
    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        inner = QtWidgets.QWidget()
        root = QtWidgets.QVBoxLayout(inner)
        root.setContentsMargins(16, 12, 16, 16)
        root.setSpacing(12)

        # readied things -----------------------------------------------------------------
        box, g = card("Ready")
        self.ready = {}
        for col, (kind, text) in enumerate((("weapon", "Weapon"), ("armour", "Armour"), ("spell", "Spell"))):
            c = Combo()
            c.setMinimumWidth(170)
            c.currentIndexChanged.connect(lambda _, k=kind: self._ready_changed(k))
            g.addWidget(label(text), 0, col * 2)
            g.addWidget(c, 0, col * 2 + 1)
            self.ready[kind] = c
        g.setColumnStretch(6, 1)
        g.addWidget(label("Only what the character has can be readied. Hands, skin and prayer "
                          "are always there.", "hint", True), 1, 0, 1, 7)
        root.addWidget(box)

        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(label("'Give all' raises every count to at least"))
        self.amount = SpinBox(1, O.ITEM_MAX)
        self.amount.setValue(1)
        self.amount.setMinimumWidth(64)
        bar.addWidget(self.amount)
        bar.addStretch(1)
        root.addLayout(bar)

        # the lists --------------------------------------------------------------------------
        cols = QtWidgets.QHBoxLayout()
        cols.setSpacing(12)
        self.spins: dict[tuple, SpinBox] = {}
        self.counts: dict[str, QtWidgets.QLabel] = {}
        layout_plan = [["weapon"], ["armour", "gem"], ["spell", "transport"]]
        for kinds in layout_plan:
            col = QtWidgets.QVBoxLayout()
            col.setSpacing(12)
            for kind in kinds:
                col.addWidget(self._item_card(kind))
            col.addStretch(1)
            cols.addLayout(col, 1)
        root.addLayout(cols)
        root.addStretch(1)

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self._scroll(inner))

    def _item_card(self, kind: str) -> QtWidgets.QGroupBox:
        names = ITEM_LISTS[kind][1]
        box, g = card(ITEM_TITLES[kind])
        row = 0
        for i in range(FIRST[kind], len(names)):
            s = SpinBox(0, O.ITEM_MAX)
            s.setMinimumWidth(64)
            tip = ITEM_TIPS.get((kind, i), "")
            lab = label(names[i])
            if tip:
                s.setToolTip(tip)
                lab.setToolTip(tip)
            s.valueChanged.connect(lambda v, k=kind, i=i: self._count_changed(k, i, v))
            g.addWidget(lab, row, 0)
            g.addWidget(s, row, 1, Qt.AlignmentFlag.AlignRight)
            self.spins[(kind, i)] = s
            row += 1
        foot = QtWidgets.QHBoxLayout()
        self.counts[kind] = label("", "hint")
        foot.addWidget(self.counts[kind], 1)
        give = button("Give all", flat=True)
        give.clicked.connect(lambda _=False, k=kind: self.give_all(k))
        clear = button("None", flat=True)
        clear.clicked.connect(lambda _=False, k=kind: self.clear(k))
        foot.addWidget(give)
        foot.addWidget(clear)
        g.addLayout(foot, row, 0, 1, 2)
        if KIND_HINT.get(kind):
            g.addWidget(label(KIND_HINT[kind], "hint", True), row + 1, 0, 1, 2)
        g.setColumnStretch(0, 1)
        return box

    # -- data in/out ----------------------------------------------------------------------------
    def load(self, slot):
        super().load(slot)
        for (kind, i), s in self.spins.items():
            s.set_silently(self.pd.count(kind, i))
        self._refresh()

    def _refresh(self):
        pd = self.pd
        for kind, c in self.ready.items():
            names = ITEM_LISTS[kind][1]
            current = pd.get(READY_FIELD[kind])
            items = [(names[0], 0)] + [(names[i], i) for i in pd.owned(kind)]
            if current and current not in [d for _, d in items]:
                text = names[current] if current < len(names) else f"#{current}"
                items.append((f"{text} (not owned)", current))
            c.set_items(items, current)
        for kind, lab in self.counts.items():
            n = len(pd.owned(kind))
            total = len(ITEM_LISTS[kind][1]) - FIRST[kind]
            lab.setText(f"{n} of {total}")

    def _count_changed(self, kind, i, v):
        if self.slot is None or self.pd.count(kind, i) == v:
            return
        self.pd.set_count(kind, i, v)
        self._refresh()
        self.changed.emit()

    def _ready_changed(self, kind):
        v = self.ready[kind].currentData()
        if self.slot is None or v is None or self.pd.get(READY_FIELD[kind]) == v:
            return
        self.pd.set(READY_FIELD[kind], v)
        self._refresh()
        self.changed.emit()

    # -- actions ------------------------------------------------------------------------------------
    def give_all(self, kind: str):
        amount = self.amount.value()
        for i in range(FIRST[kind], len(ITEM_LISTS[kind][1])):
            if self.pd.count(kind, i) < amount:
                self.pd.set_count(kind, i, amount)
        self.load(self.slot)
        self.changed.emit()

    def clear(self, kind: str):
        for i in range(FIRST[kind], len(ITEM_LISTS[kind][1])):
            self.pd.set_count(kind, i, 0)
        self.load(self.slot)
        self.changed.emit()
