"""QCM data model with circular-buffer averaging."""

from datetime import datetime

from .config import BUFFER_SIZE


class QCMData:
    """Stores raw and averaged frequency data for both channels.

    The time axis is the real elapsed time since the first sample (from the
    PC clock), so it stays correct whatever gate time the firmware uses.
    """

    def __init__(self, buffer_size=BUFFER_SIZE):
        self.buffer_size = buffer_size
        self.reset()

    def reset(self):
        """Clear all data and reinitialise buffers."""
        self.t0 = None
        self.time = []
        self.timestamps = []  # absolute datetime for each sample
        self.raw = {"freq1": [], "freq2": [], "diff": []}
        self.avg = {"freq1": [], "freq2": [], "diff": []}

        self._buffer = {
            "freq1": [0.0] * self.buffer_size,
            "freq2": [0.0] * self.buffer_size,
            "diff": [0.0] * self.buffer_size,
        }
        self._buf_idx = 0
        self._initialised = False

    def elapsed(self, now=None):
        """Seconds since the first sample (starts the clock if needed)."""
        if now is None:
            now = datetime.now()
        if self.t0 is None:
            self.t0 = now
        return (now - self.t0).total_seconds()

    def add_sample(self, freq1, freq2, diff):
        """Add a new sample, update buffers, return raw and averaged values."""
        if not self._initialised:
            for key, val in [("freq1", freq1), ("freq2", freq2), ("diff", diff)]:
                self._buffer[key] = [val] * self.buffer_size
            self._initialised = True
            self._buf_idx = 0
        else:
            self._buffer["freq1"][self._buf_idx] = freq1
            self._buffer["freq2"][self._buf_idx] = freq2
            self._buffer["diff"][self._buf_idx] = diff
            self._buf_idx = (self._buf_idx + 1) % self.buffer_size

        now = datetime.now()
        self.timestamps.append(now)
        self.time.append(self.elapsed(now))

        self.raw["freq1"].append(freq1)
        self.raw["freq2"].append(freq2)
        self.raw["diff"].append(diff)

        avg1 = sum(self._buffer["freq1"]) / self.buffer_size
        avg2 = sum(self._buffer["freq2"]) / self.buffer_size
        avg_d = sum(self._buffer["diff"]) / self.buffer_size
        self.avg["freq1"].append(avg1)
        self.avg["freq2"].append(avg2)
        self.avg["diff"].append(avg_d)

        return freq1, freq2, diff, avg1, avg2, avg_d

    def is_settled(self, key, tolerance_hz):
        """True if the last *buffer_size* raw samples of *key* span < tolerance.

        False while the buffer is still filling or the signal is changing
        (e.g. a crystal being plugged or unplugged).
        """
        values = self.raw[key][-self.buffer_size:]
        if len(values) < self.buffer_size:
            return False
        return max(values) - min(values) < tolerance_hz

    @property
    def sample_rate(self):
        """Samples per second over the last few samples (0 if unknown)."""
        if len(self.time) < 3:
            return 0.0
        n = min(10, len(self.time) - 1)
        dt = self.time[-1] - self.time[-1 - n]
        return n / dt if dt > 0 else 0.0
