"""Unit tests for Timeline class."""

import pytest
import numpy as np

from pysbagen.core.sequence import Sequence
from pysbagen.core.period import Period
from pysbagen.core.timeline import Timeline
from pysbagen.core.voice_spec import Voice, VoiceType
from pysbagen.clock.clock import FixedClock


@pytest.fixture
def simple_sequence():
    """Create a simple test sequence."""
    voice = Voice.binaural(200, 10, 100)
    period = Period(
        start_time=0,
        end_time=60000,
        v0=[voice],
        v1=[voice],
    )
    return Sequence(periods=[period])


def test_timeline_creation(simple_sequence):
    """Test creating a timeline."""
    clock = FixedClock(0)
    timeline = Timeline(simple_sequence, clock)
    assert timeline.sequence is simple_sequence
    assert timeline.current_time == 0


def test_timeline_get_voices(simple_sequence):
    """Test getting voices at a time."""
    clock = FixedClock(0)
    timeline = Timeline(simple_sequence, clock)
    voices = timeline.get_voices_at(1000)
    assert len(voices) >= 1
    assert voices[0].typ == VoiceType.BINAURAL


def test_timeline_advance_time(simple_sequence):
    """Test advancing time."""
    clock = FixedClock(0)
    timeline = Timeline(simple_sequence, clock)
    timeline.current_time = 1000
    assert timeline.current_time == 1000


def test_timeline_generate_chunk(simple_sequence):
    """Test generating audio chunks."""
    clock = FixedClock(0)
    timeline = Timeline(simple_sequence, clock)
    chunk = timeline.generate_chunk(512, 44100)
    assert chunk is not None
    assert len(chunk.shape) == 2
    assert chunk.shape[1] == 2


def test_timeline_multiple_periods():
    """Test timeline with multiple periods."""
    v1 = Voice.binaural(200, 10, 100)
    v2 = Voice.binaural(200, 5, 80)
    p1 = Period(start_time=0, end_time=1000, v0=[v1], v1=[v1])
    p2 = Period(start_time=1000, end_time=2000, v0=[v2], v1=[v2])
    sequence = Sequence(periods=[p1, p2])
    clock = FixedClock(500)
    timeline = Timeline(sequence, clock)
    voices = timeline.get_voices_at()
    assert voices[0].typ == VoiceType.BINAURAL


def test_timeline_generate_float_chunk(simple_sequence):
    """Test that generate_chunk returns float samples."""
    clock = FixedClock(0)
    timeline = Timeline(simple_sequence, clock)
    chunk = timeline.generate_chunk(256, 44100)
    assert chunk.dtype == np.float64


def test_timeline_stereo_output(simple_sequence):
    """Test that output is stereo."""
    clock = FixedClock(0)
    timeline = Timeline(simple_sequence, clock)
    chunk = timeline.generate_chunk(512, 44100)
    assert chunk.shape[1] == 2
