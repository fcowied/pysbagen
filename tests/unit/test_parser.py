"""Unit tests for SBGParser and ToneSpecParser."""

import pytest
import tempfile
import os

from pysbagen.parsing.parser import SBGParser
from pysbagen.parsing.tone_spec import ToneSpecParser
from pysbagen.core.voice_spec import VoiceType


def test_parser_initialization():
    """Test parser initialization."""
    parser = SBGParser()
    assert parser is not None


def test_tone_spec_parser_initialization():
    """Test tone spec parser initialization."""
    parser = ToneSpecParser()
    assert parser is not None


def test_parse_binaural_spec():
    """Test parsing binaural spec like '200+10/100'."""
    parser = ToneSpecParser()
    voice = parser.parse("200+10/100")
    assert voice.typ == VoiceType.BINAURAL
    assert voice.carr == 200.0
    assert voice.res == 10.0


def test_parse_pink_noise_spec():
    """Test parsing pink noise spec."""
    parser = ToneSpecParser()
    voice = parser.parse("pink/100")
    assert voice.typ == VoiceType.PINK_NOISE


def test_parse_off_spec():
    """Test parsing off spec."""
    parser = ToneSpecParser()
    voice = parser.parse("-")
    assert voice.typ == VoiceType.OFF


def test_parse_bell_spec():
    """Test parsing bell spec."""
    parser = ToneSpecParser()
    voice = parser.parse("bell+440/100")
    assert voice.typ == VoiceType.BELL
    assert voice.carr == 440.0


def test_parse_mix_spec():
    """Test parsing mix spec."""
    parser = ToneSpecParser()
    voice = parser.parse("mix/50")
    assert voice.typ == VoiceType.MIX


def test_parse_spin_spec():
    """Test parsing spin spec."""
    parser = ToneSpecParser()
    voice = parser.parse("spin:100+0.5/50")
    assert voice.typ == VoiceType.SPIN


def test_parse_negative_beat():
    """Test parsing negative beat."""
    parser = ToneSpecParser()
    voice = parser.parse("200-10/100")
    assert voice.typ == VoiceType.BINAURAL
    assert voice.res == -10.0


def test_parse_list():
    """Test parsing list of specs."""
    parser = ToneSpecParser()
    voices = parser.parse_list(["200+10/100", "pink/50", "-"])
    assert len(voices) == 3
    assert voices[0].typ == VoiceType.BINAURAL
    assert voices[1].typ == VoiceType.PINK_NOISE
    assert voices[2].typ == VoiceType.OFF


def test_parse_invalid_spec():
    """Test parsing invalid spec."""
    parser = ToneSpecParser()
    with pytest.raises(ValueError):
        parser.parse("invalid_spec_here")


def test_parse_file(tmp_path):
    """Test parsing a sequence file."""
    content = """0:00 200+10/100
: 0:01 -
"""
    sbg_file = tmp_path / "test.sbg"
    sbg_file.write_text(content)

    parser = SBGParser()
    sequence = parser.parse_file(str(sbg_file))
    assert sequence is not None
    assert len(sequence.periods) >= 1


def test_parse_string():
    """Test parsing from string."""
    content = """0:00 200+10/100
0:05 pink/50
"""
    parser = SBGParser()
    sequence = parser.parse_string(content)
    assert sequence is not None
    assert len(sequence.periods) >= 1


def test_parse_with_comments():
    """Test parsing with comments."""
    content = """## This is a comment
0:00 200+10/100
"""
    parser = SBGParser()
    sequence = parser.parse_string(content)
    assert sequence is not None
    assert len(sequence.periods) == 1


def test_parse_sequence_structure():
    """Test that parsed sequence has periods."""
    content = """0:00 200+10/100
0:05 pink/50
"""
    parser = SBGParser()
    sequence = parser.parse_string(content)
    assert sequence is not None
    assert len(sequence.periods) >= 1
