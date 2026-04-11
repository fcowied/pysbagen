"""Constants for PySBaGen."""

from dataclasses import dataclass


@dataclass
class Constants:
    """SBaGen constants."""

    ST_SIZ: int = 16384
    ST_AMP: int = 0x7FFFF  # 524287, matches C's ST_AMP
    AMP_MAX: int = 4096
    N_CHANNELS: int = 16
    H24: int = 86400000
    FADE_INTERVAL_DEFAULT: int = 60000  # 60 seconds, matches C's fade_int
    FADE_DURATION_MS: int = 1000


CONSTANTS = Constants()
