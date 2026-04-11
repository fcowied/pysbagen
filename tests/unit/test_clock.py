"""Unit tests for Clock classes."""

import pytest
import time

from pysbagen.clock.clock import SystemClock, PlaybackClock, FixedClock


def test_system_clock_get_time_ms():
    """Test getting system time in ms."""
    clock = SystemClock()
    t = clock.get_time_ms()
    assert isinstance(t, int)
    assert 0 <= t < 86400000


def test_system_clock_elapsed_ms():
    """Test elapsed time."""
    clock = SystemClock()
    time.sleep(0.01)
    elapsed = clock.elapsed_ms()
    assert elapsed >= 10


def test_playback_clock_initialization():
    """Test playback clock initialization."""
    clock = PlaybackClock(speed_multiplier=2.0)
    assert clock._speed == 2.0


def test_playback_clock_time_ms():
    """Test getting time in ms."""
    clock = PlaybackClock(speed_multiplier=1.0)
    time.sleep(0.01)
    t = clock.get_time_ms()
    assert t >= 10


def test_playback_clock_elapsed_ms():
    """Test elapsed ms."""
    clock = PlaybackClock()
    time.sleep(0.01)
    elapsed = clock.elapsed_ms()
    assert elapsed >= 10


def test_fixed_clock():
    """Test fixed clock."""
    clock = FixedClock(12345)
    assert clock.get_time_ms() == 12345
    assert clock.elapsed_ms() == 0


def test_fixed_clock_set_time_ms():
    """Test setting time on fixed clock."""
    clock = FixedClock(1000)
    clock.set_time_ms(2000)
    assert clock.get_time_ms() == 2000
