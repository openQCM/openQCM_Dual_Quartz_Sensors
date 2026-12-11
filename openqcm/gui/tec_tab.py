"""Temperature tab: Board (electronics) and Peltier (TEC) sub-tabs.

Board:   MCP9808 on the TWIN electronics board — not the crystal or sample.
Peltier: thermistor read by the MTD415T, with optional regulation.

The MTD415T always measures the thermistor temperature, so the tab works as
a plain thermometer with regulation OFF, and as a temperature controller
with regulation ON.
"""

import pyqtgraph as pg
from PyQt5.QtCore import pyqtSignal, QLocale, Qt
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
    QDoubleSpinBox, QFrame, QTabWidget,
)

from ..data_model import Series
from ..config import TEC_TEMP_MIN, TEC_TEMP_MAX, TEC_TEMP_DEFAULT, TEC_TEMP_DECIMALS
from .qcm_tab import plot_frame
from .sidebar import ReadoutCard
from .style import (
    PEN_TEC, PEN_ONBOARD, COLOR_TEC, COLOR_ONBOARD, ACCENT, TEXT_DIM, GOOD, WARN,
    BAD, configure_plot_widget,
)

# MTD415T error register (datasheet §6.3)
TEC_ERRORS = {
    1: "internal over-temperature",
    2: "thermal latch-up",
    3: "cycling time too small",
    4: "no sensor (thermistor) detected",
    5: "no TEC detected (open circuit)",
    6: "TEC polarity reversed",
    13: "value out of range",
    14: "invalid command",
}

PEN_SETPOINT = pg.mkPen(color=ACCENT, width=1, style=Qt.DashLine)
PEN_CURRENT = pg.mkPen(color="#c792ea", width=1)

# A TEC that stops answering for this long is treated as removed
TEC_TIMEOUT_S = 5.0


