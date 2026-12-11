"""openQCM TWIN visual theme: brand palette, fonts, stylesheet, plot styling.

Palette and typefaces follow openqcm.com:
  night #10191e · ink #11212d · pa (brand blue) #0885B2 · ice #b9e9fb · paper #e9eef2
  Manrope (UI text) · IBM Plex Mono (numbers)
"""

import math
import os
import sys

import pyqtgraph as pg
from PyQt5.QtGui import QFont, QFontDatabase

# ---------------------------------------------------------------------------
# Assets
# ---------------------------------------------------------------------------

if hasattr(sys, "_MEIPASS"):
    ASSETS_DIR = os.path.join(sys._MEIPASS, "openqcm", "gui", "assets")
else:
    ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")

FONTS_DIR = os.path.join(ASSETS_DIR, "fonts")
ICON_PATH = os.path.join(ASSETS_DIR, "openqcm.ico")
LOGO_PATH = os.path.join(ASSETS_DIR, "logo-openqcm-white.png")

UI_FONT = "Manrope"
MONO_FONT = "IBM Plex Mono"

# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------

BG = "#0b1317"          # window background (darker than night)
SURFACE = "#10191e"     # night: sidebar, header, status bar
PANEL = "#132830"       # cards and plot panels
PANEL_HI = "#183442"    # hover
BORDER = "#1f3a46"
TEXT = "#e9eef2"        # paper
TEXT_DIM = "#8fa9af"
TEXT_MUTED = "#526875"
ACCENT = "#0885B2"      # openQCM brand blue
ACCENT_HI = "#0a9bd0"
ICE = "#b9e9fb"

GOOD = "#5fd38d"
BAD = "#ef5b5b"
WARN = "#f2c14e"

# Data series
# Channel naming follows the case labels:
#   QCM1 = sensor    (firmware channel 0, Teensy pin 6, PCB "REF IN")
#   QCM2 = reference (firmware channel 1, Teensy pin 9, PCB "SENS IN")
# Colours follow the role: sensor amber, reference blue.
COLOR_F1 = "#f2a65a"    # QCM1 sensor
COLOR_F2 = "#38b6e8"    # QCM2 reference
COLOR_DF = ICE          # Delta frequency
COLOR_RAW = "#6f8790"   # raw sample dots
COLOR_ONBOARD = "#f2a65a"
COLOR_TEC = "#38b6e8"

# Curves are drawn 1 px wide (cosmetic pen). Qt strokes wider lines through a
# much slower path: with 3600 points a 2 px antialiased curve took ~1.5 s per
# redraw on a Retina screen, against ~15 ms at 1 px, and every pan, zoom and
# new sample redraws all curves.
PEN_F1 = pg.mkPen(color=COLOR_F1, width=1)
PEN_F2 = pg.mkPen(color=COLOR_F2, width=1)
PEN_DF = pg.mkPen(color=COLOR_DF, width=1)
PEN_ONBOARD = pg.mkPen(color=COLOR_ONBOARD, width=1)
PEN_TEC = pg.mkPen(color=COLOR_TEC, width=1)
SYMBOL_RAW = {"symbol": "o", "symbolSize": 3, "symbolBrush": COLOR_RAW, "symbolPen": None}


def load_fonts():
    """Register bundled fonts. Call once, after QApplication is created."""
    if os.path.isdir(FONTS_DIR):
        for name in sorted(os.listdir(FONTS_DIR)):
            if name.lower().endswith(".ttf"):
                QFontDatabase.addApplicationFont(os.path.join(FONTS_DIR, name))
    font = QFont(UI_FONT)
    font.setPointSizeF(10.5 if sys.platform != "darwin" else 13)
    font.setStyleHint(QFont.SansSerif)
    return font


def mono_font(pixel_size, weight=QFont.Normal):
    font = QFont(MONO_FONT)
    font.setStyleHint(QFont.Monospace)
    font.setPixelSize(pixel_size)
    font.setWeight(weight)
    return font


# ---------------------------------------------------------------------------
# Stylesheet
# ---------------------------------------------------------------------------

