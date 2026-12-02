"""Run step: run the pattern at the GUI or arm it for BLACS, step, stop, go to a point, and the
position history. A plain widget: the window connects the buttons and sets which are enabled.
"""
from __future__ import annotations

from typing import Any, Dict

from PyQt5 import QtCore, QtWidgets

from .widgets import IntBox, NumberBox, Section, label, set_prop

# What the raster does now, in one sentence per state (raster_session.py's state words).
STATE_SENTENCES = {
    "off": "Nothing moves the stage on its own.",
    "local": "Armed and held here: each Step click moves to the next point; Continue runs on by itself.",
    "armed": "BLACS steps the stage: one point each time a shot asks for it. Nothing moves until then.",
    "running": "Running by itself; a Step click moves on at once.",
}


def _button(text: str, tip: str) -> QtWidgets.QPushButton:
    b = QtWidgets.QPushButton(text)
    b.setToolTip(tip)
    b.setProperty("tip", tip)       # the tooltip to restore when the button is enabled again
    return b


class RunStep(QtWidgets.QWidget):
    options_changed = QtCore.pyqtSignal()
    mode_picked = QtCore.pyqtSignal(bool)    # the operator picked a How to run choice: True = by itself

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(16)

        # --- the raster ---
        r = Section("Raster")
        g = r.body
        self.sentence = label(STATE_SENTENCES["off"])
        self.sentence.setWordWrap(True)
        g.addWidget(self.sentence, 0, 0, 1, 2)
        self.start_btn = _button("Start", "")
        self.arm_blacs_btn = _button("Arm for BLACS", "Arm the pattern; BLACS steps it, one point each "
                                                      "time a shot asks for it. Nothing moves until then.")
        self.step_btn = _button("Step", "Move to the next point of the armed path. In a run by itself: "
                                        "at once, and the next timed move comes one period after it.")
        self.stop_btn = _button("Stop", "End the raster, BLACS's too; queued points are dropped. A move "
                                         "already under way finishes. Esc stops the GUI's own run only.")
        self.hand_btn = _button("Hand to BLACS", "BLACS steps the armed path from the point it is at.")
        self.take_back_btn = _button("Take back", "The GUI takes the armed path from BLACS, at the point it is at. How to run says what comes next: Move on Step click waits for Step; By itself moves on at once, every period.")
        self.pause_btn = _button("Pause", "Hold the continuous run here, at the point it is at: How to "
                                          "run goes to Move on Step click. A move already under way finishes.")
        self.continue_btn = _button("Continue", "Run on by itself from the point the stage is at (or the one "
                                                "Go to selected point went to), every period: How to run goes "
                                                "to Move by itself.")
        self.rearm_btn = _button("Re-arm with edited pattern",
                                 "Replace the armed path with the pattern on the image, from its first "
                                 "point. It stays as it is: held here, running, or with BLACS.")
        # Grouped by who steps the raster: this GUI on the left, BLACS on the right; Stop ends either.
        grid = QtWidgets.QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)
        self.buttons = (self.start_btn, self.arm_blacs_btn, self.step_btn, self.stop_btn,
                        self.hand_btn, self.take_back_btn, self.pause_btn, self.continue_btn)
        grid.addWidget(label("At this GUI", role="caption"), 0, 0, 1, 2)
        grid.addWidget(label("With BLACS", role="caption"), 0, 3, 1, 2)
        for b, row, col, span in ((self.start_btn, 1, 0, 1), (self.step_btn, 1, 1, 1),
                                  (self.pause_btn, 2, 0, 1), (self.continue_btn, 2, 1, 1),
                                  (self.arm_blacs_btn, 1, 3, 2), (self.hand_btn, 2, 3, 1),
                                  (self.take_back_btn, 2, 4, 1), (self.stop_btn, 3, 0, 5)):
            grid.addWidget(b, row, col, 1, span)
        grid.addWidget(self.rearm_btn, 4, 0, 1, 5)
        grid.setColumnMinimumWidth(2, 8)           # a gap between the two groups
        for c in (0, 1, 3, 4):
            grid.setColumnStretch(c, 1)
        g.addLayout(grid, 1, 0, 1, 2)
        # Tab keeps the order of before the grouping: Start, Arm for BLACS, Step, Stop, Hand to
        # BLACS, Take back, Pause, Continue, Re-arm.
        tab = (self.start_btn, self.arm_blacs_btn, self.step_btn, self.stop_btn, self.hand_btn,
               self.take_back_btn, self.pause_btn, self.continue_btn, self.rearm_btn)
        for a, b in zip(tab, tab[1:]):
            QtWidgets.QWidget.setTabOrder(a, b)
        lay.addWidget(r)               # added first: Tab reaches the raster buttons first

        # --- how to run ---
        h = Section("How to run")
        g = h.body
        self.by_click = QtWidgets.QRadioButton("Move on Step click")
        self.by_click.setToolTip("The raster moves one point per Step click and waits in between. "
                                 "Picked while the raster runs by itself: it stops after the move under "
                                 "way and waits for clicks.")
        self.continuous = QtWidgets.QRadioButton("By itself, every")
        self.continuous.setToolTip("The raster moves to the next point every period by itself; a Step "
                                   "click still moves it at once. Picked while the raster is held here: "
                                   "it runs on from the point it is at. While BLACS has the raster this "
                                   "moves nothing; it applies after Take back.")
        self.mode = QtWidgets.QButtonGroup(self)
        self.mode.addButton(self.by_click)
        self.mode.addButton(self.continuous)
        self.by_click.setChecked(True)
        self.delay = NumberBox(decimals=3, minimum=0.0, maximum=60.0, unit="s", step=0.05)
        self.delay.setToolTip("Period [s]: from the start of one point's move to the start of the next. "
                              "A move that takes longer starts the next point as soon as it ends. "
                              "0: the next point as soon as a move ends.")
        self.pingpong = QtWidgets.QCheckBox("Ping-pong: forwards, then back")
        self.pingpong.setToolTip("Run the pattern forwards, then backwards, so the stage retraces its "
                                 "path instead of jumping back to the start (the stages have backlash). "
                                 "An N-point pattern becomes a 2N-step path.")
        g.addWidget(self.by_click, 0, 0)
        g.addWidget(self.continuous, 0, 1, QtCore.Qt.AlignRight)
        g.addWidget(self.delay, 0, 2)
        g.addWidget(self.pingpong, 1, 0, 1, 3)
        g.setColumnStretch(2, 1)
        lay.insertWidget(0, h)         # shown first: it sets what Start / Arm here does

        # --- go to a point ---
        p = Section("Go to a point")
        g = p.body
        self.point_box = IntBox(-1, -1)          # -1: none picked, shown as "—"
        self.point_box.setSpecialValueText("—")
        self.point_box.setToolTip("Pick a point of the armed path by number (nothing moves): the same "
                                  "number as point_index in the shot file (the first point is 0).")
        self.point_of = label("of —", tone="label")
        self.goto_btn = _button("Go to selected point", "Move to the picked point; the next step "
                                "continues after it. Takes the raster back from BLACS.")
        g.addWidget(label("Point"), 0, 0)
        g.addWidget(self.point_box, 0, 1)
        g.addWidget(self.point_of, 0, 2)
        g.addWidget(self.goto_btn, 0, 3)
        g.setColumnStretch(1, 1)
        g.addWidget(label("Click the image to pick the nearest point.", role="small"), 1, 0, 1, 4)
        lay.addWidget(p)

        # --- position history ---
        ph = Section("Position history")
        g = ph.body
        self.record = QtWidgets.QCheckBox("Record to a file")
        self.record.setToolTip("Write each new stage position (mm and px) to a CSV file while on.")
        self.record_file = label("", role="small")
        self.trail = IntBox(0, 10000, "positions", 10)
        self.trail.setToolTip("Show where the spot has been: the last N positions as dots (0: none).")
        g.addWidget(self.record, 0, 0)
        g.addWidget(label("Trail on image"), 0, 2)
        g.addWidget(self.trail, 0, 3)
        g.addWidget(self.record_file, 1, 0, 1, 4)
        g.setColumnStretch(1, 1)
        lay.addWidget(ph)
        self.show_record_file("")
        lay.addStretch(1)

        self.pingpong.setChecked(True)
        self.trail.setValue(20)
        self.continuous.toggled.connect(self._show_mode)     # toggles on every change of choice
        for sig in (self.continuous.toggled, self.pingpong.toggled, self.delay.valueChanged):
            sig.connect(lambda *_: self.options_changed.emit())
        self.mode.buttonClicked.connect(lambda b: self.mode_picked.emit(b is self.continuous))
        self._show_mode()

    def is_continuous(self) -> bool:
        """How to run is "by itself, every period"."""
        return self.continuous.isChecked()

    def set_continuous(self, on: bool) -> None:
        """Show a How to run choice without telling anyone (the raster already does it)."""
        for b in (self.by_click, self.continuous):
            b.blockSignals(True)
        (self.continuous if on else self.by_click).setChecked(True)
        for b in (self.by_click, self.continuous):
            b.blockSignals(False)
        self._show_mode()

    def _show_mode(self, *_):
        on = self.continuous.isChecked()
        self.delay.setEnabled(on)
        tip = ("Start a continuous run: the stage goes through the points by itself." if on else
               "Arm the pattern to step it here with Step. Nothing moves until you step.")
        self.start_btn.setText("Start" if on else "Arm here")
        self.start_btn.setProperty("tip", tip)
        self.start_btn.setToolTip(tip)

    # ---------------- program -> view ----------------
    def show_state(self, state: str, *, path_len: int, selected: int, dropped: int) -> None:
        sentence = STATE_SENTENCES.get(state, state)
        if dropped:
            sentence += f" {dropped} pattern points were outside the stage travel and left out."
        self.sentence.setText(sentence)
        box, want = self.point_box, (path_len - 1, selected if selected >= 0 else -1)
        # Redrawn only when the path or the pick changed, never while the operator types in it
        # (a redraw on every BLACS shot wiped a half-typed number).
        if not box.hasFocus() and (box.maximum(), box.committed()) != want:
            box.blockSignals(True)                 # a shorter path must not pick a point by clamping
            box.setMaximum(want[0])
            box.setValue(want[1])
            box.blockSignals(False)
        self.point_of.setText(f"of {path_len}" if path_len else "of —")

    def point_typed(self) -> bool:
        """The Point box shows a point number, entered or only typed (typed numbers count)."""
        box = self.point_box
        try:
            return 0 <= int(box.cleanText()) <= box.maximum()
        except ValueError:
            return False

    def show_record_file(self, path: str) -> None:
        self.record_file.setText(path)
        self.record_file.setVisible(bool(path))

    def set_primary(self, button) -> None:
        """Style one button as the main action now (None: no button stands out)."""
        for b in self.buttons + (self.rearm_btn,):
            set_prop(b, "kind", "primary" if b is button else "edited" if b is self.rearm_btn else "")

    # ---------------- saved settings ----------------
    def settings(self) -> Dict[str, Any]:
        return {"continuous": self.continuous.isChecked(), "pingpong": self.pingpong.isChecked(),
                "delay_s": self.delay.value(), "trail": self.trail.value()}

    def trail_len(self) -> int:
        """Positions the trail shows: the number last taken, not one being typed (for redraws)."""
        return self.trail.committed()

    def apply_settings(self, d: Dict[str, Any]) -> None:
        if d.get("continuous") is not None:      # True: by itself, every delay_s (the period)
            self.set_continuous(bool(d["continuous"]))
        if d.get("pingpong") is not None:
            self.pingpong.blockSignals(True)
            self.pingpong.setChecked(bool(d["pingpong"]))
            self.pingpong.blockSignals(False)
        if d.get("delay_s") is not None:
            self.delay.set_quietly(float(d["delay_s"]))
        if d.get("trail") is not None:
            self.trail.setValue(int(d["trail"]))
        self._show_mode()
