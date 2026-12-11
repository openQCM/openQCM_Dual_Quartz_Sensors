"""Serial communication handler for openQCM Dual."""

import threading

import serial
import serial.tools.list_ports
from PyQt5.QtCore import QObject, pyqtSignal

from .config import BAUDRATE, SERIAL_TIMEOUT


TEENSY_VID = 0x16C0

# macOS system ports that are never an instrument
_HIDDEN_PORTS = ("Bluetooth-Incoming-Port", "debug-console", "wlan-debug")


def list_serial_ports():
    """Return available ports as (device, label, is_twin), TWIN boards first.

    A TWIN is recognised by the Teensy USB vendor ID. System ports such as
    macOS's debug-console are hidden.
    """
    ports = []
    for p in serial.tools.list_ports.comports():
        if any(h in p.device for h in _HIDDEN_PORTS):
            continue
        short = p.device.replace("/dev/cu.", "").replace("/dev/", "")
        is_twin = p.vid == TEENSY_VID
        if is_twin:
            label = f"TWIN  ·  SN {p.serial_number}" if p.serial_number else "openQCM TWIN"
        else:
            label = short
        ports.append((p.device, label, is_twin))
    ports.sort(key=lambda x: (not x[2], x[0]))
    return ports


class SerialCommunicator(QObject):
    """Threaded serial reader that emits Qt signals on data/error."""

    data_received = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(self, port_name, baudrate=BAUDRATE):
        super().__init__()
        self.ser = serial.Serial(port_name, baudrate=baudrate, timeout=SERIAL_TIMEOUT)
        self.running = True
        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()

    def _read_loop(self):
        while self.running:
            try:
                if self.ser.in_waiting > 0:
                    data = self.ser.readline().decode("utf-8", errors="ignore").strip()
                    if data:
                        self.data_received.emit(data)
            except Exception as e:
                self.error_occurred.emit(str(e))
                break

    def write(self, data):
        """Send a string (with newline) to the device."""
        self.ser.write((data + "\n").encode())

    def stop(self):
        """Stop the reader thread and close the port."""
        self.running = False
        if self.ser.is_open:
            self.ser.close()
        self._thread.join(timeout=2)
