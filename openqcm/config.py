"""Application constants and configuration."""

# Serial
BAUDRATE = 9600
SERIAL_TIMEOUT = 1

# QCM acquisition
GATE_TIME = 1.0       # firmware gate: 500 x 2 ms = 1 s per sample (time axis uses the PC clock)
BUFFER_SIZE = 10      # circular buffer length for moving average

# TEC temperature limits
TEC_TEMP_MIN = 5.0    # °C
TEC_TEMP_MAX = 45.0   # °C
TEC_TEMP_DEFAULT = 25.0
TEC_TEMP_DECIMALS = 3
