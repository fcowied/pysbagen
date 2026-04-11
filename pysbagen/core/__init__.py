"""Voice type definitions."""

from enum import IntEnum


class VoiceType(IntEnum):
    """Type of voice in a channel."""

    OFF = 0
    BINAURAL = 1
    PINK_NOISE = 2
    BELL = 3
    SPIN = 4
    MIX = 5
    MIX_SPIN = 6
    MIX_BEAT = 7
