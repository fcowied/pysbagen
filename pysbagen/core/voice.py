"""Voice type definitions."""

from enum import IntEnum


class VoiceType(IntEnum):
    """Type of voice in a channel.

    These values match the C implementation:
    - OFF: No voice (silence)
    - BINAURAL: Binaural beat tone
    - PINK_NOISE: Pink noise generation
    - BELL: Bell sound (decaying sine)
    - SPIN: Spinning pink noise
    - MIX: External audio mix
    - MIX_SPIN: Mix with spin
    - MIX_BEAT: Mix with beat
    """

    OFF = 0
    BINAURAL = 1
    PINK_NOISE = 2
    BELL = 3
    SPIN = 4
    MIX = 5
    MIX_SPIN = 6
    MIX_BEAT = 7
