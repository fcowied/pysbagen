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


def test_steady_and_changing_blocks(monkeypatch):
    """Check holds, a boundary, interpolation and bells with and without native noise."""
    from pysbagen._core import pink_noise

    start = [Voice.binaural(234, 5, 12), Voice.pink_noise(7)]
    end = [Voice.binaural(300, 3, 20), Voice.pink_noise(11)]
    bell = [Voice.bell(600, 5), Voice.pink_noise(11)]
    seq = Sequence(periods=[
        Period(0, 40, start, start),
        Period(40, 80, start, end),
        Period(80, 120, bell, bell),
        Period(120, 160, end, end),
    ])

    def render():
        """Use exactly 20 ms per block to exercise both sides of each boundary."""
        timeline = Timeline(seq, FixedClock(0))
        return np.concatenate([timeline.generate_chunk(960, 48000) for _ in range(8)])

    actual = render()
    monkeypatch.setattr(pink_noise, "_native_block", None)
    np.testing.assert_array_equal(actual, render())


def test_constant_gain_matches_interpolation(simple_sequence):
    """Full-range scalar gains use the same wide arithmetic as a gain ramp."""
    from pysbagen._core.sine_table import get_sine_table

    timeline = Timeline(simple_sequence, FixedClock(0))
    samples = timeline.generate_chunk(960, 48000)
    table = get_sine_table().table.astype(np.int64)
    # Dither is added before the fixed-point right shift and is under one PCM step.
    for channel, frequency in enumerate((205, 195)):
        step = int(frequency * len(table) * 65536 / 48000)
        indices = (np.arange(960) * step >> 16) % len(table)
        expected = table[indices] * 4096 / 2**31
        np.testing.assert_allclose(samples[:, channel], expected, atol=1/32768, rtol=0)
