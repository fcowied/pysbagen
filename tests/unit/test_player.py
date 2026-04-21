"""Unit tests for Player class."""

from pysbagen.core.period import Period
from pysbagen.core.sequence import Sequence
from pysbagen.core.voice_spec import Voice
from pysbagen.player import Player


def test_player_from_sequence():
    """Test constructing a Player from a Sequence object."""
    seq = Sequence(
        periods=[
            Period(start_time=0, end_time=60000, v0=[Voice.off()], v1=[Voice.off()]),
        ]
    )
    player = Player.from_sequence(seq, rate=22050, quick=2.0)

    assert player.sequence is seq
    assert player._rate == 22050
    assert player._quick == 2.0


def test_player_from_sequence_uses_mix_bg_from_file_options():
    """Test that mix_bg file option is applied when no mix is given."""
    seq = Sequence(
        periods=[
            Period(start_time=0, end_time=60000, v0=[Voice.off()], v1=[Voice.off()]),
        ],
        file_options={"mix_bg": "rain.ogg"},
    )
    player = Player.from_sequence(seq)

    assert player._mix_path == "rain.ogg"


def test_player_from_sequence_preserves_explicit_mix():
    """Test that an explicit mix parameter overrides sequence file options."""
    seq = Sequence(
        periods=[
            Period(start_time=0, end_time=60000, v0=[Voice.off()], v1=[Voice.off()]),
        ],
        file_options={"mix_bg": "rain.ogg"},
    )
    player = Player.from_sequence(seq, mix="other.ogg")

    assert player._mix_path == "other.ogg"