STYLESHEET = f"""
QMainWindow, QWidget {{
    background-color: {BG};
    color: {TEXT};
    font-family: "{UI_FONT}";
    font-size: 13px;
}}
QToolTip {{
    background-color: {PANEL};
    color: {TEXT};
    border: 1px solid {BORDER};
    padding: 6px;
}}

/* --- Header / sidebar / status bar --- */
QWidget#header {{
    background-color: {SURFACE};
    border-bottom: 1px solid {BORDER};
}}
QWidget#sidebar {{
    background-color: {SURFACE};
}}
/* The sidebar scrolls when the window is too short for it */
QScrollArea#sidebar_scroll {{
    background-color: {SURFACE};
    border: none;
    border-right: 1px solid {BORDER};
}}
QScrollArea#sidebar_scroll > QWidget#qt_scrollarea_viewport {{
    background-color: {SURFACE};
}}
QScrollArea#sidebar_scroll QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px 1px 2px 0;
}}
QScrollArea#sidebar_scroll QScrollBar::handle:vertical {{
    background: {BORDER};
    border-radius: 3px;
    min-height: 30px;
}}
QScrollArea#sidebar_scroll QScrollBar::handle:vertical:hover {{
    background: {TEXT_MUTED};
}}
QScrollArea#sidebar_scroll QScrollBar::add-line:vertical,
QScrollArea#sidebar_scroll QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollArea#sidebar_scroll QScrollBar::add-page:vertical,
QScrollArea#sidebar_scroll QScrollBar::sub-page:vertical {{
    background: none;
}}
QWidget#status_bar {{
    background-color: {SURFACE};
    border-top: 1px solid {BORDER};
}}
QLabel#product_name {{
    color: {TEXT};
    font-size: 16px;
    font-weight: 700;
    letter-spacing: 0.5px;
    background: transparent;
}}
QLabel#product_sub {{
    color: {TEXT_DIM};
    font-size: 11px;
    background: transparent;
}}

/* --- Pills (header status) --- */
QLabel#pill {{
    background-color: {PANEL};
    color: {TEXT_DIM};
    border: 1px solid {BORDER};
    border-radius: 12px;
    padding: 3px 12px;
    font-size: 12px;
}}
QLabel#pill[state="ok"] {{
    color: {GOOD};
    border-color: #2b5a43;
}}
QLabel#pill[state="rec"] {{
    color: {BAD};
    border-color: #6b2a2a;
}}

/* --- Section labels --- */
QLabel#section_label {{
    color: {TEXT_MUTED};
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.2px;
    padding: 14px 0 6px 0;
    background: transparent;
}}

/* --- Readout cards --- */
QFrame#card {{
    background-color: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QLabel#card_title {{
    color: {TEXT_DIM};
    font-size: 12px;
    font-weight: 600;
    background: transparent;
}}
QLabel#card_unit {{
    color: {TEXT_MUTED};
    font-size: 12px;
    background: transparent;
}}
QLabel#card_value {{
    color: {TEXT};
    background: transparent;
    font-family: "{MONO_FONT}";
    font-size: 21px;
    font-weight: 500;
}}
QLabel#card_value[big="true"] {{
    font-size: 30px;
}}
QLabel#card_value[dim="true"] {{
    color: {TEXT_MUTED};
    font-family: "{UI_FONT}";
    font-size: 15px;
}}
QLabel#card_note {{
    color: {TEXT_MUTED};
    font-size: 11px;
    background: transparent;
}}

/* --- Buttons --- */
QPushButton {{
    background-color: {PANEL};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 7px;
    padding: 7px 14px;
    min-height: 20px;
    font-weight: 600;
}}
QPushButton:hover {{
    background-color: {PANEL_HI};
    border-color: {ACCENT};
}}
QPushButton:pressed {{
    background-color: {ACCENT};
}}
QPushButton:disabled {{
    color: {TEXT_MUTED};
    border-color: {BORDER};
    background-color: {SURFACE};
}}
QPushButton#primary {{
    background-color: {ACCENT};
    border-color: {ACCENT};
    color: white;
}}
QPushButton#primary:hover {{
    background-color: {ACCENT_HI};
}}
QPushButton#primary[connected="true"] {{
    background-color: {PANEL};
    border-color: {BORDER};
    color: {TEXT};
}}
QPushButton#record {{
    background-color: {PANEL};
    color: {TEXT};
}}
QPushButton#record[recording="true"] {{
    background-color: #3a1618;
    border-color: {BAD};
    color: #ffb3b3;
}}
QPushButton#toggle:checked {{
    background-color: #0d3a4d;
    border-color: {ACCENT};
    color: {ICE};
}}
QPushButton#icon_btn {{
    padding: 7px 10px;
    min-width: 18px;
}}

/* --- Inputs --- */
QComboBox {{
    background-color: {PANEL};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 7px;
    padding: 6px 10px;
    min-height: 20px;
}}
QComboBox:disabled {{
    color: {TEXT_DIM};
}}
QComboBox::drop-down {{
    border: none;
    width: 22px;
}}
QComboBox QAbstractItemView {{
    background-color: {PANEL};
    color: {TEXT};
    selection-background-color: {ACCENT};
    selection-color: white;
    border: 1px solid {BORDER};
    outline: none;
}}
QDoubleSpinBox {{
    background-color: {PANEL};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 7px;
    padding: 6px 8px;
    font-family: "{MONO_FONT}";
}}
QDoubleSpinBox:disabled {{
    color: {TEXT_MUTED};
}}

/* --- Tabs --- */
QTabWidget::pane {{
    border: none;
    background: {BG};
}}
QTabWidget::tab-bar {{
    alignment: left;
}}
QTabBar {{
    background: transparent;
}}
QTabBar::tab {{
    background: transparent;
    color: {TEXT_DIM};
    padding: 10px 6px;
    margin-right: 22px;
    min-width: 40px;
    border: none;
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{
    color: {TEXT};
    border-bottom: 2px solid {ACCENT};
}}
QTabBar::tab:hover {{
    color: {TEXT};
}}

/* --- Secondary tabs (Temperature: Board / Peltier) --- */
QTabWidget#subtabs QTabBar::tab {{
    padding: 6px 4px;
    margin-right: 18px;
    font-size: 12px;
    color: {TEXT_MUTED};
}}
QTabWidget#subtabs QTabBar::tab:selected {{
    color: {TEXT};
    border-bottom: 2px solid {ICE};
}}

/* --- Misc labels --- */
QLabel {{
    background: transparent;
}}
QLabel#muted {{
    color: {TEXT_MUTED};
    font-size: 12px;
}}
QLabel#status_text {{
    color: {TEXT_DIM};
    font-size: 12px;
}}
QLabel#status_mono {{
    color: {TEXT_DIM};
    font-size: 12px;
    font-family: "{MONO_FONT}";
}}

/* --- Plot frame --- */
QFrame#plot_frame {{
    background-color: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}

/* --- Splitter --- */
QSplitter::handle:horizontal {{
    background-color: {BORDER};
    width: 1px;
}}
QSplitter::handle:horizontal:hover {{
    background-color: {ACCENT};
}}

/* --- Menus --- */
QMenu {{
    background-color: {PANEL};
    color: {TEXT};
    border: 1px solid {BORDER};
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 18px;
    border-radius: 4px;
}}
QMenu::item:selected {{
    background-color: {ACCENT};
    color: white;
}}
QMenu::separator {{
    height: 1px;
    background: {BORDER};
    margin: 4px 8px;
}}

QMessageBox {{
    background-color: {SURFACE};
}}
"""