class PeltierTab(QWidget):
    """Temperature readout, regulation control, temperature and current plots."""

    set_temperature = pyqtSignal(float)
    tec_enable_requested = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._t_tec, self._tec = Series(), Series()
        self._t_cur, self._cur = Series(), Series()
        self._t_sp, self._sp = Series(), Series()

        self._present = False
        self._last_seen = None
        self._enabled = False
        self._setpoint = None
        self._status_pin = 0
        self._errors = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(10)

        # --- Readouts ---
        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.temp_card = ReadoutCard("Temperature", "°C", COLOR_TEC, big=True)
        self.sp_card = ReadoutCard("Setpoint", "°C", ACCENT)
        self.cur_card = ReadoutCard("Peltier current", "mA", "#c792ea")
        self.status_card = ReadoutCard("Status", "", TEXT_DIM)
        cards.addWidget(self.temp_card, 3)
        cards.addWidget(self.sp_card, 2)
        cards.addWidget(self.cur_card, 2)
        cards.addWidget(self.status_card, 3)
        layout.addLayout(cards)

        # --- Plots ---
        self.graph = pg.PlotWidget()
        configure_plot_widget(self.graph, left_label="Temperature  (°C)",
                              show_time_label=False)
        self.sp_curve = self.graph.plot(pen=PEN_SETPOINT)
        self.tec_curve = self.graph.plot(pen=PEN_TEC, antialias=True)
        layout.addWidget(plot_frame(self.graph), stretch=5)

        self.cur_graph = pg.PlotWidget()
        configure_plot_widget(self.cur_graph, left_label="Current  (mA)")
        self.cur_graph.setXLink(self.graph)
        self.cur_curve = self.cur_graph.plot(pen=PEN_CURRENT, antialias=True)
        self.cur_graph.addLine(y=0, pen=pg.mkPen(color=TEXT_DIM, width=1, style=Qt.DotLine))
        layout.addWidget(plot_frame(self.cur_graph), stretch=2)

        # --- Controls ---
        ctrl = QFrame()
        ctrl.setObjectName("card")
        grid = QGridLayout(ctrl)
        grid.setContentsMargins(14, 10, 14, 10)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)

        title = QLabel("Peltier control")
        title.setObjectName("card_title")
        grid.addWidget(title, 0, 0)

        self.toggle = QPushButton("Regulation OFF")
        self.toggle.setObjectName("toggle")
        self.toggle.setCheckable(True)
        self.toggle.setMinimumWidth(170)
        self.toggle.clicked.connect(self._on_toggle)
        grid.addWidget(self.toggle, 1, 0)

        sp_label = QLabel("Setpoint")
        sp_label.setObjectName("card_title")
        grid.addWidget(sp_label, 1, 1, Qt.AlignRight | Qt.AlignVCenter)
        self.temp_spin = QDoubleSpinBox()
        self.temp_spin.setLocale(QLocale.c())  # always "25.000", never "25,000"
        self.temp_spin.setRange(TEC_TEMP_MIN, TEC_TEMP_MAX)
        self.temp_spin.setDecimals(TEC_TEMP_DECIMALS)
        self.temp_spin.setSingleStep(0.1)
        self.temp_spin.setValue(TEC_TEMP_DEFAULT)
        self.temp_spin.setSuffix(" °C")
        self.temp_spin.setMinimumWidth(130)
        grid.addWidget(self.temp_spin, 1, 2)
        self.set_btn = QPushButton("Apply")
        self.set_btn.clicked.connect(lambda: self.set_temperature.emit(self.temp_spin.value()))
        grid.addWidget(self.set_btn, 1, 3)

        grid.setColumnStretch(4, 1)

        self.note = QLabel("")
        self.note.setObjectName("card_note")
        self.note.setWordWrap(True)
        grid.addWidget(self.note, 2, 0, 1, 7)
        layout.addWidget(ctrl)

        self._refresh()

    # ------------------------------------------------------------ Data in

    def update_temperature(self, t, temp):
        self._present = True
        self._last_seen = t
        self._t_tec.append(t)
        self._tec.append(temp)
        self.tec_curve.setData(self._t_tec.data, self._tec.data)
        self.temp_card.set_value(f"{temp:.3f}")
        if self._enabled and self._setpoint is not None:
            self._t_sp.append(t)
            self._sp.append(self._setpoint)
            self.sp_curve.setData(self._t_sp.data, self._sp.data)
        self._refresh()

    def update_current(self, t, ma):
        self._t_cur.append(t)
        self._cur.append(ma)
        self.cur_curve.setData(self._t_cur.data, self._cur.data)
        mode = "heating" if ma < -5 else ("cooling" if ma > 5 else "idle")
        self.cur_card.set_value(f"{ma:+d}".replace("-", "\u2212") if self._present else "—")
        self.cur_card.unit.setText(f"mA · {mode}" if self._present else "mA")

    def set_status_pin(self, value):
        self._status_pin = value
        self._refresh()

    def set_errors(self, bits):
        self._errors = bits
        self._refresh()

    def set_setpoint(self, temp_c):
        self._setpoint = temp_c
        self.sp_card.set_value(f"{temp_c:.3f}")
        if not self.temp_spin.hasFocus():
            self.temp_spin.setValue(temp_c)

    def set_tec_enabled(self, enabled):
        """Reflect the firmware's regulation state (from '#TEC ON/OFF')."""
        self._enabled = enabled
        self.toggle.setChecked(enabled)
        self.toggle.setText("Regulation ON" if enabled else "Regulation OFF")
        if not enabled:
            self._t_sp.clear()
            self._sp.clear()
            self.sp_curve.setData([], [])
        self._refresh()

    def _on_toggle(self):
        want = self.toggle.isChecked()
        # Revert until the firmware confirms with "#TEC ON/OFF"
        self.toggle.setChecked(not want)
        self.tec_enable_requested.emit(want)

    def check_timeout(self, now):
        """Mark the TEC as absent if it stopped answering."""
        if self._present and self._last_seen is not None and now - self._last_seen > TEC_TIMEOUT_S:
            self._present = False
            self._refresh()

    def reset_device_state(self):
        """Called on disconnect."""
        self._present = False
        self._last_seen = None
        self._errors = 0
        self._status_pin = 0
        self._setpoint = None
        self.sp_card.set_value("—")
        self.cur_card.set_value("—")
        self.set_tec_enabled(False)

    # ------------------------------------------------------------ View

    def _active_errors(self):
        msgs = []
        for bit, text in TEC_ERRORS.items():
            if self._errors & (1 << bit):
                msgs.append(text)
        return msgs

    def _refresh(self):
        for w in (self.toggle, self.temp_spin, self.set_btn):
            w.setEnabled(self._present)

        if not self._present:
            self.temp_card.set_value("not detected", dim=True)
            status, color = "Not detected", TEXT_DIM
            note = ("No Peltier module is answering. Fit the MTD415T module and the "
                    "thermistor (TEMP terminal) to measure and control temperature.")
        else:
            errors = self._active_errors()
            if errors:
                status, color = "Error", BAD
                note = "MTD415T reports: " + "; ".join(errors) + "."
            elif not self._enabled:
                status, color = "Measuring only", ACCENT
                note = ("Regulation is OFF: the thermistor temperature is measured, "
                        "no current flows in the Peltier element.")
            elif self._status_pin:
                status, color = "Stable", GOOD
                note = "Temperature is inside the control window."
            else:
                status, color = "Settling", WARN
                note = "Regulating towards the setpoint."
        self.status_card.set_value(status)
        self.status_card.value.setStyleSheet(f"color: {color};")
        self.note.setText(note)

    def set_xlink(self, source_graph):
        self.graph.setXLink(source_graph)

    def autoscale(self):
        self.graph.enableAutoRange(axis="y")
        self.cur_graph.enableAutoRange(axis="y")

    def clear(self):
        for lst in (self._t_tec, self._tec, self._t_cur, self._cur,
                    self._t_sp, self._sp):
            lst.clear()
        for c in (self.tec_curve, self.cur_curve, self.sp_curve):
            c.setData([], [])


