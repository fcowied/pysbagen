"""Unit tests for Period class."""

import pytest

from pysbagen.core.period import Period, FadeMode
from pysbagen.core.voice_spec import Voice


def test_period_creation():
    """Test creating a period."""
    v0 = [Voice.off()]
    v1 = [Voice.off()]
    period = Period(start_time=0, end_time=60000, v0=v0, v1=v1)
    assert period.start_time == 0
    assert period.end_time == 60000


def test_period_duration_ms():
    """Test period duration calculation."""
    v0 = [Voice.off()]
    v1 = [Voice.off()]
    period = Period(start_time=0, end_time=60000, v0=v0, v1=v1)
    assert period.duration_ms() == 60000


def test_period_get_voice_at():
    """Test getting voice at specific time."""
    v0 = [Voice.binaural(200.0, 10.0, 100.0)]
    v1 = [Voice.binaural(200.0, 6.0, 100.0)]
    period = Period(start_time=0, end_time=60000, v0=v0, v1=v1)
    voice = period.get_voice_at(0)
    assert voice.res == pytest.approx(10.0, rel=1e-2)


def test_period_get_voices_at():
    """Test getting all voices at specific time."""
    v0 = [Voice.binaural(200.0, 10.0, 100.0), Voice.off()]
    v1 = [Voice.binaural(200.0, 6.0, 100.0), Voice.off()]
    period = Period(start_time=0, end_time=60000, v0=v0, v1=v1)
    voices = period.get_voices_at(30000)
    assert len(voices) == 2