# ---------------------------------------------------------------------------
# Number formatting
# ---------------------------------------------------------------------------

def group_thousands(text):
    """'5000012.3' -> '5 000 012.3' (space as thousands separator)."""
    sign = ""
    if text.startswith("-"):
        sign, text = "-", text[1:]
    if "." in text:
        whole, frac = text.split(".", 1)
        frac = "." + frac
    else:
        whole, frac = text, ""
    groups = []
    while len(whole) > 3:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    groups.insert(0, whole)
    return sign + " ".join(groups) + frac


def format_freq(value, decimals=1):
    # Typographic minus: same width as digits in IBM Plex Mono
    return group_thousands(f"{value:.{decimals}f}").replace("-", "\u2212")


def format_elapsed(seconds):
    seconds = max(0, int(round(seconds)))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


# ---------------------------------------------------------------------------
# Custom axes
# ---------------------------------------------------------------------------

class ValueAxis(pg.AxisItem):
    """Plain numbers, thousands grouped, decimals chosen from tick spacing.

    Never uses scientific notation or SI prefixes: a QCM user needs to read
    5 000 012 Hz, not 5.000012 MHz.
    """

    def tickStrings(self, values, scale, spacing):
        if spacing <= 0:
            decimals = 0
        else:
            decimals = max(0, min(4, int(math.ceil(-math.log10(spacing)))))
        return [group_thousands(f"{v * scale:.{decimals}f}") for v in values]


