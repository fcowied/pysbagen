"""Raw PCM audio decoder."""

import struct

import numpy as np

from pysbagen.decoders.base import AudioDecoder, AudioFormat


class RawDecoder(AudioDecoder):
    """Decoder for raw PCM audio files."""

    def __init__(
        self,
        source: str,
        sample_rate: int = 44100,
        channels: int = 2,
        bits_per_sample: int = 16,
    ):
        """Initialize the RAW decoder.

        Args:
            source: Path to raw PCM file
            sample_rate: Sample rate in Hz
            channels: Number of channels
            bits_per_sample: Bits per sample (8, 16, or 32)
        """
        super().__init__(source, sample_rate, channels)
        self._format = AudioFormat.RAW
        self._bits_per_sample = bits_per_sample
        self._file = None
        self._total_samples = 0
        self._sample_size = (bits_per_sample // 8) * channels

    def read(self, num_samples: int) -> np.ndarray:
        """Read audio samples from the file.

        Args:
            num_samples: Number of samples to read

        Returns:
            Array of shape (num_samples, channels)
        """
        if self._file is None:
            try:
                self._file = open(self.source, "rb")
            except Exception:
                return np.zeros((num_samples, self.channels), dtype=np.float64)

        try:
            bytes_to_read = num_samples * self._sample_size
            data = self._file.read(bytes_to_read)

            if not data:
                self._file.seek(0)
                data = self._file.read(bytes_to_read)
                if not data:
                    return np.zeros((num_samples, self.channels), dtype=np.float64)

            if self._bits_per_sample == 16:
                fmt = f"<{len(data) // 2}h"
            elif self._bits_per_sample == 32:
                fmt = f"<{len(data) // 4}i"
            else:
                fmt = f"<{len(data)}B"

            samples = np.array(struct.unpack(fmt, data), dtype=np.float64)

            if self._bits_per_sample == 16:
                samples = samples / 32768.0
            elif self._bits_per_sample == 32:
                samples = samples / 2147483648.0
            else:
                samples = (samples - 128) / 128.0

            samples = samples.reshape(-1, self.channels)

            self._position += len(samples)

            if len(samples) < num_samples:
                padding = np.zeros(
                    (num_samples - len(samples), self.channels), dtype=np.float64
                )
                samples = np.vstack([samples, padding])

            return samples

        except Exception:
            return np.zeros((num_samples, self.channels), dtype=np.float64)

    def seek(self, position: int) -> None:
        """Seek to a position.

        Args:
            position: Position in samples
        """
        if self._file:
            self._file.seek(position * self._sample_size)
            self._position = position

    def close(self) -> None:
        """Close the file."""
        if self._file:
            self._file.close()
            self._file = None