class BoardTab(QWidget):
    """Temperature of the electronics board (MCP9808 next to the Teensy)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._t, self._v = Series(), Series()
        self._vmin = self._vmax = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(10)

        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.now_card = ReadoutCard("Board temperature", "°C", COLOR_ONBOARD, big=True)
        self.min_card = ReadoutCard("Minimum", "°C", TEXT_DIM)
        self.max_card = ReadoutCard("Maximum", "°C", TEXT_DIM)
        cards.addWidget(self.now_card, 2)
        cards.addWidget(self.min_card, 1)
        cards.addWidget(self.max_card, 1)
        layout.addLayout(cards)

        self.graph = pg.PlotWidget()
        configure_plot_widget(self.graph, left_label="Board temperature  (°C)")
        self.curve = self.graph.plot(pen=PEN_ONBOARD, antialias=True)
        layout.addWidget(plot_frame(self.graph), stretch=1)

        note = QLabel(
            "Measured by the MCP9808 sensor on the TWIN electronics board, next to "
            "the Teensy. It shows the temperature of the electronics (useful to check "
            "self-heating and ventilation), not the temperature of the crystals or "
            "the sample. For that, use a thermistor on the Peltier tab."
        )
        note.setObjectName("card_note")
        note.setWordWrap(True)
        layout.addWidget(note)

    def update_temperature(self, t, temp):
        self._t.append(t)
        self._v.append(temp)
        self.curve.setData(self._t.data, self._v.data)
        self._vmin = temp if self._vmin is None else min(self._vmin, temp)
        self._vmax = temp if self._vmax is None else max(self._vmax, temp)
        self.now_card.set_value(f"{temp:.2f}")
        self.min_card.set_value(f"{self._vmin:.2f}")
        self.max_card.set_value(f"{self._vmax:.2f}")

    def set_xlink(self, source_graph):
        self.graph.setXLink(source_graph)

    def autoscale(self):
        self.graph.enableAutoRange(axis="y")

    def clear(self):
        self._t.clear()
        self._v.clear()
        self._vmin = self._vmax = None
        self.curve.setData([], [])
        for c in (self.now_card, self.min_card, self.max_card):
            c.set_value("—")


class TemperatureTab(QWidget):
    """Container with the secondary tabs: Board first, then Peltier."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        self.sub = QTabWidget()
        self.sub.setObjectName("subtabs")
        self.board = BoardTab()
        self.peltier = PeltierTab()
        self.sub.addTab(self.board, "Board")
        self.sub.addTab(self.peltier, "Peltier (TEC)")
        layout.addWidget(self.sub)

    def set_xlink(self, source_graph):
        self.board.set_xlink(source_graph)
        self.peltier.set_xlink(source_graph)

    def autoscale(self):
        self.board.autoscale()
        self.peltier.autoscale()

    def clear(self):
        self.board.clear()
        self.peltier.clear()
