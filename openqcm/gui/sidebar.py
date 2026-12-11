"""Left sidebar: device connection, live readouts, recording, view controls."""

from PyQt5.QtCore import pyqtSignal, Qt, QTimer
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPushButton,
    QFrame, QSizePolicy,
)

from ..serial_comm import list_serial_ports
from .style import (
    COLOR_F1, COLOR_F2, COLOR_DF, format_freq, format_elapsed,
)


class ReadoutCard(QFrame):
    """A labelled numeric readout: coloured dot, title, big mono value, unit."""

    def __init__(self, title, unit, color, big=False, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        # Keep the natural height: never squeezed when space runs short
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(2)

        head = QHBoxLayout()
        head.setSpacing(8)
        dot = QLabel()
        dot.setFixedSize(9, 9)
        dot.setStyleSheet(f"background-color: {color}; border-radius: 4px;")
        head.addWidget(dot, 0, Qt.AlignVCenter)
        self.title = QLabel(title)
        self.title.setObjectName("card_title")
        head.addWidget(self.title)
        head.addStretch()
        self.unit = QLabel(unit)
        self.unit.setObjectName("card_unit")
        head.addWidget(self.unit)
        lay.addLayout(head)

        self.value = QLabel("—")
        self.value.setObjectName("card_value")
        self.value.setProperty("big", "true" if big else "false")
        self.value.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.value)

    def set_value(self, text, dim=False):
        self.value.setText(text)
        if self.value.property("dim") != ("true" if dim else "false"):
            self.value.setProperty("dim", "true" if dim else "false")
            self.value.style().unpolish(self.value)
            self.value.style().polish(self.value)


