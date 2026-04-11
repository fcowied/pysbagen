"""Core constants for PySBaGen."""

from dataclasses import dataclass


@dataclass
class Constants:
    """SBaGen constants matching the C implementation."""

    ST_SIZ: int = 16384
    ST_AMP: int = 32512
    AMP_MAX: int = 4096
    N_CHANNELS: int = 16
    H24: int = 86400000
    FADE_INTERVAL_DEFAULT: int = 100
    FADE_DURATION_MS: int = 1000


CONSTANTS = Constants()
