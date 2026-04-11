"""Unit tests for Channel class."""

import pytest

from pysbagen.core.channel import Channel
from pysbagen.core.voice_spec import Voice, VoiceType


def test_channel_create():
    """Test creating a channel."""
    ch = Channel.create()
    assert ch.voice.typ == VoiceType.OFF


def test_channel_apply_binaural():
    """Test applying binaural voice to channel."""
    ch = Channel.create()
    voice = Voice.binaural(200.0, 10.0, 100.0)
    ch.apply_voice(voice, 44100)
    assert ch.inc1 != 0
    assert ch.inc2 != 0


def test_channel_apply_bell():
    """Test applying bell voice to channel.

    Note: bell_decay is 0 after apply_voice; it gets triggered
    when entering a new period with trigger=True.
    """
    ch = Channel.create()
    voice = Voice.bell(1000.0, 50.0)
    ch.apply_voice(voice, 44100)
    assert ch.inc1 != 0
    assert ch.bell_decay == 0


def test_channel_bell_trigger():
    """Test that bell is triggered when type changes with trigger=True."""
    ch = Channel.create()
    voice = Voice.bell(1000.0, 50.0)
    ch.apply_voice(voice, 44100, trigger=False)
    assert ch.bell_decay == 0
    ch.apply_voice(Voice.off(), 44100)
    ch.apply_voice(voice, 44100, trigger=True)
    assert ch.bell_decay > 0


def test_channel_reset():
    """Test resetting a channel."""
    ch = Channel.create()
    ch.off1 = 1000
    ch.off2 = 2000
    ch.bell_decay = 100
    ch.reset()
    assert ch.off1 == 0
    assert ch.off2 == 0
    assert ch.bell_decay == 0
