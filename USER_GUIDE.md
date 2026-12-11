# openQCM TWIN 2.1 — User Guide

Host software for the openQCM TWIN, a dual QCM Quartz Crystal Microbalance with sensor and reference crystals. The measurement principle, hardware specifications and serial protocol are described in the [README](README.md); this guide covers the use of the application.

## Contents

1. [Overview](#1-overview)
2. [Requirements](#2-requirements)
3. [Installation](#3-installation)
4. [Quick start](#4-quick-start)
5. [Window layout](#5-window-layout)
6. [Connecting to the device](#6-connecting-to-the-device)
7. [QCM monitoring](#7-qcm-monitoring)
8. [Plot interaction](#8-plot-interaction)
9. [Temperature](#9-temperature)
10. [Recording data (CSV)](#10-recording-data-csv)
11. [Status messages and dialogs](#11-status-messages-and-dialogs)
12. [Troubleshooting](#12-troubleshooting)

---

## 1. Overview

The application acquires the two crystal frequencies from the TWIN once per second and displays:
- the differential signal $\Delta F = f_1 - f_2$ (QCM1 sensor − QCM2 reference), with tare;
- the two channel frequencies on separate axes;
- the board temperature (MCP9808) and the Peltier stage (MTD415T): temperature, setpoint, current, status and errors, with regulation on/off.

Data can be recorded to CSV while the acquisition runs.

**Channel naming.** The names follow the labels on the instrument case: **QCM1 = sensor**, **QCM2 = reference**. The reference crystal must have the higher frequency (README §1.2).

---

## 2. Requirements

| Item | Requirement |
|---|---|
| Operating system | Windows 10/11 64-bit (stand-alone executable); Windows, macOS or Linux from source |
| Hardware | openQCM TWIN with Teensy 4.0 and firmware 2.1, connected via USB |
| Python (source only) | ≥ 3.8, with PyQt5 ≥ 5.15, pyqtgraph ≥ 0.13, pyserial ≥ 3.5, numpy ≥ 1.21 |
| Display | ≥ 1280 × 720; minimum window size 1040 × 700 |

No driver is needed: the Teensy appears as a standard USB serial (CDC) device on Windows 10/11, macOS and Linux.

---

## 3. Installation

### 3.1 Windows executable

1. Download `openQCM_TWIN.exe` from the release page of the repository.
2. Copy it to any folder and double-click it; no installation is needed.
3. The first start takes a few seconds, because the one-file executable unpacks itself to a temporary folder.
4. The executable is not code-signed, so Windows SmartScreen may show a warning on first start: choose *More info → Run anyway*.

### 3.2 From source

```bash
git clone https://github.com/openQCM/openQCM_Dual_Quartz_Sensors.git
cd openQCM_Dual_Quartz_Sensors
git checkout openqcm-twin-2.1
pip install -r requirements.txt
python run.py            # or: python -m openqcm
```

---

## 4. Quick start

1. Connect the TWIN to the computer via USB, and the 5 V Peltier supply if temperature control is needed.
2. Start the application. The TWIN appears in the **DEVICE** list as `TWIN · SN <number>`.
3. Click **Connect**. Samples arrive every second; ΔF, QCM1 and QCM2 are plotted, and the live readings update.
4. Wait for a stable baseline, then click **Tare ΔF** (Ctrl+T) to set the current ΔF as zero.
5. Click **● Record to CSV** to save the data; click **■ Stop recording** to close the file.

---

## 5. Window layout

<p align="center">
  <img src="docs/images/openqcm_twin_gui.png" alt="openQCM TWIN 2.1 GUI at start-up" width="900">
  <br><em>openQCM TWIN 2.1 at start-up, before connection.</em>
</p>

| Area | Content |
|---|---|
| **Header** | openQCM logo and product name. Right side: a **REC** indicator with elapsed recording time (only while recording) and the connection indicator (`Disconnected` / `Connected · <port>`) |
| **Sidebar** (left) | **DEVICE**: port list, rescan (↻), Connect/Disconnect. **LIVE READINGS**: ΔF, Tare ΔF / Reset, QCM1, QCM2. **RECORDING**: record button and file information. **VIEW**: Autoscale, Raw, Clear |
| **Tabs** (right) | **QCM Monitoring**: ΔF plot and QCM1/QCM2 plot. **Temperature**: *Board* and *Peltier (TEC)* sub-tabs |
| **Status bar** (bottom) | Last status message (left); number of samples, sample rate and elapsed time (right); software version |

The sidebar width can be changed by dragging its right edge. When the window is too short for the sidebar, the sidebar scrolls vertically.

---

## 6. Connecting to the device

### 6.1 Port list
- The TWIN is recognised by the Teensy USB vendor ID and listed first as `TWIN · SN <number>`. The serial number belongs to the Teensy module.
- Other serial ports are listed by name, for example `COM5` on Windows. macOS system ports (Bluetooth, debug console) are hidden.
- While disconnected, the list is rescanned every 2 s, so a TWIN plugged in later appears by itself. **↻** rescans at once.
- A hint below the button reports *No device found* or *No TWIN detected. Choose a port manually*.

### 6.2 Connect and disconnect
- **Connect** opens the port. The connection indicator turns to `Connected`, the status bar shows *Waiting for data…*, then *Acquiring* when the first sample arrives.
- On connection the application queries the Peltier regulation state (`#TEC ?`) and the setpoint (`T?`).
- **Disconnect** closes the port and **stops a running recording**. The plotted data are kept.
- If the USB link is lost, the application disconnects and shows *Device disconnected*. Check the cable and click **Connect** again.

---

## 7. QCM monitoring

### 7.1 ΔF plot (top)
Shows $\Delta F = f_1 - f_2 - F_\text{tare}$, 10-sample moving average, in Hz. After a tare, a dashed vertical line labelled *tare* marks the instant it was taken.

### 7.2 QCM1/QCM2 plot (bottom)
- QCM1 (sensor, amber, left axis) and QCM2 (reference, blue, right axis) are plotted on separate Y axes, each in its own horizontal band.
- The channel with the higher frequency is drawn in the upper band, so an inverted crystal pair is visible at a glance.
- Each band is scaled to its own data, so small variations of each channel remain visible despite the MHz offset between them.

### 7.3 Live readings
- The sidebar shows the latest 10-sample moving averages of ΔF (tared, if a tare is set), QCM1 and QCM2.
- The title of the ΔF card changes to *ΔF tared* while a tare is active.

### 7.4 Tare
- **Tare ΔF** (Ctrl+T) stores the current averaged ΔF as zero. It becomes available after the first sample.
- The tare value is shown below the button; **Reset** removes it and returns to absolute ΔF.
- The CSV file always keeps both the absolute and the tared ΔF, and the tare value in use.

### 7.5 Raw samples
**Raw** shows the individual 1 s samples as grey dots behind the averaged curves on both plots. This is useful to judge the noise and the effect of the moving average.

### 7.6 Crystal-order warning
If the reference (QCM2) runs below the sensor (QCM1), a non-modal window *Swap the crystals* reports both frequencies.
- **Conditions:** both channels above 1 MHz, steady (span < 50 Hz over the last 10 samples), and inverted for 5 consecutive samples. Crystals being inserted or removed therefore do not trigger it.
- **Effect:** acquisition and recording continue.
- **What to do:** swap the two crystals between QCM1 and QCM2, then press **Clear**.
- The warning re-arms by itself once the correct order is seen again.

### 7.7 Clear
**Clear** erases all plots (QCM and temperature), the live readings and the moving-average buffers, and restarts the elapsed time. A running recording continues: its `Relative_Time_s` column restarts from 0, while `Date` and `Time` keep the absolute time. The tare value is kept.

---

## 8. Plot interaction

| Action | Effect |
|---|---|
| Wheel inside a plot | Zoom around the cursor |
| Left drag inside a plot | Pan (default) or zoom-to-box, depending on the mode chosen in the right-click menu |
| Right-click → *Auto-scale* | Continuous automatic scaling |
| Right-click → *Reset zoom* | Fit to the data once (on the QCM1/QCM2 plot: restore the bands) |
| Right-click → *Pan mode* / *Zoom-to-box mode* | Left-drag mode |
| **Autoscale** button | Auto-scale on all plots |

- All plots share the time axis: zooming or panning in time on one plot applies to the others, the temperature plots included.
- **QCM1/QCM2 plot:**
  - inside the plot, pan, wheel and zoom-to-box move **both** curves together, each on its own scale;
  - wheel or drag **on the left axis** acts on QCM1 only, **on the right axis** on QCM2 only, to line the two curves up by hand;
  - a manual zoom is kept while new samples arrive; *Autoscale* or *Reset zoom* returns to the automatic bands.

---

## 9. Temperature

### 9.1 Board
- Shows the MCP9808 temperature of the electronics board, with its minimum and maximum since the last Clear, and its plot.
- This is the temperature of the electronics next to the Teensy, useful to check self-heating and ventilation. It is **not** the temperature of the crystals or of the sample.

### 9.2 Peltier (TEC)
Shows the thermistor read by the MTD415T and controls the Peltier stage. Readings are updated every second.

| Field | Content |
|---|---|
| **Temperature** | Thermistor temperature, °C (3 decimals) |
| **Setpoint** | Setpoint read back from the MTD415T, °C |
| **Peltier current** | TEC current in mA, with *heating* (< −5 mA), *cooling* (> 5 mA) or *idle* |
| **Status** | See the table below |

| Status | Meaning |
|---|---|
| *Not detected* | The MTD415T has not answered for 5 s: module or thermistor not fitted. The controls are disabled |
| *Error* | The MTD415T error register reports a fault; the note below the controls names it |
| *Measuring only* | Regulation OFF: the thermistor is read, no current flows in the Peltier element |
| *Settling* | Regulation ON, temperature outside the control window |
| *Stable* | Regulation ON, temperature inside the control window (MTD415T STATUS pin) |

**Plots:**
- Temperature, with the setpoint as a dashed line while regulation is on.
- TEC current, with a dotted zero line.

**Controls:**
- **Regulation OFF / ON** switches the regulation (`#TEC OFF` / `#TEC ON`). The button changes state only when the firmware confirms. Regulation is **off at power-up**.
- **Setpoint** (5.000–45.000 °C, 0.001 °C step) and **Apply** send the setpoint to the MTD415T and read it back.

**MTD415T errors decoded by the application:** internal over-temperature; thermal latch-up; cycling time too small; no sensor (thermistor) detected; no TEC detected (open circuit); TEC polarity reversed; value out of range; invalid command.

---

## 10. Recording data (CSV)

1. Connect to the device; the record button is enabled only while connected.
2. Click **● Record to CSV** and choose the file (default name `openQCM_TWIN_YYYYMMDD_HHMMSS.csv`).
3. While recording:
   - the header shows **● REC** with the elapsed time;
   - the sidebar shows the file name, elapsed time and number of samples written.
4. Click **■ Stop recording** to close the file. The status bar reports the number of samples saved.

One row is written per sample (1 s). A dedicated thread writes the file and flushes it after every row, so the data written so far are on disk even if the application is closed abruptly.

| Column | Unit | Content |
|---|---|---|
| `Date` | — | Host date, `YYYY-MM-DD` |
| `Time` | — | Host time, `HH:MM:SS.mmm` |
| `Relative_Time_s` | s | Time since the first sample (restarts after Clear) |
| `QCM1_Sensor_Hz` | Hz | $f_1$, 10-sample moving average |
| `QCM2_Reference_Hz` | Hz | $f_2$, 10-sample moving average |
| `Delta_Frequency_Hz` | Hz | $f_1 - f_2$, 10-sample moving average, absolute |
| `Delta_Frequency_Tared_Hz` | Hz | `Delta_Frequency_Hz − Tare_Hz` |
| `Tare_Hz` | Hz | Tare value in use (0 if none) |

The frequency columns contain moving averages, not raw 1 s samples. Temperatures are not written to the CSV file.

---

## 11. Status messages and dialogs

| Message | Meaning |
|---|---|
| *Waiting for data…* | Port open, no sample received yet |
| *Acquiring* | Samples are arriving |
| *No data from the device for more than 5 s* | The firmware stopped sending `F` lines: check the device |
| *Tare set: ΔF … Hz is now zero* / *Tare removed: absolute ΔF* | Tare applied or removed |
| *QCM2 (reference) below QCM1 (sensor): swap the crystals* | Crystal-order warning (§7.6) |
| *Crystal order OK: QCM2 (reference) above QCM1 (sensor)* | Correct order restored |
| *Saved N samples to …* | Recording closed |
| Dialog *Device disconnected* | USB link lost (§6.2) |
| Dialog *Quit* | Confirmation on closing; if a recording is running, it is stopped and the file closed |

---

## 12. Troubleshooting

| Symptom | Cause and remedy |
|---|---|
| The TWIN is not in the list | Check the USB cable (it must carry data, not only power). Press ↻. On Windows, look for a *USB Serial Device (COMx)* in Device Manager |
| Port listed by name, not as `TWIN · SN …` | The device does not report the Teensy vendor ID. Select the port manually if it is the TWIN |
| *Waiting for data…* does not change | Wrong port, or firmware not running. Disconnect, reconnect the USB cable and connect again. Make sure no other program (serial monitor, Arduino IDE) is using the port |
| ΔF crosses zero, or *Swap the crystals* appears | The reference has the lower frequency. Swap the crystals between QCM1 and QCM2 (§7.6) |
| Peltier *Not detected* | The MTD415T does not answer: module not fitted or not powered |
| Peltier *Error: no sensor (thermistor) detected* | Thermistor not connected to the TEMP terminal; the displayed temperature is then meaningless |
| Peltier *Error: no TEC detected* | Peltier element not connected to the TEC terminal, or open circuit |
| Temperature does not reach the setpoint | Check that regulation is ON, the 5 V Peltier supply and the heat sink. The current indicates heating or cooling |
| Windows SmartScreen blocks the executable | Unsigned executable: *More info → Run anyway* |

---

*openQCM TWIN 2.1 — https://openqcm.com*
