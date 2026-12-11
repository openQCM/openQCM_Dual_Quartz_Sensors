"""QCM monitoring tab.

Layout:
  - ΔF (QCM1 − QCM2): the main measurement, large plot on top.
  - QCM1 (sensor, left axis) and QCM2 (reference, right axis) together in a
    smaller dual-axis plot below, so common-mode and sensor-only changes are
    easy to tell apart.

Mouse on the dual-axis plot: pan, wheel and zoom-to-box inside the plot move
both curves together (QCM2 follows QCM1 proportionally, each on its own
scale). Wheel or drag on the left axis acts on QCM1 only, on the right axis
on QCM2 only, to line the two curves up by hand.

Data keys: freq1 = QCM1 = firmware channel 0 (pin 6),
           freq2 = QCM2 = firmware channel 1 (pin 9),
           diff  = QCM1 − QCM2 = sensor − reference (computed in the GUI).
"""

import numpy as np
import pyqtgraph as pg
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QFrame

from .style import (
    PEN_F1, PEN_F2, PEN_DF, SYMBOL_RAW, ACCENT_HI, BORDER, COLOR_F1, COLOR_F2,
    ValueAxis, mono_font, configure_plot_widget,
)

TARE_COLOR = ACCENT_HI
RIGHT_AXIS_WIDTH = 128   # same on both plots, so the time axes line up

# Dual-axis plot: each curve gets its own horizontal band, with a gap between,
# so the two curves never overlap. The channel with the HIGHER frequency goes
# in the upper band, whichever it is (an inverted crystal pair is then visible
# at a glance). Fractions of plot height.
UPPER_BAND = (0.55, 0.95)
LOWER_BAND = (0.05, 0.45)
ORDER_HYSTERESIS_HZ = 2.0  # swap bands only when the order flips by more than this
MIN_SPAN_HZ = 2.0          # avoid zooming into pure noise on a flat signal


def band_range(arrays, band):
    """Y range that places the values of *arrays* inside *band* (fractions of the view)."""
    lo = min(float(np.min(a)) for a in arrays)
    hi = max(float(np.max(a)) for a in arrays)
    span = max(hi - lo, MIN_SPAN_HZ)
    mid = (lo + hi) / 2.0
    lo, hi = mid - span / 2.0, mid + span / 2.0
    view = span / (band[1] - band[0])
    ymin = lo - band[0] * view
    return ymin, ymin + view


class AxisAwareViewBox(pg.ViewBox):
    """ViewBox that knows whether the current wheel/drag came from an axis.

    pyqtgraph forwards wheel and drag events on an axis to its ViewBox with
    *axis* set; inside the plot area *axis* is None.
    """

    axis_event = False

    def wheelEvent(self, ev, axis=None):
        self.axis_event = axis is not None
        try:
            super().wheelEvent(ev, axis)
        finally:
            self.axis_event = False

    def mouseDragEvent(self, ev, axis=None):
        self.axis_event = axis is not None
        try:
            super().mouseDragEvent(ev, axis)
        finally:
            self.axis_event = False


def plot_frame(pw):
    """Wrap a PlotWidget in a rounded panel."""
    frame = QFrame()
    frame.setObjectName("plot_frame")
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(6, 8, 10, 4)
    lay.addWidget(pw)
    return frame


