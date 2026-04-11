"""Audio decoders."""

from abc import ABC, abstractmethod
from enum import IntEnum
from typing import Optional

import numpy as np


class AudioFormat(IntEnum):
    """Audio format enum."""

    UNKNOWN = 0
    WAV = 1
    OGG = 2
    MP3 = 3
    RAW = 4


class AudioDecoder(ABC):
    """Abstract base class for audio decoders."""

    def __init__(
        self,
        source: str,
        sample_rate: int = 44100,
        channels: int = 2,
    ):
        """Initialize the decoder.

        Args:
            source: Source file path
            sample_rate: Target sample rate
            channels: Target number of channels
        """
        self.source = source
        self.sample_rate = sample_rate
        self.channels = channels
        self._position = 0

    @abstractmethod
    def read(self, num_samples: int) -> np.ndarray:
        """Read audio samples.

        Args:
            num_samples: Number of samples to read

        Returns:
            Array of shape (num_samples, channels)
        """
        pass

    @abstractmethod
    def seek(self, position: int) -> None:
        """Seek to a position.

        Args:
            position: Position in samples
        """
        pass

    @abstractmethod
    def close(self) -> None:
        """Close the decoder."""
        pass
