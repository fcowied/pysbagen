"""Sine table for audio generation."""

import math
from typing import Optional

from pysbagen._core.constants import CONSTANTS


class SineTable:
    """Sine wave lookup table.

    Provides a fixed-point sine wave lookup table for efficient
    audio generation. The table size is 16384 entries covering
    one full sine wave cycle.
    """

    _instance: Optional["SineTable"] = None

    def __new__(cls):
        """Create or return the singleton instance."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        """Initialize the sine table."""
        if getattr(self, "_initialized", False):
            return
        import numpy as np
        st_siz = CONSTANTS.ST_SIZ
        st_amp = CONSTANTS.ST_AMP
        angles = np.arange(st_siz) * (2.0 * math.pi / st_siz)
        self.table = (st_amp * np.sin(angles)).astype(np.int32)

        self.st_siz = st_siz
        self.st_amp = st_amp
        self._initialized = True

    @classmethod
    def get_instance(cls) -> "SineTable":
        """Get the singleton instance."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance


def get_sine_table() -> SineTable:
    """Get the sine table instance."""
    return SineTable.get_instance()
