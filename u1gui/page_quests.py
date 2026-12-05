"""Quests page: the eight kings' quests, landmarks, and the road to the time machine."""

from __future__ import annotations

from u1save import objects as O
from u1save.player import FIELDS, NO_LANDMARK

from .page_character import Page
from .qt import QtWidgets, Qt
from .widgets import Combo, SpinBox, button, card, label, set_role

STATE_TIPS = ("Not given: the king has not asked yet, or has already given his reward.\n"
              "Offer him service to get the quest (again).\n"
              "On the quest: the task is not done yet.\n"
              "Done: the task is done; visit the king again for the reward.")
STRENGTH_TIP = ("The king adds (99 - strength) / 8 points of strength, at least 1 and none at 99.\n"
                "From 107 up he takes strength away instead.")


class QuestsPage(Page):
    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        inner = QtWidgets.QWidget()
        root = QtWidgets.QVBoxLayout(inner)
        root.setContentsMargins(16, 12, 16, 16)
        root.setSpacing(12)

        # kings -------------------------------------------------------------------------
        box, g = card("Quests of the eight kings")
        g.setHorizontalSpacing(16)
        for col, text in enumerate(("King", "Task", "State", "Reward")):
            g.addWidget(label(text, "dim"), 0, col)
        self.states = {}
        self.rewards = {}
        for k in range(1, 9):
            who = label(f"<b>{O.KINGS[k - 1][0].upper() + O.KINGS[k - 1][1:]}</b><br>"
                        f"<span style='font-size:11px'>{O.king_castle(k)}, {O.LANDS[O.king_land(k)]}</span>")
            task = label(O.quest_text(k), wrap=True)
            kind, target = O.QUEST_TARGETS[k]
            if kind == "find":
                x, y = O.PLACE_XY[O.FIRST_LANDMARK + target]
                task.setToolTip(f"{O.LANDMARKS[target]} is at {x}, {y} in the {O.LANDS[O.land_of(x, y)]}.")
            else:
                task.setToolTip(f"Kill a {target} in any dungeon.")
            c = Combo([(text, v) for v, text in O.QUEST_STATES])
            c.setToolTip(STATE_TIPS)
            c.currentIndexChanged.connect(lambda _, k=k: self._state_changed(k))
            gift = O.quest_reward(k)
            reward = label("strength" if gift == "strength" else f"a {gift}")
            reward.setToolTip(STRENGTH_TIP if gift == "strength" else
                              f"The gem of the {O.LANDS[O.king_land(k)]}. The time machine needs all four.")
            g.addWidget(who, k, 0)
            g.addWidget(task, k, 1)
            g.addWidget(c, k, 2)
            g.addWidget(reward, k, 3)
            self.states[k] = c
            self.rewards[k] = reward
        g.setColumnStretch(1, 1)
        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(label("Odd kings want a landmark found and give strength; even kings want a dungeon "
                            "monster slain and give the gem of their land.", "hint", True), 1)
        done = button("Mark every quest done", tip="Each king then gives his reward on the next visit.")
        done.clicked.connect(self.all_done)
        bar.addWidget(done)
        g.addLayout(bar, 9, 0, 1, 4)
        root.addWidget(box)

        row = QtWidgets.QHBoxLayout()
        row.setSpacing(12)

        # landmarks ------------------------------------------------------------------------------
        box, g = card("Landmarks")
        self.landmark = Combo([("None yet", NO_LANDMARK)] + [(n, i) for i, n in enumerate(O.LANDMARKS)])
        self.landmark.setToolTip(FIELDS["landmark"].tip)
        self.landmark.currentIndexChanged.connect(self._landmark_changed)
        g.addWidget(label("Last one visited"), 0, 0)
        g.addWidget(self.landmark, 0, 1)
        self.landmark_hint = label("", "hint", True)
        g.addWidget(self.landmark_hint, 1, 0, 1, 2)
        lines = []
        for i, n in enumerate(O.LANDMARKS):
            gift = O.LANDMARK_REWARDS[i]
            what = "nothing" if gift == "nothing" else (gift if gift.startswith("a ") else f"more {gift.lower()}")
            lines.append(f"<b>{n}</b>: {what}")
        g.addWidget(label("<br>".join(lines), "hint", True), 2, 0, 1, 2)
        g.setColumnStretch(1, 1)
        row.addWidget(box, 1)

        # space --------------------------------------------------------------------------------------
        box, g = card("Space and time")
        self.vessels = SpinBox(0, FIELDS["vessels"].max_value, FIELDS["vessels"].soft_max)
        self.vessels.setToolTip(FIELDS["vessels"].tip)
        self.vessels.valueChanged.connect(lambda v: self._set("vessels", v))
        self.fuel = SpinBox(0, FIELDS["fuel"].max_value)
        self.fuel.setToolTip(FIELDS["fuel"].tip)
        self.fuel.valueChanged.connect(lambda v: self._set("fuel", v))
        self.shields = SpinBox(0, FIELDS["shields"].max_value)
        self.shields.setToolTip(FIELDS["shields"].tip)
        self.shields.valueChanged.connect(lambda v: self._set("shields", v))
        for r, (text, w) in enumerate((("Enemy vessels destroyed", self.vessels), ("Shuttle fuel", self.fuel),
                                       ("Shuttle shields", self.shields))):
            g.addWidget(label(text), r, 0)
            g.addWidget(w, r, 1, Qt.AlignmentFlag.AlignLeft)
        g.addWidget(label("Toward the time machine", "section"), 3, 0, 1, 2)
        self.checks = {}
        for r, key in enumerate(("ace", "level", "gems"), start=4):
            lab = label("")
            self.checks[key] = lab
            g.addWidget(lab, r, 0, 1, 2)
        g.addWidget(label("The game's own hints: destroy at least 20 enemy vessels to become an ace; the "
                          "princess gives an extra gift to an 8th level ace; it requires all four gems to "
                          "launch a time machine.", "hint", True), 7, 0, 1, 2)
        g.setColumnStretch(1, 1)
        row.addWidget(box, 1)
        root.addLayout(row)
        root.addStretch(1)

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self._scroll(inner))

    # -- data in/out ----------------------------------------------------------------------------
    def load(self, slot):
        super().load(slot)
        pd = self.pd
        for k, c in self.states.items():
            v = pd.quest(k)
            if c.findData(v) < 0:
                c.addItem(f"Unknown ({v})", v)
            c.set_data_silently(v)
        lm = pd.get("landmark")
        if self.landmark.findData(lm) < 0:
            self.landmark.addItem(f"Unknown ({lm})", lm)
        self.landmark.set_data_silently(lm)
        self.vessels.set_silently(pd.get("vessels"))
        self.fuel.set_silently(pd.get("fuel"))
        self.shields.set_silently(pd.get("shields"))
        self._refresh()

    def after_set(self, key):
        self._refresh()

    def _refresh(self):
        pd = self.pd
        gain = O.strength_reward(pd.get("str"))
        for k, lab in self.rewards.items():
            if O.quest_reward(k) == "strength":
                lab.setText(f"{gain:+d} strength")
        lm = pd.landmark()
        if lm is None:
            self.landmark_hint.setText("No landmark visited yet.")
        else:
            k = O.quest_for_landmark(lm)
            extra = f" It is the place {O.KINGS[k - 1]} asks for." if k else ""
            self.landmark_hint.setText(f"Visiting it again gives nothing until another landmark is visited.{extra}")

        def mark(key, ok, text):
            self.checks[key].setText(("✓ " if ok else "✗ ") + text)
            set_role(self.checks[key], "ok" if ok else "bad")

        v = pd.get("vessels")
        mark("ace", pd.is_space_ace(), f"Space ace: {v} of {O.ACE_VESSELS} enemy vessels destroyed")
        mark("level", pd.get("exp") >= O.PRINCESS_EXP,
             f"8th level: level {pd.level} ({pd.get('exp')} of {O.PRINCESS_EXP} experience)")
        n = sum(1 for i in range(4) if pd.count("gem", i) > 0)
        mark("gems", n == 4, f"Gems: {n} of 4 colours")

    def _state_changed(self, k):
        v = self.states[k].currentData()
        if self.slot is None or v is None or self.pd.quest(k) == v:
            return
        if v in (O.QUEST_NONE, O.QUEST_ACTIVE, O.QUEST_DONE):
            self.pd.set_quest(k, v)
        else:
            self.pd.set_raw(f"quest_{k}", v)
        self.changed.emit()

    def _landmark_changed(self):
        v = self.landmark.currentData()
        if self.slot is None or v is None or self.pd.get("landmark") == v:
            return
        self.pd.set("landmark", v)
        self._refresh()
        self.changed.emit()

    def all_done(self):
        for k in range(1, 9):
            self.pd.set_quest(k, O.QUEST_DONE)
        self.load(self.slot)
        self.changed.emit()