class QCMTab(QWidget):
    """Large ΔF plot, plus a smaller dual-axis plot of QCM1 and QCM2."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(10)
        self._raw_visible = False
        self._tare_line = None

        # --- ΔF: main plot ---
        self.df_plot = pg.PlotWidget()
        configure_plot_widget(self.df_plot, left_label="ΔF  QCM1 − QCM2  (Hz)",
                              show_time_label=False)
        self.df_raw = self.df_plot.plot(pen=None, **SYMBOL_RAW)
        self.df_raw.setZValue(-1)
        self.df_raw.setVisible(False)
        self.df_curve = self.df_plot.plot(pen=PEN_DF, antialias=True)
        # Empty right axis: same width as the QCM2 axis below -> aligned time axes
        df_pi = self.df_plot.getPlotItem()
        df_pi.showAxis("right")
        spacer = df_pi.getAxis("right")
        spacer.setStyle(showValues=False, tickLength=0)
        spacer.setPen(pg.mkPen(None))
        spacer.setWidth(RIGHT_AXIS_WIDTH)
        layout.addWidget(plot_frame(self.df_plot), stretch=3)

        # --- QCM1 (left axis) + QCM2 (right axis) ---
        self.ch_plot = pg.PlotWidget(viewBox=AxisAwareViewBox())
        configure_plot_widget(self.ch_plot, left_label="QCM1  sensor  (Hz)")
        self.ch_plot.setXLink(self.df_plot)
        pi = self.ch_plot.getPlotItem()
        pi.getAxis("left").setLabel("QCM1  sensor  (Hz)", color=COLOR_F1)
        pi.getAxis("left").setTextPen(pg.mkPen(color=COLOR_F1))

        # Right axis + second ViewBox for QCM2. It sits *under* the PlotItem,
        # so all mouse events in the plot area reach QCM1's ViewBox; QCM2
        # follows it through _follow_y (and gets its own events via the axis).
        right = ValueAxis(orientation="right")
        pi.setAxisItems({"right": right})
        pi.showAxis("right")
        right.enableAutoSIPrefix(False)
        right.setPen(pg.mkPen(color=BORDER))
        right.setTextPen(pg.mkPen(color=COLOR_F2))
        right.setStyle(tickFont=mono_font(11), tickLength=-5)
        right.setWidth(RIGHT_AXIS_WIDTH)
        right.setLabel("QCM2  reference  (Hz)", color=COLOR_F2)

        self.ref_vb = pg.ViewBox()
        self.ref_vb.setMenuEnabled(False)
        pi.scene().addItem(self.ref_vb)
        right.linkToView(self.ref_vb)
        self.ref_vb.setXLink(pi.vb)
        pi.vb.sigResized.connect(self._sync_views)
        self.ch_plot.extra_viewboxes = [self.ref_vb]  # used by the context menu

        self.sens_raw = self.ch_plot.plot(pen=None, **SYMBOL_RAW)
        self.sens_raw.setZValue(-1)
        self.sens_raw.setVisible(False)
        self.sens_curve = self.ch_plot.plot(pen=PEN_F1, antialias=True)

        self.ref_raw = pg.PlotDataItem(pen=None, **SYMBOL_RAW)
        self.ref_raw.setVisible(False)
        self.ref_curve = pg.PlotDataItem(pen=PEN_F2, antialias=True)
        for item in (self.ref_raw, self.ref_curve):
            item.setDownsampling(auto=True, method="peak")
            item.setClipToView(True)
            self.ref_vb.addItem(item)

        # No legend: the axis titles are coloured like their curves, and the
        # two curves sit in separate bands (reference on top, sensor below).

        layout.addWidget(plot_frame(self.ch_plot), stretch=2)

        # Band auto-scaling (replaces pyqtgraph's Y auto-range on this plot)
        self._band_auto = True
        pi.vb.enableAutoRange(axis="y", enable=False)
        self.ref_vb.enableAutoRange(axis="y", enable=False)
        pi.vb.sigRangeChangedManually.connect(self._stop_band_auto)
        self.ref_vb.sigRangeChangedManually.connect(self._stop_band_auto)
        self.ch_plot.autoscale_callback = self.autoscale  # context menu "Auto-scale"
        self.ch_plot.reset_callback = self.autoscale      # context menu "Reset zoom"

        # QCM2 Y follows QCM1 Y proportionally (see module docstring)
        self._syncing = False
        self._prev_y = tuple(pi.vb.viewRange()[1])
        pi.vb.sigYRangeChanged.connect(self._follow_y)
        self._last = None
        self._ref_on_top = True   # QCM2 (reference) currently in the upper band

        # Kept for callers that link other plots to the QCM time axis
        self.graphs = [self.df_plot, self.ch_plot]

    def _follow_y(self, vb, y_range):
        """Apply QCM1's Y pan/zoom to QCM2, in proportion to each view.

        The change is expressed as fractions of QCM1's previous view and
        applied to QCM2's view, so both curves move and zoom as one plot.
        Skipped for band auto-scaling (sets both views itself) and for
        wheel/drag on the left axis (QCM1 only).
        """
        old, self._prev_y = self._prev_y, tuple(y_range)
        if self._syncing or vb.axis_event:
            return
        span = old[1] - old[0]
        if span <= 0:
            return
        f0 = (y_range[0] - old[0]) / span
        f1 = (y_range[1] - old[0]) / span
        r0, r1 = self.ref_vb.viewRange()[1]
        rs = r1 - r0
        self._syncing = True
        try:
            self.ref_vb.setYRange(r0 + f0 * rs, r0 + f1 * rs, padding=0)
        finally:
            self._syncing = False

    def _sync_views(self):
        vb = self.ch_plot.getPlotItem().vb
        self.ref_vb.setGeometry(vb.sceneBoundingRect())
        self.ref_vb.linkedViewChanged(vb, self.ref_vb.XAxis)

    # ------------------------------------------------------------ Data

    def set_raw_visible(self, visible):
        self._raw_visible = visible
        for c in (self.df_raw, self.sens_raw, self.ref_raw):
            c.setVisible(visible)
        if visible and self._last is not None:
            self._update_raw(*self._last)
        self._apply_bands()

    def update_plots(self, time, raw, avg, tare=0.0):
        """Redraw all curves. *tare* is subtracted from the ΔF series.

        *time*, *raw[key]* and *avg[key]* are numpy arrays (views of the
        data model); they are handed to pyqtgraph without copying.
        """
        df_avg = avg["diff"] - tare if tare else avg["diff"]
        self.df_curve.setData(time, df_avg)
        self.sens_curve.setData(time, avg["freq1"])
        self.ref_curve.setData(time, avg["freq2"])
        self._last = (time, raw, avg, tare)
        self._apply_bands()
        # Raw scatter is costly: only fed while it is shown
        if self._raw_visible:
            self._update_raw(time, raw, avg, tare)

    def _update_raw(self, time, raw, avg, tare):
        df_raw = raw["diff"] - tare if tare else raw["diff"]
        self.df_raw.setData(time, df_raw)
        self.sens_raw.setData(time, raw["freq1"])
        self.ref_raw.setData(time, raw["freq2"])

    def set_tare_marker(self, t):
        """Vertical dashed line on the ΔF plot where the tare was taken."""
        if self._tare_line is not None:
            self.df_plot.removeItem(self._tare_line)
            self._tare_line = None
        if t is not None:
            self._tare_line = pg.InfiniteLine(
                pos=t, angle=90,
                pen=pg.mkPen(color=TARE_COLOR, width=1, style=Qt.DashLine),
                label="tare", labelOpts={"position": 0.92, "color": TARE_COLOR},
            )
            self.df_plot.addItem(self._tare_line)

    def _stop_band_auto(self, *args):
        self._band_auto = False

    def _apply_bands(self):
        if not self._band_auto or self._last is None:
            return
        _time, raw, avg, _tare = self._last
        if len(avg["freq1"]) == 0:
            return
        sens, ref = [avg["freq1"]], [avg["freq2"]]
        if self._raw_visible:
            sens.append(raw["freq1"])
            ref.append(raw["freq2"])
        # Higher frequency on top, with hysteresis to avoid flicker
        d = avg["freq2"][-1] - avg["freq1"][-1]   # reference − sensor
        if self._ref_on_top and d < -ORDER_HYSTERESIS_HZ:
            self._ref_on_top = False
        elif not self._ref_on_top and d > ORDER_HYSTERESIS_HZ:
            self._ref_on_top = True
        ref_band, sens_band = ((UPPER_BAND, LOWER_BAND) if self._ref_on_top
                               else (LOWER_BAND, UPPER_BAND))
        self._syncing = True
        try:
            self.ch_plot.getPlotItem().vb.setYRange(*band_range(sens, sens_band), padding=0)
            self.ref_vb.setYRange(*band_range(ref, ref_band), padding=0)
        finally:
            self._syncing = False

    def autoscale(self):
        self.df_plot.enableAutoRange()
        self.ch_plot.enableAutoRange(axis="x")
        self._band_auto = True
        self._apply_bands()

    def clear(self):
        for c in (self.df_curve, self.df_raw, self.sens_curve, self.sens_raw,
                  self.ref_curve, self.ref_raw):
            c.setData([], [])
        self._last = None
        self._ref_on_top = True   # QCM2 (reference) currently in the upper band
        self._band_auto = True
        self.set_tare_marker(None)
