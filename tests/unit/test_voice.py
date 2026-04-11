"""Unit tests for Voice class."""

import pytest

from pysbagen.core.voice_spec import Voice, VoiceType


def test_voice_creation():
    """Test basic voice creation."""
    voice = Voice()
    assert voice.typ == VoiceType.OFF
    assert voice.amp == 0.0
    assert voice.carr == 0.0
    assert voice.res == 0.0


def test_voice_off():
    """Test creating an OFF voice."""
    voice = Voice.off()
    assert voice.typ == VoiceType.OFF
    assert voice.amp == 0.0


def test_voice_binaural():
    """Test creating a binaural beat voice."""
    voice = Voice.binaural(carrier=200.0, beat=10.0, amp_percent=50.0)
    assert voice.typ == VoiceType.BINAURAL
    assert voice.carr == 200.0
    assert voice.res == 10.0
    assert voice.amp == pytest.approx(2048.0, rel=1e-2)


def test_voice_pink_noise():
    """Test creating a pink noise voice."""
    voice = Voice.pink_noise(amp_percent=40.0)
    assert voice.typ == VoiceType.PINK_NOISE
    assert voice.amp == pytest.approx(1638.4, rel=1e-2)


def test_voice_bell():
    """Test creating a bell voice."""
    voice = Voice.bell(freq=1000.0, amp_percent=75.0)
    assert voice.typ == VoiceType.BELL
    assert voice.carr == 1000.0
    assert voice.amp == pytest.approx(3072.0, rel=1e-2)


def test_voice_spin():
    """Test creating a spin voice."""
    voice = Voice.spin(width_us=100.0, freq=0.25, amp_percent=80.0)
    assert voice.typ == VoiceType.SPIN
    assert voice.carr == 100.0
    assert voice.res == 0.25
    assert voice.amp == pytest.approx(3276.8, rel=1e-2)


def test_voice_mix():
    """Test creating a mix voice."""
    voice = Voice.mix(amp_percent=100.0)
    assert voice.typ == VoiceType.MIX
    assert voice.amp == pytest.approx(4096.0, rel=1e-2)


def test_voice_copy():
    """Test copying a voice."""
    original = Voice.binaural(200.0, 10.0, 50.0)
    copy = original.copy()
    assert copy.typ == original.typ
    assert copy.amp == original.amp
    assert copy.carr == original.carr
    assert copy.res == original.res


def test_voice_interpolate():
    """Test interpolating voices."""
    v1 = Voice.binaural(200.0, 10.0, 50.0)
    v2 = Voice.binaural(200.0, 6.0, 75.0)
    result = v1.interpolate_to(v2, 0.5)
    assert result.amp == pytest.approx(2560.0, rel=1e-2)
    assert result.res == pytest.approx(8.0, rel=1e-2)


def test_voice_to_percent():
    """Test converting amplitude to percentage."""
    voice = Voice.binaural(200.0, 10.0, 50.0)
    assert voice.to_percent() == pytest.approx(50.0, rel=1e-2)
