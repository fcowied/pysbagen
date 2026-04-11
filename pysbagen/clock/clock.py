"""Clock classes for timing."""

import time
from typing import Optional


class SystemClock:
    """System clock for real-time playback."""

    def __init__(self):
        """Initialize the system clock."""
        self._start_time = time.time()

    def get_time_ms(self) -> int:
        """Get current time in milliseconds since midnight.

        Returns:
            Current time in milliseconds
        """
        now = time.localtime()
        current_time = time.mktime(now)
        midnight = time.mktime((now.tm_year, now.tm_mon, now.tm_mday, 0, 0, 0, 0, 0, 0))
        return int((current_time - midnight) * 1000) % 86400000

    def elapsed_ms(self) -> int:
        """Get elapsed time since clock creation in milliseconds."""
        return int((time.time() - self._start_time) * 1000)


class PlaybackClock:
    """Playback clock for fast-forward or slow playback."""

    def __init__(self, speed_multiplier: float = 1.0):
        """Initialize the playback clock.

        Args:
            speed_multiplier: Speed multiplier (2.0 = 2x speed)
        """
        self._start_time = time.time()
        self._speed = speed_multiplier

    def get_time_ms(self) -> int:
        """Get simulated time in milliseconds."""
        elapsed = time.time() - self._start_time
        return int(elapsed * 1000 * self._speed)

    def elapsed_ms(self) -> int:
        """Get elapsed time in milliseconds."""
        return int((time.time() - self._start_time) * 1000)


class FixedClock:
    """Fixed clock for testing or static playback."""

    def __init__(self, time_ms: int = 0):
        """Initialize the fixed clock.

        Args:
            time_ms: Fixed time value in milliseconds
        """
        self._time_ms = time_ms

    def get_time_ms(self) -> int:
        """Get the fixed time in milliseconds."""
        return self._time_ms

    def elapsed_ms(self) -> int:
        """Get elapsed time (always 0 for fixed clock)."""
        return 0

    def set_time_ms(self, time_ms: int) -> None:
        """Set the fixed time.

        Args:
            time_ms: Time in milliseconds
        """
        self._time_ms = time_ms
