"""Unit tests for predefined sequences."""

import pytest

from pysbagen.parsing.predefined import (
    DropConfig,
    SlideConfig,
    parse_drop_spec,
    parse_slide_spec,
)


def test_drop_config_defaults():
    """Test DropConfig defaults."""
    config = DropConfig()
    assert config.level == 2
    assert config.slide == False
    assert config.amplitude == 100.0


def test_drop_config_from_spec():
    """Test parsing drop spec."""
    config = parse_drop_spec("00ds+")
    assert config.level == 0
    assert config.slide == True
    assert config.continuous == True


def test_drop_config_with_wakeup():
    """Test parsing drop spec with wakeup."""
    config = parse_drop_spec("00ds+^")
    assert config.wakeup == True


def test_drop_config_with_amplitude():
    """Test parsing drop spec with amplitude."""
    config = parse_drop_spec("00ds+/50")
    assert config.amplitude == 50.0


def test_slide_config_defaults():
    """Test SlideConfig defaults."""
    config = SlideConfig()
    assert config.beat_hz == 4.0


def test_slide_config_from_spec():
    """Test parsing slide spec."""
    config = parse_slide_spec("200+10/50")
    assert config.carrier_start_hz == 200.0
    assert config.beat_hz == 10.0
    assert config.amplitude == 50.0


def test_slide_config_negative():
    """Test parsing slide spec with negative."""
    config = parse_slide_spec("200-10/50")
    assert config.carrier_end_hz == 190.0
