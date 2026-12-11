"""QCM data model with circular-buffer averaging.

Series are kept in growing numpy arrays (capacity doubles when full), so a new
sample is one array write and the plots get array views with no copy and no
list-to-array conversion.
"""

from datetime import datetime

import numpy as np

from .config import BUFFER_SIZE

_KEYS = ("freq1", "freq2", "diff")


class Series:
    """Append-only float64 series backed by a growing numpy array."""

    def __init__(self, capacity=4096):
        self._buf = np.empty(capacity, dtype=np.float64)
        self._n = 0

    def append(self, value):
        if self._n == self._buf.size:
            grown = np.empty(self._buf.size * 2, dtype=np.float64)
            grown[:self._n] = self._buf[:self._n]
            self._buf = grown
        self._buf[self._n] = value
        self._n += 1

    def clear(self):
        self._n = 0

    @property
    def data(self):
        """View of the valid samples (no copy). Do not keep it across appends."""
        return self._buf[:self._n]

    def __len__(self):
        return self._n


class QCMData:
    """Stores raw and averaged frequency data for both channels.

    The time axis is the real elapsed time since the first sample (from the
    PC clock), so it stays correct whatever gate time the firmware uses.

    ``time``, ``raw[key]`` and ``avg[key]`` are numpy views of the samples
    received so far.
    """

    def __init__(self, buffer_size=BUFFER_SIZE):
        self.buffer_size = buffer_size
        self._t = Series()
        self._raw = {k: Series() for k in _KEYS}
        self._avg = {k: Series() for k in _KEYS}
        self.reset()

    def reset(self):
        """Clear all data and reinitialise buffers."""
        self.t0 = None
        self.last_timestamp = None   # absolute datetime of the last sample
        self._t.clear()
        for k in _KEYS:
            self._raw[k].clear()
            self._avg[k].clear()

        self._buffer = {k: [0.0] * self.buffer_size for k in _KEYS}
        self._buf_idx = 0
        self._initialised = False

    # --- Views ---

    @property
    def time(self):
        return self._t.data

    @property
    def raw(self):
        return {k: s.data for k, s in self._raw.items()}

    @property
    def avg(self):
        return {k: s.data for k, s in self._avg.items()}

    def __len__(self):
        return len(self._t)

    # --- Acquisition ---

    def elapsed(self, now=None):
        """Seconds since the first sample (starts the clock if needed)."""
        if now is None:
            now = datetime.now()
        if self.t0 is None:
            self.t0 = now
        return (now - self.t0).total_seconds()

    def add_sample(self, freq1, freq2, diff):
        """Add a new sample, update buffers, return raw and averaged values."""
        values = {"freq1": freq1, "freq2": freq2, "diff": diff}
        if not self._initialised:
            for key, val in values.items():
                self._buffer[key] = [val] * self.buffer_size
            self._initialised = True
            self._buf_idx = 0
        else:
            for key, val in values.items():
                self._buffer[key][self._buf_idx] = val
            self._buf_idx = (self._buf_idx + 1) % self.buffer_size

        now = datetime.now()
        self.last_timestamp = now
        self._t.append(self.elapsed(now))

        avgs = {}
        for key, val in values.items():
            self._raw[key].append(val)
            avgs[key] = sum(self._buffer[key]) / self.buffer_size
            self._avg[key].append(avgs[key])

        return freq1, freq2, diff, avgs["freq1"], avgs["freq2"], avgs["diff"]

    def is_settled(self, key, tolerance_hz):
        """True if the last *buffer_size* raw samples of *key* span < tolerance.

        False while the buffer is still filling or the signal is changing
        (e.g. a crystal being plugged or unplugged).
        """
        values = self._raw[key].data[-self.buffer_size:]
        if len(values) < self.buffer_size:
            return False
        return float(values.max() - values.min()) < tolerance_hz

    @property
    def sample_rate(self):
        """Samples per second over the last few samples (0 if unknown)."""
        t = self._t.data
        if len(t) < 3:
            return 0.0
        n = min(10, len(t) - 1)
        dt = t[-1] - t[-1 - n]
        return n / dt if dt > 0 else 0.0
