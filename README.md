# openQCM TWIN 2.1 — Dual QCM Quartz Crystal Microbalance

**Acquisition firmware (Teensy 4.0) and host software for the openQCM TWIN, a differential QCM Quartz Crystal Microbalance with sensor and reference crystals**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)]()
[![PyQt5](https://img.shields.io/badge/GUI-PyQt5-green.svg)](https://www.riverbankcomputing.com/software/pyqt/)
[![Teensy 4.0](https://img.shields.io/badge/Firmware-Teensy%204.0-orange.svg)](https://www.pjrc.com/store/teensy40.html)

The [openQCM TWIN](https://openqcm.com/about-openqcm-twin) is an OEM board for differential QCM measurements in the gas phase and in vacuum. Two quartz crystals, a **sensor** and a **reference**, are driven by identical oscillators and counted at the same time. The reference shares the sensor's thermal environment but is not exposed to the analyte. The frequency difference therefore rejects common-mode disturbances, mainly temperature, and keeps the mass-induced shift of the sensor.

This repository contains:
- the Teensy 4.0 firmware (frequency counting, temperature control interface, serial protocol);
- the host GUI (real-time display, differential signal, temperature control, CSV logging).

<p align="center">
  <img src="docs/images/openqcm_twin_gui.png" alt="openQCM TWIN 2.1 GUI at start-up: ΔF plot, QCM1/QCM2 dual-axis plot, live readings" width="900">
  <br><em>Fig. 1. openQCM TWIN 2.1 GUI at start-up, before connection: the TWIN is detected by its USB serial number (left, top). ΔF = QCM1 − QCM2 plot (top right), QCM1 and QCM2 on separate axes (bottom right), live readings, tare, recording and view controls (left).</em>
</p>

---

## 1. Measurement principle

### 1.1 Sauerbrey relation

For a thin, rigid film deposited uniformly on the electrode of an AT-cut crystal resonating at its fundamental frequency $f_0$, the frequency shift is proportional to the areal mass density (Sauerbrey, 1959):

$$
\Delta f_m = -\frac{2 f_0^2}{\sqrt{\rho_q \mu_q}}\ \frac{\Delta m}{A} = -C_f \ \frac{\Delta m}{A}
$$

where $\rho_q = 2.648\ \mathrm{g\ cm^{-3}}$ is the density and $\mu_q = 2.947\times10^{11}\ \mathrm{g\ cm^{-1}\ s^{-2}}$ the shear modulus of quartz, and $A$ is the active area.

| $f_0$ | $C_f$ | Mass per hertz $1/C_f$ |
|---|---|---|
| 5 MHz | 56.6 Hz cm² µg⁻¹ | 17.7 ng cm⁻² Hz⁻¹ |
| 10 MHz | 226 Hz cm² µg⁻¹ | 4.4 ng cm⁻² Hz⁻¹ |

The relation holds for rigid films with $|\Delta f| \ll f_0$, which is the usual case in gas-phase and vacuum measurements. Viscoelastic films and liquid loading require other models.

### 1.2 Differential measurement

The frequency of each crystal is the sum of its nominal value, a mass term (sensor only) and a temperature term:

$$
f_1 = f_{01} + \Delta f_m + \Delta f_{T,1}, \qquad f_2 = f_{02} + \Delta f_{T,2}
$$

The GUI computes the differential signal

$$
\Delta F = f_1 - f_2 - F_\text{tare}
$$

$$
\Delta F = \left(f_{01} - f_{02} - F_\text{tare}\right) + \Delta f_m + \left(\Delta f_{T,1} - \Delta f_{T,2}\right)
$$

The first term is a constant offset, the second the mass signal, the third a residual thermal term.

- **Offset.** $F_\text{tare}$ is the value of $\Delta F$ stored by the *Tare* command, so after taring $\Delta F$ starts at zero.
- **Residual thermal term.** It cancels only if the two crystals have matched frequency-temperature curves and the same thermal path. Different turnover points or a fast temperature change leave a transient in $\Delta F$. Temperature stabilisation (§2.4) reduces this term further.
- **Crystal order.** The reference must have the higher frequency, $f_{02} \gt f_{01}$. Mass loading lowers $f_1$, so $\Delta F$ then stays negative and moves monotonically away from zero. With the opposite order $\Delta F$ would cross zero, and the TTL output, which carries $|f_2 - f_1|$, would fold back. The GUI warns when the order is inverted on steady signals.

## 2. Hardware

<p align="center">
  <img src="https://openqcm.com/wp-content/uploads/2026/06/openQCM_TWIN_hero-800.png.webp" alt="openQCM TWIN board with Teensy 4.0 and MMCX connectors" width="520">
  <br><em>Fig. 2. openQCM TWIN board with Teensy 4.0 and MMCX connectors (image: openqcm.com).</em>
</p>

### 2.1 Measurement scheme

<p align="center">
  <img src="docs/images/measurement_scheme.svg" alt="Measurement scheme: crystals, Pierce oscillators, Teensy QuadTimer counters, MTD415T temperature control, host GUI" width="1000">
  <br><em>Fig. 3. Signal chain: crystals and thermal stage, oscillators, hardware counters, temperature control, host processing.</em>
</p>

### 2.2 Board specifications

Specifications are taken from the [product page](https://openqcm.com/about-openqcm-twin); details are in the instrument manual.

| Item | Specification |
|---|---|
| Channels | 2 (sensor, reference), fundamental-mode crystals, 1–25 MHz |
| Oscillators | 2 × Pierce oscillator on SN74LVC1GX04, identical components |
| Frequency counting | Teensy 4.0 hardware timers (i.MX RT1062 QuadTimer), 2 ms × 500 = 1 s gate |
| RF connectors | MMCX, gold-plated: SENS IN, SENS OUT, REF IN, REF OUT, TTL DIFF |
| TTL DIFF output | Square wave at $\lvert f_2 - f_1 \rvert$, updated every second |
| Temperature controller | Thorlabs MTD415T, digital PID with auto-tune, ±1.5 A TEC drive |
| Temperature sensor | 10 kΩ NTC thermistor; resolution < 10 mK (2 mK typical) |
| Set-point stability | ±0.01 °C |
| Board temperature sensor | MCP9808, ±0.25 °C (typical) |
| Fan | PWM output with RPM line |
| Terminals | Push-wire terminal blocks: TEMP, TEC, FAN |
| Host interface | USB serial (CDC) |
| Power | USB 5 V (logic); separate 5 V input for the Peltier element |
| Size and mass | 59.8 × 53.5 mm, ≈ 25 g; 4 × M2 mounting holes |

The crystal holder, Peltier element, thermistor and fan are supplied by the user. In vacuum the crystals sit in the user's holder, and the board stays outside behind a feedthrough. The board itself has no vacuum rating.

### 2.3 Frequency acquisition

- **Counting.** Each oscillator output drives the external clock input of a 16-bit QuadTimer channel (TMR4 ch1, pin 6; TMR4 ch2, pin 9), configured as a free-running edge counter.
- **Gate.** A periodic interrupt every 2 ms reads the increment of each counter (modulo $2^{16}$) and accumulates it. After 500 intervals the two totals are published as the counts in a 1 s window.
  - The counters run freely and are only read, never reset, so no edge is lost between consecutive windows.
  - Interrupt latency moves the window boundaries by a small time $\delta t$, which adds $f\ \delta t$ counts to one window and removes them from the next. The error does not accumulate.
  - Both counters are read in the same interrupt, so both windows are lengthened by the same $\delta t$. In $\Delta F$ the error is $(f_1 - f_2)\ \delta t$, smaller than in each channel by the ratio $f_0/\Delta F$.
  - The 2 ms read interval sets the upper input limit: fewer than $2^{16}$ edges per interval, that is $f \lt 32.7$ MHz, which covers the 1–25 MHz range.
- **Resolution.** With $T_g = 1$ s the quantisation step is 1 Hz per sample, corresponding to 17.7 ng cm⁻² at 5 MHz.
  - The GUI applies a 10-sample moving average to each channel and to $\Delta F$. This lowers the quantisation and white-noise contribution at the cost of a ≈ 10 s response time.
  - Frequency noise and long-term stability depend on the crystals, the holder and the thermal conditions, and are not characterised here.
- **Time base.** The gate interval is derived from the Teensy crystal oscillator. A relative time-base error $\varepsilon$ scales every frequency by $(1+\varepsilon)$. In $\Delta F$ it appears only as $\varepsilon \cdot \Delta F$, which is negligible for typical values.
- **CPU clock.** The firmware is built for a CPU clock of 150 MHz. The QuadTimers keep the 150 MHz IPG clock, and the board runs markedly cooler than at 600 MHz.

### 2.4 Temperature measurement and control

- **Peltier channel.** The MTD415T reads the 10 kΩ NTC thermistor and drives the Peltier element under digital PID control.
  - The firmware keeps the MTD415T powered but holds **regulation disabled at power-up** (ENABLE pin high). The thermistor temperature can therefore be read without driving any current.
  - Regulation is switched with `#TEC ON` / `#TEC OFF`. The STATUS pin reports whether the temperature is inside the control window.
- **Request queue.** Temperature, TEC current and the error register are polled through a single request queue on the UART link. Requests are spaced by 30 ms (the MTD415T ignores back-to-back commands), and every reply is tagged with the request that produced it.
- **Board temperature.** The MCP9808 measures the temperature of the electronics next to the Teensy. It monitors self-heating and ventilation and is **not** a measurement of the crystal or sample temperature.

### 2.5 Channel naming

Channel names follow the labels on the instrument case:

| Name | Role | Firmware channel | Teensy pin | PCB silkscreen |
|---|---|---|---|---|
| **QCM1** | sensor | 0 | 6 | REF IN |
| **QCM2** | reference | 1 | 9 | SENS IN |

The case labels and the PCB silkscreen are crossed. The product page and the serial `F` line use the firmware channel order.

## 3. Software

### 3.1 Host GUI

- **ΔF plot.** The differential signal $\Delta F = f_1 - f_2 - F_\text{tare}$ is the main plot.
  - *Tare* (Ctrl+T) stores the current $\Delta F$ as zero and marks it on the plot; *Reset* returns to absolute values.
- **QCM1/QCM2 plot.** The two channels are shown on separate Y axes in non-overlapping bands, with the higher frequency in the upper band.
  - Pan, wheel zoom and zoom-to-box inside the plot act on both channels in proportion.
  - Wheel or drag on the left (right) axis acts on QCM1 (QCM2) alone.
  - The right-click menu offers *Auto-scale*, *Reset zoom*, *Pan mode* and *Zoom-to-box mode*.
- **Live readings.** 10-sample moving averages of $\Delta F$, $f_1$ and $f_2$.
- **Crystal-order check.** A non-modal warning appears when $f_2 \lt f_1$ for 5 consecutive samples. It is evaluated only when both channels are above 1 MHz and steady (span < 50 Hz over the averaging window), so crystals being inserted or removed do not trigger it.
- **Temperature tab.**
  - *Board* sub-tab: MCP9808 temperature, with minimum and maximum.
  - *Peltier (TEC)* sub-tab: thermistor temperature, setpoint with read-back, TEC current (sign: < 0 heating, > 0 cooling), STATUS, decoded MTD415T error register, regulation on/off.
- **Time axis.** Elapsed time from the host clock at reception of each sample.
- **Device detection.** The TWIN is identified by the Teensy USB vendor ID (0x16C0) and the USB serial number. That number is generated by the Teensy core from a factory-programmed value in the i.MX RT1062 OTP fuses, so it identifies the Teensy module.
- **Rendering.** Data are stored in growing numpy arrays and passed to pyqtgraph without copies. Curves are drawn with 1 px cosmetic pens. A pan/zoom redraw takes ≈ 10 ms with 10 h of data at 1 sample/s.

### 3.2 Data file

*Record to CSV* writes one row per sample. A dedicated writer thread empties a queue and flushes the file after every row, so disk access never blocks the acquisition.

| Column | Unit | Content |
|---|---|---|
| `Date` | — | Host date, `YYYY-MM-DD` |
| `Time` | — | Host time, `HH:MM:SS.mmm` |
| `Relative_Time_s` | s | Time since the first sample |
| `QCM1_Sensor_Hz` | Hz | $f_1$, 10-sample moving average |
| `QCM2_Reference_Hz` | Hz | $f_2$, 10-sample moving average |
| `Delta_Frequency_Hz` | Hz | $f_1 - f_2$, 10-sample moving average, absolute |
| `Delta_Frequency_Tared_Hz` | Hz | `Delta_Frequency_Hz − Tare_Hz` |
| `Tare_Hz` | Hz | Tare value in use (0 if none) |

The frequency columns contain moving averages, not raw 1 s counts.

### 3.3 Serial protocol

ASCII lines over USB CDC; the baud-rate setting is ignored.

Device → host:

| Prefix | Format | Content | Rate |
|---|---|---|---|
| `F` | `F<ch0>,<ch1>,<ch1−ch0>` | Counts in the 1 s gate (Hz) of channel 0 (QCM1) and channel 1 (QCM2). The third value drives the TTL output; the GUI computes $\Delta F$ itself | 1 Hz |
| `C` | `C<°C>` | Board temperature (MCP9808) | 1 Hz |
| `T` | `T<m°C>` | Thermistor temperature (MTD415T `Te?`) | 1 Hz |
| `I` | `I<mA>` | TEC current (`A?`; < 0 heating, > 0 cooling) | 1 Hz |
| `S` | `S<0\|1>` | MTD415T STATUS pin (1 = inside the temperature window) | 1 Hz |
| `E` | `E<bits>` | MTD415T error register (`E?`) | 0.2 Hz |
| `R` | `R<cmd>=<reply>` | Reply to a command forwarded to the MTD415T (empty on timeout) | on request |
| `#TEC` | `#TEC ON\|OFF` | Regulation state | on request |

Host → device:

| Command | Action |
|---|---|
| `#TEC ON` / `#TEC OFF` / `#TEC ?` | Enable / disable / query Peltier regulation (disabled at power-up) |
| `#RGB r,g,b` | Status LED colour |
| any other line | Forwarded to the MTD415T through the request queue (e.g. `T25000` sets 25.000 °C, `T?` reads the setpoint) |

## 4. Installation and use

Requirements: Python ≥ 3.8; PyQt5 ≥ 5.15, pyqtgraph ≥ 0.13, pyserial ≥ 3.5, numpy ≥ 1.21.

```bash
git clone https://github.com/openQCM/openQCM_Dual_Quartz_Sensors.git
cd openQCM_Dual_Quartz_Sensors
git checkout openqcm-twin-2.1
pip install -r requirements.txt
python run.py            # or: python -m openqcm
```

### Firmware

Teensy 4.0, Arduino IDE with Teensyduino, CPU speed **150 MHz**:

```bash
arduino-cli compile --fqbn teensy:avr:teensy40:usb=serial,speed=150,opt=o2std firmware/openQCM_Dual_fw
```

### Stand-alone executable

```bash
pip install pyinstaller
pyinstaller openqcm_double.spec      # output: dist/openQCM_TWIN (build on Windows for the .exe)
```

## 5. Repository structure

```
openQCM_Dual_Quartz_Sensors/              (branch openqcm-twin-2.1)
├── README.md                             # This document
├── CHANGELOG.md                          # Version history
├── USER_GUIDE.md                         # User guide of the application
├── LICENSE                               # MIT licence
├── .gitignore
├── requirements.txt                      # Python dependencies
├── setup.py                              # Package installer
├── run.py                                # Entry point: python run.py
├── openqcm_double.spec                   # PyInstaller one-file build (output: openQCM_TWIN)
├── docs/
│   ├── manual/                           # User manual 2.0: PDF (hardware + software) and its sources
│   └── images/
│       ├── measurement_scheme.svg        # Fig. 3, measurement scheme
│       └── openqcm_twin_gui.png          # Fig. 1, GUI screenshot
├── firmware/
│   └── openQCM_Dual_fw/
│       ├── openQCM_Dual_fw.ino           # Teensy 4.0 firmware 2.1
│       └── src/
│           ├── Adafruit_MCP9808.cpp      # MCP9808 board-temperature driver
│           └── Adafruit_MCP9808.h
└── openqcm/                              # Host application (Python package)
    ├── __init__.py                       # Version
    ├── __main__.py                       # Launcher: python -m openqcm
    ├── config.py                         # Constants (gate time, averaging window, TEC limits)
    ├── serial_comm.py                    # USB-serial reader thread, TWIN detection
    ├── data_model.py                     # numpy series, moving average
    ├── data_export.py                    # Queue-based CSV writer thread
    └── gui/
        ├── __init__.py
        ├── main_window.py                # Window, protocol dispatch, tare, crystal-order check
        ├── sidebar.py                    # Connection, live readings, recording, view controls
        ├── qcm_tab.py                    # ΔF plot and QCM1/QCM2 dual-axis plot
        ├── tec_tab.py                    # Temperature tab: Board and Peltier (TEC)
        ├── style.py                      # Theme, fonts, axes, context menu
        └── assets/
            ├── openqcm.ico               # Application icon
            ├── logo-openqcm-white.png    # Header logo
            └── fonts/                    # Manrope and IBM Plex Mono (.ttf) with OFL licences
```

## 6. Conclusions

openQCM TWIN 2.1 implements a complete differential QCM measurement chain on a compact OEM board (59.8 × 53.5 mm). Its main characteristics are:

- **Differential architecture.** Two identical Pierce oscillators are gated at the same instants. The difference $\Delta F = f_1 - f_2$ rejects common-mode temperature effects and gate-timing jitter, and keeps the mass-induced shift of the sensor.
- **Hardware frequency counting.** 16-bit QuadTimer counters with a 1 s gate (500 × 2 ms) lose no edges between windows. Quantisation is 1 Hz per sample (17.7 ng cm⁻² at 5 MHz), and the input range covers 1–25 MHz crystals.
- **Thermal management.** An MTD415T PID controller drives the Peltier stage from a 10 kΩ NTC thermistor (resolution < 10 mK, set-point stability ±0.01 °C). Regulation is off at power-up, and the board temperature is monitored separately.
- **Open interface.** A plain-text serial protocol with tagged lines, MTD415T commands passed through a request queue, and a TTL output at $\lvert f_2 - f_1 \rvert$ for external counters.
- **Host software.** Real-time display with a redraw time of ≈ 10 ms up to 10 h of data, tare, crystal-order check, coupled zoom on the dual-axis plot, and CSV logging of absolute and tared $\Delta F$.

The board is intended for gravimetric measurements in gas sensing and vacuum, where temperature drift would otherwise be comparable to the mass signal.

## References

- G. Sauerbrey, "Verwendung von Schwingquarzen zur Wägung dünner Schichten und zur Mikrowägung", *Zeitschrift für Physik* **155**, 206–222 (1959).
- openQCM TWIN product page: <https://openqcm.com/about-openqcm-twin>
- Thorlabs MTD415T temperature controller: datasheet and command reference (Thorlabs).
- PJRC Teensy 4.0: <https://www.pjrc.com/store/teensy40.html>

## License

MIT — see [LICENSE](LICENSE).
