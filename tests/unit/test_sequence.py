"""Unit tests for Sequence class."""

import pytest

from pysbagen.core.sequence import Sequence
from pysbagen.core.period import Period
from pysbagen.core.voice_spec import Voice


def test_sequence_creation():
    """Test creating a sequence."""
    seq = Sequence()
    assert len(seq.periods) == 0


def test_sequence_add_period():
    """Test adding periods to sequence."""
    seq = Sequence()
    period = Period(
        start_time=0,
        end_time=60000,
        v0=[Voice.off()],
        v1=[Voice.off()],
    )
    seq.add_period(period)
    assert len(seq.periods) == 1


def test_sequence_get_period_at():
    """Test getting period at specific time."""
    seq = Sequence()
    period = Period(
        start_time=0,
        end_time=60000,
        v0=[Voice.off()],
        v1=[Voice.off()],
    )
    seq.add_period(period)
    found = seq.get_period_at(30000)
    assert found is period


def test_sequence_validate():
    """Test sequence validation."""
    seq = Sequence()
    errors = seq.validate()
    assert len(errors) == 0
