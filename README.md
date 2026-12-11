# openQCM TWIN 2.1

**Real-time GUI software and Teensy 4.0 firmware for the openQCM TWIN dual quartz crystal microbalance**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)]()
[![PyQt5](https://img.shields.io/badge/GUI-PyQt5-green.svg)](https://www.riverbankcomputing.com/software/pyqt/)
[![Teensy 4.0](https://img.shields.io/badge/Firmware-Teensy%204.0-orange.svg)](https://www.pjrc.com/store/teensy40.html)

Real-time frequency acquisition, visualization and data logging for the [openQCM TWIN](https://openqcm.com/) (formerly openQCM Dual) with Teensy 4.0 firmware.

---

## Features

- **Differential measurement** — ΔF = QCM1 (sensor) − QCM2 (reference) as the main plot, with QCM1 and QCM2 together in a dual-axis plot below (higher frequency always in the upper band)
- **Tare** — set the current ΔF as zero (Ctrl+T); the CSV keeps both absolute and tared ΔF
- **Crystal order check** — warns when the reference runs below the sensor (ΔF would cross zero during deposition)
- **Automatic device detection** — the TWIN is recognised by its Teensy USB ID and serial number
- **Temperature** — board temperature (MCP9808) and Peltier/TEC tab: thermistor temperature, setpoint, current, status, errors, regulation on/off
- **Plot interaction** — on the QCM1/QCM2 plot, pan, wheel and zoom-to-box move both curves together; wheel or drag on the left/right axis moves QCM1/QCM2 alone; right-click for Auto-scale, Reset zoom, Pan or Zoom-to-box mode
- **CSV data logging** — dedicated writer thread with queue for zero-impact, zero-loss real-time recording
- **openQCM look** — brand palette, Manrope and IBM Plex Mono fonts (bundled, OFL)
- **Cross-platform** — runs on macOS, Windows and Linux

## Requirements

- Python 3.8+
- Teensy 4.0 with the openQCM TWIN firmware (`firmware/openQCM_Dual_fw`, v2.1, built at **150 MHz**) connected via USB

## Installation

```bash
git clone https://github.com/openQCM/openQCM_Dual_Quartz_Sensors.git
cd openQCM_Dual_Quartz_Sensors
pip install -r requirements.txt
```

## Usage

```bash
python run.py
```

Or as a module:

```bash
python -m openqcm
```

## Project Structure

```
openQCM_Dual_Quartz_Sensors/
├── run.py                  # Entry point
├── requirements.txt        # Python dependencies
├── setup.py                # Package installer
├── openqcm_double.spec     # PyInstaller one-file build spec
├── openqcm/
│   ├── __init__.py         # Version
│   ├── __main__.py         # App launcher
│   ├── config.py           # Constants (baudrate, gate time, buffer)
│   ├── serial_comm.py      # USB-serial communication with Teensy
│   ├── data_model.py       # Circular buffer and averaging
│   ├── data_export.py      # Thread-based CSV logger
│   └── gui/
│       ├── main_window.py  # Main window layout
│       ├── sidebar.py      # Left sidebar controls
│       ├── qcm_tab.py      # ΔF plot + dual-axis QCM1/QCM2 plot
│       ├── tec_tab.py      # Temperature tab: Board and Peltier (TEC) sub-tabs
│       ├── style.py        # Theme, fonts, custom axes, context menu
│       └── assets/
│           ├── openqcm.ico               # Application icon
│           ├── logo-openqcm-white.png    # Header logo
│           └── fonts/                    # Manrope, IBM Plex Mono (+ OFL licences)
```

## Serial Protocol

ASCII lines over USB-serial (the baud rate is ignored by USB CDC).

**Channels:** firmware channel 0 (Teensy pin 6, PCB "REF IN") = **QCM1, sensor**; channel 1 (pin 9, PCB "SENS IN") = **QCM2, reference**. The GUI computes ΔF = QCM1 − QCM2. The reference crystal must have the higher frequency.

Device → PC:

| Prefix | Format | Description |
|--------|--------|-------------|
| `F` | `F<ch0>,<ch1>,<ch1−ch0>` | Frequencies (Hz), 1 s gate. The third value drives the TTL output |
| `C` | `C<degrees>` | Board temperature (MCP9808) |
| `T` | `T<millidegrees>` | Peltier thermistor temperature (MTD415T `Te?`) |
| `I` | `I<mA>` | Peltier current (`A?`; < 0 heating, > 0 cooling) |
| `E` | `E<bits>` | MTD415T error register (`E?`), every 5 s |
| `S` | `S<0\|1>` | MTD415T STATUS pin (1 = inside the temperature window) |
| `R` | `R<cmd>=<reply>` | Reply to a command forwarded to the MTD415T |
| `#TEC` | `#TEC ON\|OFF` | Regulation state |

PC → device: `#TEC ON`, `#TEC OFF`, `#TEC ?` (regulation; **OFF at power-up**), `#RGB r,g,b` (status LED). Any other line is forwarded to the MTD415T (e.g. `T25000`, `T?`, `L?`); commands are queued and spaced 30 ms apart because the MTD415T ignores back-to-back requests.

## Firmware

Teensy 4.0, Arduino/Teensyduino. Build with **CPU speed 150 MHz** (enough for this firmware; the frequency counters run on the 150 MHz IPG clock either way, and the board runs much cooler):

```bash
arduino-cli compile --fqbn teensy:avr:teensy40:usb=serial,speed=150,opt=o2std firmware/openQCM_Dual_fw
```

## Building Executable

Single-file executable via PyInstaller:

```bash
pip install pyinstaller
pyinstaller openqcm_double.spec
```

Output: `dist/openQCM_TWIN` (build on Windows for the `.exe`)

## License

MIT — see [LICENSE](LICENSE).