class TimeAxis(pg.AxisItem):
    """Elapsed time: seconds below 2 minutes, then m:ss, then h:mm:ss."""

    def tickStrings(self, values, scale, spacing):
        span = (max(values) - min(values)) if values else 0
        out = []
        for v in values:
            if span < 120 and abs(v) < 120:
                dec = 0 if spacing >= 1 else min(3, int(math.ceil(-math.log10(spacing))))
                out.append(f"{v:.{dec}f} s")
            else:
                out.append(format_elapsed(v))
        return out


# ---------------------------------------------------------------------------
# Plot configuration
# ---------------------------------------------------------------------------

def configure_plot_widget(pw, left_label="", show_time_label=True):
    """Apply the openQCM TWIN look to a pyqtgraph PlotWidget."""
    pw.setAxisItems({"left": ValueAxis(orientation="left"),
                     "bottom": TimeAxis(orientation="bottom")})
    tick_font = mono_font(11)
    for name in ("left", "bottom"):
        axis = pw.getAxis(name)
        axis.enableAutoSIPrefix(False)
        axis.setPen(pg.mkPen(color=BORDER))
        axis.setTextPen(pg.mkPen(color=TEXT_DIM))
        axis.setStyle(tickFont=tick_font, tickLength=-5)
    pw.getAxis("left").setWidth(108)  # fits "5 004 750.0" plus the axis label

    pw.setBackground(PANEL)
    label_style = {"color": TEXT_DIM, "font-size": "12px"}
    pw.setLabel("left", left_label, **label_style)
    if show_time_label:
        pw.setLabel("bottom", "Elapsed time", **label_style)
    pw.showGrid(x=True, y=True, alpha=0.12)

    plot_item = pw.getPlotItem()
    plot_item.setDownsampling(auto=True, mode="peak")
    plot_item.setClipToView(True)
    plot_item.hideButtons()

    _install_context_menu(pw)


def _install_context_menu(pw):
    """Replace pyqtgraph's default right-click menu with a short one."""
    from PyQt5 import QtCore, QtWidgets

    plot_item = pw.getPlotItem()
    plot_item.setMenuEnabled(False)
    plot_item.getViewBox().setMenuEnabled(False)

    def on_right_click(event):
        if event.button() != QtCore.Qt.RightButton:
            return
        menu = QtWidgets.QMenu()
        act_autoscale = menu.addAction("Auto-scale")
        act_reset = menu.addAction("Reset zoom")
        menu.addSeparator()
        act_pan = menu.addAction("Pan mode")
        act_select = menu.addAction("Zoom-to-box mode")

        pos = event.screenPos()
        action = menu.exec_(QtCore.QPoint(int(pos.x()), int(pos.y())))
        extra = getattr(pw, "extra_viewboxes", [])  # e.g. a right-axis ViewBox
        if action == act_autoscale:
            if hasattr(pw, "autoscale_callback"):
                pw.autoscale_callback()
            else:
                pw.enableAutoRange()
                for vb in extra:
                    vb.enableAutoRange()
        elif action == act_reset:
            if hasattr(pw, "reset_callback"):
                pw.reset_callback()
            else:
                pw.getViewBox().autoRange()
                for vb in extra:
                    vb.autoRange()
        elif action == act_pan:
            pw.getViewBox().setMouseMode(pg.ViewBox.PanMode)
        elif action == act_select:
            pw.getViewBox().setMouseMode(pg.ViewBox.RectMode)
        event.accept()

    plot_item.scene().sigMouseClicked.connect(on_right_click)
