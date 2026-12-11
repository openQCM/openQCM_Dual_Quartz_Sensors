"""Main application window: header, sidebar, tabs, status bar."""

import os
from datetime import datetime

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QPixmap
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QLabel,
    QMessageBox, QSplitter, QFileDialog, QScrollArea, QFrame,
)

from .. import __version__
from ..data_export import CSVLogger
from ..data_model import QCMData
from ..serial_comm import SerialCommunicator
from .qcm_tab import QCMTab
from .sidebar import Sidebar
from .style import LOGO_PATH, format_elapsed, format_freq
from .tec_tab import TemperatureTab

APP_NAME = "openQCM TWIN"

# No F line for this long while connected -> warn in the header
STALE_DATA_S = 5.0

# Crystal-swap check: both channels must be real oscillations (not 0 / noise)
# and the reference (QCM2) must stay below the sensor (QCM1) for this many samples.
SWAP_MIN_FREQ_HZ = 1_000_000
SWAP_CONSECUTIVE = 5
SWAP_SETTLED_HZ = 50    # both channels must be this steady over the buffer


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME}  {__version__}")
        self.setMinimumSize(1040, 700)
        self.resize(1320, 840)

        self._serial = None
        self._port = None
        self._qcm = QCMData()
        self._csv_logger = CSVLogger()
        self._rec_start = None
        self._last_f_time = None
        self._swap_count = 0
        self._swap_warned = False
        self._ok_count = 0
        self._swap_box = None
        self._tare = None       # ΔF value used as zero (Hz), None = absolute

        self._build_ui()

        self._tick = QTimer(self)
        self._tick.timeout.connect(self._on_tick)
        self._tick.start(500)

    # ------------------------------------------------------------------ UI

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        outer.addWidget(self._build_header())

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(1)

        self.sidebar = Sidebar()
        self.sidebar.connect_requested.connect(self._connect)
        self.sidebar.disconnect_requested.connect(self._disconnect)
        self.sidebar.autoscale_requested.connect(self._autoscale)
        self.sidebar.clear_requested.connect(self._clear)
        self.sidebar.save_requested.connect(self._start_logging)
        self.sidebar.stop_save_requested.connect(self._stop_logging)
        # In a scroll area: when the window is too short, the sidebar scrolls
        # instead of squeezing the readout cards.
        side_scroll = QScrollArea()
        side_scroll.setObjectName("sidebar_scroll")
        side_scroll.setWidget(self.sidebar)
        side_scroll.setWidgetResizable(True)
        side_scroll.setFrameShape(QFrame.NoFrame)
        side_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        side_scroll.setMinimumWidth(270)
        side_scroll.setMaximumWidth(380)
        splitter.addWidget(side_scroll)

        content = QWidget()
        cl = QVBoxLayout(content)
        cl.setContentsMargins(16, 6, 16, 16)
        self.tabs = QTabWidget()
        # Set the weight on the widget (not only in QSS) so Qt measures the
        # bold text correctly; otherwise macOS clips the first/last letter.
        tab_font = QFont(self.font())
        tab_font.setWeight(QFont.DemiBold)
        self.tabs.tabBar().setFont(tab_font)
        self.tabs.tabBar().setElideMode(Qt.ElideNone)
        self.qcm_tab = QCMTab()
        self.temp_tab = TemperatureTab()
        self.tec_tab = self.temp_tab.peltier      # Peltier sub-tab
        self.board_tab = self.temp_tab.board      # Board sub-tab
        self.tabs.addTab(self.qcm_tab, "QCM Monitoring")
        self.tabs.addTab(self.temp_tab, "Temperature")
        cl.addWidget(self.tabs)
        splitter.addWidget(content)

        self.sidebar.raw_toggled.connect(self.qcm_tab.set_raw_visible)
        self.sidebar.tare_requested.connect(self._apply_tare)
        self.sidebar.tare_reset_requested.connect(self._reset_tare)
        self.temp_tab.set_xlink(self.qcm_tab.graphs[0])
        self.tec_tab.set_temperature.connect(self._send_temperature)
        self.tec_tab.tec_enable_requested.connect(self._send_tec_enable)

        splitter.setSizes([300, 1020])
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        outer.addWidget(splitter, stretch=1)

        outer.addWidget(self._build_status_bar())

    def _build_header(self):
        header = QWidget()
        header.setObjectName("header")
        header.setAttribute(Qt.WA_StyledBackground, True)
        header.setFixedHeight(58)
        h = QHBoxLayout(header)
        h.setContentsMargins(18, 8, 18, 8)
        h.setSpacing(14)

        if os.path.exists(LOGO_PATH):
            logo = QLabel()
            pix = QPixmap(LOGO_PATH)
            ratio = self.devicePixelRatioF() or 1.0
            pix = pix.scaledToHeight(int(30 * ratio), Qt.SmoothTransformation)
            pix.setDevicePixelRatio(ratio)
            logo.setPixmap(pix)
            h.addWidget(logo)

        names = QVBoxLayout()
        names.setSpacing(0)
        name = QLabel(APP_NAME)
        name.setObjectName("product_name")
        sub = QLabel("Dual quartz crystal microbalance")
        sub.setObjectName("product_sub")
        names.addWidget(name)
        names.addWidget(sub)
        h.addLayout(names)
        h.addStretch()

        self.rec_pill = QLabel("")
        self.rec_pill.setObjectName("pill")
        self.rec_pill.setProperty("state", "rec")
        self.rec_pill.hide()
        h.addWidget(self.rec_pill)

        self.conn_pill = QLabel("●  Disconnected")
        self.conn_pill.setObjectName("pill")
        h.addWidget(self.conn_pill)
        return header

    def _build_status_bar(self):
        bar = QWidget()
        bar.setObjectName("status_bar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        s = QHBoxLayout(bar)
        s.setContentsMargins(16, 6, 16, 6)
        s.setSpacing(18)
        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("status_text")
        s.addWidget(self.status_label)
        s.addStretch()
        self.stats_label = QLabel("")
        self.stats_label.setObjectName("status_mono")
        s.addWidget(self.stats_label)
        version = QLabel(f"{APP_NAME} {__version__}")
        version.setObjectName("status_text")
        s.addWidget(version)
        return bar

    def _set_pill(self, pill, text, state=""):
        pill.setText(text)
        pill.setProperty("state", state)
        pill.style().unpolish(pill)
        pill.style().polish(pill)

    def _set_status(self, text):
        self.status_label.setText(text)

    # ------------------------------------------------------- Serial lifecycle

    def _connect(self, port):
        try:
            self._serial = SerialCommunicator(port)
        except Exception as e:
            QMessageBox.critical(self, "Connection error", str(e))
            return
        self._serial.data_received.connect(self._on_data)
        self._serial.error_occurred.connect(self._on_error)
        self._port = port
        self._last_f_time = None
        self._reset_swap_check()
        self.sidebar.set_connected(True)
        short = port.replace("/dev/cu.", "")
        self._set_pill(self.conn_pill, f"●  Connected  ·  {short}", "ok")
        self._set_status("Waiting for data…")
        # Ask the firmware for the regulation state and the TEC setpoint
        QTimer.singleShot(300, lambda: self._write("#TEC ?"))
        QTimer.singleShot(400, lambda: self._write("T?"))

    def _disconnect(self):
        if self._csv_logger.is_open:
            self._stop_logging()
        if self._serial:
            self._serial.stop()
            self._serial = None
        self._port = None
        self.sidebar.set_connected(False)
        self.sidebar.set_tare_available(False)
        self.tec_tab.reset_device_state()
        self._set_pill(self.conn_pill, "●  Disconnected")
        self._set_status("Disconnected")

    def _write(self, text):
        if self._serial:
            try:
                self._serial.write(text)
            except Exception as e:
                self._on_error(str(e))

    # ------------------------------------------------------------ Data in

    def _on_data(self, data):
        """Dispatch one firmware line (see firmware header for the protocol)."""
        if not data:
            return
        tag = data[0]
        if tag == "F":
            self._handle_qcm(data)
        elif data.startswith("#TEC"):
            self.tec_tab.set_tec_enabled(data.split()[-1].upper() == "ON")
        elif tag == "T":
            self._handle_tec_temp(data)
        elif tag == "C":
            self._handle_onboard_temp(data)
        elif tag == "I":
            self._handle_int(data, lambda v: self.tec_tab.update_current(self._qcm.elapsed(), v))
        elif tag == "E":
            self._handle_int(data, self.tec_tab.set_errors)
        elif tag == "S":
            self._handle_int(data, self.tec_tab.set_status_pin)
        elif tag == "R":
            self._handle_reply(data[1:])

    @staticmethod
    def _handle_int(data, sink):
        try:
            sink(int(data[1:]))
        except ValueError:
            pass

    def _handle_reply(self, body):
        """'T?=25000' -> setpoint readback. Other replies are informational."""
        cmd, _sep, reply = body.partition("=")
        if cmd == "T?" and reply.strip().lstrip("-").isdigit():
            self.tec_tab.set_setpoint(int(reply) / 1000.0)

    def _handle_qcm(self, data):
        try:
            parts = data[1:].split(",")
            if len(parts) != 3:
                return
            freq1, freq2, _fw_diff = (float(p) for p in parts)
        except ValueError:
            return
        # freq1 = QCM1 (sensor), freq2 = QCM2 (reference).
        # ΔF = sensor − reference; the firmware's own diff has the opposite
        # sign (ch1 − ch0) and is only used for the TTL output.
        diff = freq1 - freq2

        _r1, _r2, _rd, a1, a2, ad = self._qcm.add_sample(freq1, freq2, diff)
        self._last_f_time = float(self._qcm.time[-1])
        tare = self._tare or 0.0
        self.qcm_tab.update_plots(self._qcm.time, self._qcm.raw, self._qcm.avg, tare)
        self.sidebar.update_measurements(a1, a2, ad - tare)
        self.sidebar.set_tare_available(True)
        if self.status_label.text().startswith("Waiting"):
            self._set_status("Acquiring")

        if self._csv_logger.is_open:
            self._csv_logger.enqueue(
                self._qcm.last_timestamp, float(self._qcm.time[-1]), a1, a2, ad,
                self._tare,
            )

        self._check_crystal_order(f_ref=a2, f_sens=a1)

    # ------------------------------------------------------------ Swap check

    def _reset_swap_check(self):
        self._swap_count = 0
        self._ok_count = 0
        self._swap_warned = False

    def _check_crystal_order(self, f_ref, f_sens):
        """Warn if the reference (QCM2) runs below the sensor (QCM1).

        The reference crystal must have the higher frequency: mass on the
        sensor lowers its frequency, so ΔF = QCM1 − QCM2 then only grows more
        negative and never crosses zero.

        Only evaluated when both channels are real oscillations and steady
        (ignores crystals being plugged/unplugged). Re-arms by itself once
        the correct order is seen again, so a later inversion warns again.
        """
        q = self._qcm
        steady = (
            f_ref >= SWAP_MIN_FREQ_HZ and f_sens >= SWAP_MIN_FREQ_HZ
            and q.is_settled("freq1", SWAP_SETTLED_HZ)
            and q.is_settled("freq2", SWAP_SETTLED_HZ)
        )
        if not steady:
            self._swap_count = 0
            self._ok_count = 0
            return

        if f_ref > f_sens:
            self._swap_count = 0
            self._ok_count += 1
            if self._swap_warned and self._ok_count >= SWAP_CONSECUTIVE:
                self._swap_warned = False          # re-arm
                if self._swap_box is not None:
                    self._swap_box.close()
                    self._swap_box = None
                self._set_status("Crystal order OK: QCM2 (reference) above QCM1 (sensor)")
            return

        self._ok_count = 0
        if self._swap_warned:
            return
        self._swap_count += 1
        if self._swap_count < SWAP_CONSECUTIVE:
            return

        self._swap_warned = True
        self._set_status("QCM2 (reference) below QCM1 (sensor): swap the crystals")
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("Swap the crystals")
        box.setText("The reference (QCM2) frequency is lower than the sensor (QCM1) frequency.")
        box.setInformativeText(
            f"QCM1 sensor:  {format_freq(f_sens)} Hz\n"
            f"QCM2 reference:  {format_freq(f_ref)} Hz\n\n"
            "Swap the two crystals between QCM1 and QCM2, so that the "
            "reference has the higher frequency. Then press Clear to restart "
            "the measurement."
        )
        box.setStandardButtons(QMessageBox.Ok)
        box.setModal(False)  # never block acquisition or recording
        box.show()
        self._swap_box = box

    def _handle_tec_temp(self, data):
        try:
            temp = int(data[1:]) / 1000.0
        except ValueError:
            return
        # Discard garbled lines (e.g. a dropped digit) outside any physical range
        if -40.0 <= temp <= 120.0:
            self.tec_tab.update_temperature(self._qcm.elapsed(), temp)

    def _handle_onboard_temp(self, data):
        try:
            temp = float(data[1:])
        except ValueError:
            return
        self.board_tab.update_temperature(self._qcm.elapsed(), temp)

    # ------------------------------------------------------------ Commands

    def _send_temperature(self, temp_c):
        self._write(f"T{int(round(temp_c * 1000))}")
        self._write("T?")  # read back what the MTD415T accepted

    def _send_tec_enable(self, on):
        self._write("#TEC ON" if on else "#TEC OFF")

    # ------------------------------------------------------------ Tare

    def _apply_tare(self):
        """Use the current averaged ΔF as zero."""
        if len(self._qcm) == 0:
            return
        self._tare = float(self._qcm.avg["diff"][-1])
        self.qcm_tab.set_tare_marker(float(self._qcm.time[-1]))
        self.sidebar.set_tare(self._tare)
        self._redraw_qcm()
        self._set_status(f"Tare set: ΔF {format_freq(self._tare, 2)} Hz is now zero")

    def _reset_tare(self):
        self._tare = None
        self.qcm_tab.set_tare_marker(None)
        self.sidebar.set_tare(None)
        self._redraw_qcm()
        self._set_status("Tare removed: absolute ΔF")

    def _redraw_qcm(self):
        if len(self._qcm) == 0:
            return
        tare = self._tare or 0.0
        self.qcm_tab.update_plots(self._qcm.time, self._qcm.raw, self._qcm.avg, tare)
        a = self._qcm.avg
        self.sidebar.update_measurements(a["freq1"][-1], a["freq2"][-1], a["diff"][-1] - tare)

    def _clear(self):
        self._qcm.reset()
        self.qcm_tab.clear()
        self.temp_tab.clear()
        self.sidebar.clear_measurements()
        self._last_f_time = None
        self._reset_swap_check()

    def _autoscale(self):
        self.qcm_tab.autoscale()
        self.temp_tab.autoscale()

    # ------------------------------------------------------------ Recording

    def _start_logging(self):
        default_name = f"openQCM_TWIN_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        filepath, _ = QFileDialog.getSaveFileName(
            self, "Record data to CSV", default_name,
            "CSV files (*.csv);;All files (*)",
        )
        if not filepath:
            return
        try:
            self._csv_logger.open(filepath)
        except Exception as e:
            QMessageBox.critical(self, "Save error", str(e))
            return
        self._rec_start = datetime.now()
        self.sidebar.set_logging(True)
        self._on_tick()

    def _stop_logging(self):
        if not self._csv_logger.is_open:
            return
        filepath, count = self._csv_logger.close()
        name = os.path.basename(filepath) if filepath else ""
        self.sidebar.set_logging(False, f"{name} ({count} samples)")
        self.rec_pill.hide()
        self._rec_start = None
        self._set_status(f"Saved {count} samples to {filepath}")

    # ------------------------------------------------------------ Periodic

    def _on_tick(self):
        # Recording indicator
        if self._csv_logger.is_open and self._rec_start:
            el = (datetime.now() - self._rec_start).total_seconds()
            name = os.path.basename(self._csv_logger.filepath or "")
            self.rec_pill.setText(f"●  REC  {format_elapsed(el)}")
            self.rec_pill.show()
            self.sidebar.update_recording(name, el, self._csv_logger.row_count)

        # Acquisition stats
        n = len(self._qcm)
        if n:
            rate = self._qcm.sample_rate
            self.stats_label.setText(
                f"{n} samples  ·  {rate:.2f} S/s  ·  t = {format_elapsed(self._qcm.time[-1])}"
            )
        else:
            self.stats_label.setText("")

        if self._serial:
            self.tec_tab.check_timeout(self._qcm.elapsed())

        # Stale data warning
        if self._serial and self._last_f_time is not None:
            if self._qcm.elapsed() - self._last_f_time > STALE_DATA_S:
                self._set_status("No data from the device for more than 5 s")

    # ------------------------------------------------------------ Cleanup

    def _on_error(self, error):
        port = self._port
        self._disconnect()
        QMessageBox.warning(
            self, "Device disconnected",
            f"Lost connection to {port}.\n\n{error}\n\n"
            "Check the USB cable, then press Connect again.",
        )

    def closeEvent(self, event):
        if self._csv_logger.is_open:
            text = "A recording is in progress. Stop it and close the application?"
        else:
            text = "Close the application?"
        reply = QMessageBox.question(
            self, "Quit", text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply == QMessageBox.No:
            event.ignore()
            return
        if self._csv_logger.is_open:
            self._csv_logger.close()
        self._disconnect()
        event.accept()
