"""Unit tests for ToneSpecParser."""

import pytest

from pysbagen.parsing.tone_spec import ToneSpecParser
from pysbagen.core.voice_spec import Voice, VoiceType


def test_parse_binaural():
    """Test parsing binaural tone specs."""
    parser = ToneSpecParser()
    voice = parser.parse("200+10/50")
    assert voice.typ == VoiceType.BINAURAL
    assert voice.carr == 200.0
    assert voice.res == 10.0


def test_parse_pink_noise():
    """Test parsing pink noise specs."""
    parser = ToneSpecParser()
    voice = parser.parse("pink/40")
    assert voice.typ == VoiceType.PINK_NOISE
    assert voice.amp == pytest.approx(1638.4, rel=1e-2)


def test_parse_mix():
    """Test parsing mix specs."""
    parser = ToneSpecParser()
    voice = parser.parse("mix/80")
    assert voice.typ == VoiceType.MIX
    assert voice.amp == pytest.approx(3276.8, rel=1e-2)


def test_parse_bell():
    """Test parsing bell specs."""
    parser = ToneSpecParser()
    voice = parser.parse("bell+1000/50")
    assert voice.typ == VoiceType.BELL
    assert voice.carr == 1000.0


def test_parse_off():
    """Test parsing OFF specs."""
    parser = ToneSpecParser()
    voice = parser.parse("-")
    assert voice.typ == VoiceType.OFF
    voice = parser.parse("")
    assert voice.typ == VoiceType.OFF


def test_parse_spin():
    """Test parsing spin specs."""
    parser = ToneSpecParser()
    voice = parser.parse("spin:100+0.25/80")
    assert voice.typ == VoiceType.SPIN
    assert voice.carr == 100.0
    assert voice.res == 0.25


def test_parse_list():
    """Test parsing a list of specs."""
    parser = ToneSpecParser()
    voices = parser.parse_list(["200+10/50", "pink/40", "-"])
    assert len(voices) == 3
    assert voices[0].typ == VoiceType.BINAURAL
    assert voices[1].typ == VoiceType.PINK_NOISE
    assert voices[2].typ == VoiceType.OFF


def test_parse_invalid():
    """Test parsing invalid specs."""
    parser = ToneSpecParser()
    with pytest.raises(ValueError):
        parser.parse("invalid")
