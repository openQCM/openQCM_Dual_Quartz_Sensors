# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

---

## [Unreleased]

### Changed
- Plot curves drawn 1 px wide: a pan/zoom redraw of the QCM plots dropped from ~1.5 s to ~10 ms per frame with 1 h of data (Retina screen), and stays ~10 ms with 10 h
- Data series kept in growing numpy arrays (QCM and temperatures), passed to pyqtgraph without copies; raw scatter fed only while visible
- QCM1/QCM2 plot: pan, wheel and zoom-to-box inside the plot move both curves together (QCM2 follows QCM1 proportionally); wheel/drag on the left axis acts on QCM1 only, on the right axis on QCM2 only; a manual zoom is kept while new samples arrive
- "Reset zoom" on the QCM1/QCM2 plot restores the separate bands
- Sidebar scrolls when the window is short; readout cards keep their height

### Fixed
- Zoom-to-box, pan and wheel on the QCM1/QCM2 plot only moved QCM1 (the QCM2 view never received mouse events)
- Live readings squeezed when the window height was reduced

---

## [2.1.0] — 2026-12-10

Renamed to **openQCM TWIN**. GUI redesign and firmware 2.1.

### Added
- **Tare ΔF** (Ctrl+T) with reset; tare marker on the plot; CSV columns `Delta_Frequency_Tared_Hz` and `Tare_Hz`
- **Crystal order warning** — non-modal popup when the reference (QCM2) runs below the sensor (QCM1); only on steady signals, re-arms automatically
- **Dual-axis channel plot** — QCM1 (left) and QCM2 (right) in separate bands; the higher frequency is always on top
- **Temperature tab** with sub-tabs **Board** (MCP9808, min/max) and **Peltier (TEC)** (temperature, setpoint, current, status, error register, regulation on/off, setpoint apply + read-back)
- **Automatic TWIN detection** by Teensy USB VID and serial number; macOS system ports hidden; ports rescanned while disconnected
- openQCM brand theme, bundled Manrope and IBM Plex Mono fonts, header logo, connection and recording indicators
- Firmware: RGB status LED (pins 22/21/20), openQCM blue at start-up, `#RGB r,g,b`
- Firmware: `#TEC ON|OFF|?`; tagged TEC lines `T`, `I`, `E`, `S`, `R`

### Changed
- Channel naming follows the case labels: **QCM1 = sensor**, **QCM2 = reference**; ΔF = QCM1 − QCM2 computed in the GUI
- ΔF is the main (largest) plot
- Time axis uses the PC clock (was a sample counter with a wrong 0.5 s gate — the firmware gate is 1 s)
- Firmware: Peltier regulation **disabled at power-up** (MTD415T stays powered so temperature is still readable)
- Firmware: built at **150 MHz** (board runs much cooler)
- CSV: frequency columns renamed `QCM1_Sensor_Hz`, `QCM2_Reference_Hz`
- PyInstaller output renamed `openQCM_TWIN`; fonts and logo bundled

### Fixed
- Firmware: TEC polls and PC commands could read each other's replies; now a single request queue
- Firmware: MTD415T ignored back-to-back commands (lost current / setpoint readings); 30 ms gap between requests, 200 ms reply timeout
- Garbled TEC temperature lines are discarded in the GUI

---

## [2.0.0] — 2026-03-17

Complete rewrite from monolithic V1 to modular architecture.

### Added
- **Modular project structure** — separate modules for serial, data model, export, GUI components
- **Resizable sidebar** with sections: Serial Connection, Plot Controls, Measurement, Data
- **Tabbed interface** — QCM Monitoring tab (3 frequency graphs) and Temperature tab
- **Real-time CSV logger** with dedicated writer thread and `queue.Queue` for zero-impact recording
- **Save/Stop toggle** — button changes to "Stop Data" with red styling during active logging
- **Custom right-click context menu** — Auto-scale, Reset Zoom, Pan Mode, Select Mode (replaces pyqtgraph defaults)
- **Raw data scatter dots** (yellow, small) rendered behind averaged line curves (blue)
- **NonScientificAxis** — Y-axis displays plain integers, no scientific notation
- **OneDecimalAxis** — temperature Y-axis with 1 decimal place
- **Top bar branding** — app icon + "openQCM Double V2.0" / "Quartz Crystal Microbalance" aligned right
- **Application icon** support (taskbar + title bar) via `.ico` file
- **PyInstaller one-file build** — `openqcm_double.spec` with `_resource_path()` for bundled assets
- **Entry point** — `python run.py` or `python -m openqcm`
- **Package installer** — `setup.py` with `openqcm-double` console entry point
- **Dark theme** — consistent `#1e1e2e` background with `#89b4fa` accent colors

### Changed
- GUI framework from single-file layout to `QSplitter` + `QTabWidget` architecture
- Window default size from fullscreen to 1100×600 (min 900×500)
- Frequency plots show both raw scatter and moving-average line simultaneously
- Status bar shows only filename (not full path) during logging
- Stop logging resets status bar to "Connected" instead of showing saved count

### Fixed
- **Autoscale persistence** — removed `autoRange()` call that internally disabled continuous auto-range
- **Scientific notation on Y-axis** — custom `AxisItem` subclass with `enableAutoSIPrefix(False)` applied after axis attachment

---

## [1.0.0] — 2026-03-01

Initial release — monolithic single-file Python application.

### Features
- Serial connection to Teensy 4.0 via USB
- Real-time frequency plotting (Frequency #1, #2, Delta)
- Temperature monitoring (TEC + onboard)
- Basic pyqtgraph interface with default styling