class Sidebar(QWidget):
    """Sidebar with connection, live readouts, recording and view controls."""

    connect_requested = pyqtSignal(str)
    disconnect_requested = pyqtSignal()
    autoscale_requested = pyqtSignal()
    clear_requested = pyqtSignal()
    save_requested = pyqtSignal()
    stop_save_requested = pyqtSignal()
    raw_toggled = pyqtSignal(bool)
    tare_requested = pyqtSignal()
    tare_reset_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._connected = False
        self._logging = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 4, 16, 16)
        layout.setSpacing(8)

        # --- Device ---
        layout.addWidget(self._section_label("DEVICE"))
        port_row = QHBoxLayout()
        port_row.setSpacing(6)
        self.port_combo = QComboBox()
        self.port_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        port_row.addWidget(self.port_combo, 1)
        self.refresh_btn = QPushButton("↻")
        self.refresh_btn.setObjectName("icon_btn")
        self.refresh_btn.setToolTip("Rescan serial ports")
        self.refresh_btn.clicked.connect(self.refresh_ports)
        port_row.addWidget(self.refresh_btn)
        layout.addLayout(port_row)

        self.connect_btn = QPushButton("Connect")
        self.connect_btn.setObjectName("primary")
        self.connect_btn.clicked.connect(self._toggle)
        layout.addWidget(self.connect_btn)

        self.port_hint = QLabel("")
        self.port_hint.setObjectName("muted")
        self.port_hint.setWordWrap(True)
        self.port_hint.hide()
        layout.addWidget(self.port_hint)

        # --- Live readings ---
        layout.addWidget(self._section_label("LIVE READINGS"))
        self.df_card = ReadoutCard("ΔF  QCM1 − QCM2", "Hz", COLOR_DF, big=True)
        self.f1_card = ReadoutCard("QCM1  sensor", "Hz", COLOR_F1)
        self.f2_card = ReadoutCard("QCM2  reference", "Hz", COLOR_F2)
        layout.addWidget(self.df_card)

        tare_row = QHBoxLayout()
        tare_row.setSpacing(6)
        self.tare_btn = QPushButton("Tare ΔF")
        self.tare_btn.setObjectName("primary")
        self.tare_btn.setToolTip("Set the current ΔF as zero (Ctrl+T)")
        self.tare_btn.setShortcut("Ctrl+T")
        self.tare_btn.setEnabled(False)
        self.tare_btn.clicked.connect(self.tare_requested.emit)
        tare_row.addWidget(self.tare_btn, 2)
        self.tare_reset_btn = QPushButton("Reset")
        self.tare_reset_btn.setToolTip("Remove the tare and show absolute ΔF")
        self.tare_reset_btn.setEnabled(False)
        self.tare_reset_btn.clicked.connect(self.tare_reset_requested.emit)
        tare_row.addWidget(self.tare_reset_btn, 1)
        layout.addLayout(tare_row)
        self.tare_info = QLabel("No tare: absolute ΔF")
        self.tare_info.setObjectName("card_note")
        layout.addWidget(self.tare_info)

        layout.addWidget(self.f1_card)
        layout.addWidget(self.f2_card)
        note = QLabel("Moving average of the last 10 samples")
        note.setObjectName("card_note")
        layout.addWidget(note)

        # --- Recording ---
        layout.addWidget(self._section_label("RECORDING"))
        self.save_btn = QPushButton("●  Record to CSV")
        self.save_btn.setObjectName("record")
        self.save_btn.setEnabled(False)
        self.save_btn.setToolTip("Connect to a device to start recording")
        self.save_btn.clicked.connect(self._toggle_save)
        layout.addWidget(self.save_btn)
        self.rec_info = QLabel("Not recording")
        self.rec_info.setObjectName("muted")
        self.rec_info.setWordWrap(True)
        layout.addWidget(self.rec_info)

        # --- View ---
        layout.addWidget(self._section_label("VIEW"))
        view_row = QHBoxLayout()
        view_row.setSpacing(6)
        self.autoscale_btn = QPushButton("Autoscale")
        self.autoscale_btn.clicked.connect(self.autoscale_requested.emit)
        view_row.addWidget(self.autoscale_btn)
        self.raw_btn = QPushButton("Raw")
        self.raw_btn.setObjectName("toggle")
        self.raw_btn.setCheckable(True)
        self.raw_btn.setToolTip("Show raw samples behind the averaged curve")
        self.raw_btn.toggled.connect(self.raw_toggled.emit)
        view_row.addWidget(self.raw_btn)
        self.clear_btn = QPushButton("Clear")
        self.clear_btn.setToolTip("Clear plots (does not affect a running recording)")
        self.clear_btn.clicked.connect(self.clear_requested.emit)
        view_row.addWidget(self.clear_btn)
        layout.addLayout(view_row)

        layout.addStretch()

        self.refresh_ports()

        # Rescan ports while disconnected, so a TWIN plugged in later appears
        self._port_timer = QTimer(self)
        self._port_timer.timeout.connect(self._auto_refresh)
        self._port_timer.start(2000)

    # --- Public API ---

    def refresh_ports(self):
        current = self.port_combo.currentData()
        ports = list_serial_ports()
        self.port_combo.blockSignals(True)
        self.port_combo.clear()
        for device, label, is_twin in ports:
            self.port_combo.addItem(label, device)
        idx = self.port_combo.findData(current) if current else -1
        if idx < 0 and ports:
            idx = 0  # TWIN boards are sorted first
        if idx >= 0:
            self.port_combo.setCurrentIndex(idx)
        self.port_combo.blockSignals(False)

        if not ports:
            hint = "No device found. Plug in the TWIN via USB."
        elif not any(p[2] for p in ports):
            hint = "No TWIN detected. Choose a port manually."
        else:
            hint = ""
        self.port_hint.setText(hint)
        self.port_hint.setVisible(bool(hint))
        if ports:
            self.port_combo.setToolTip(self.port_combo.currentData() or "")
        self.connect_btn.setEnabled(bool(ports) or self._connected)

    def set_connected(self, connected):
        self._connected = connected
        self.connect_btn.setText("Disconnect" if connected else "Connect")
        self.connect_btn.setProperty("connected", "true" if connected else "false")
        self._repolish(self.connect_btn)
        self.port_combo.setEnabled(not connected)
        self.refresh_btn.setEnabled(not connected)
        self.save_btn.setEnabled(connected or self._logging)
        self.save_btn.setToolTip("" if connected else "Connect to a device to start recording")
        if not connected:
            self.refresh_ports()

    def set_logging(self, active, filename=""):
        self._logging = active
        self.save_btn.setText("■  Stop recording" if active else "●  Record to CSV")
        self.save_btn.setProperty("recording", "true" if active else "false")
        self._repolish(self.save_btn)
        self.save_btn.setEnabled(active or self._connected)
        if not active:
            self.rec_info.setText(f"Saved {filename}" if filename else "Not recording")

    def update_recording(self, filename, elapsed_s, rows):
        self.rec_info.setText(
            f"{filename}\n{format_elapsed(elapsed_s)}  ·  {rows} samples"
        )

    def update_measurements(self, freq1, freq2, diff):
        self.f1_card.set_value(format_freq(freq1))
        self.f2_card.set_value(format_freq(freq2))
        self.df_card.set_value(format_freq(diff, 2))

    def set_tare(self, tare):
        """tare: None (absolute ΔF) or the ΔF value used as zero, in Hz."""
        if tare is None:
            self.df_card.title.setText("ΔF  QCM1 − QCM2")
            self.tare_info.setText("No tare: absolute ΔF")
            self.tare_reset_btn.setEnabled(False)
        else:
            self.df_card.title.setText("ΔF  tared")
            self.tare_info.setText(f"Tare {format_freq(tare, 2)} Hz  (zero set)")
            self.tare_reset_btn.setEnabled(True)

    def set_tare_available(self, available):
        self.tare_btn.setEnabled(available)

    def clear_measurements(self):
        for card in (self.df_card, self.f1_card, self.f2_card):
            card.set_value("—")

    # --- Helpers ---

    def _auto_refresh(self):
        if self._connected or self.port_combo.view().isVisible():
            return
        known = [self.port_combo.itemData(i) for i in range(self.port_combo.count())]
        if known != [p[0] for p in list_serial_ports()]:
            self.refresh_ports()

    def _toggle_save(self):
        if self._logging:
            self.stop_save_requested.emit()
        else:
            self.save_requested.emit()

    def _toggle(self):
        if self._connected:
            self.disconnect_requested.emit()
        else:
            port = self.port_combo.currentData()
            if port:
                self.connect_requested.emit(port)

    @staticmethod
    def _repolish(widget):
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    @staticmethod
    def _section_label(text):
        lbl = QLabel(text)
        lbl.setObjectName("section_label")
        return lbl
