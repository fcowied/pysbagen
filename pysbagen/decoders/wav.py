"""WAV audio decoder."""

import wave
from pathlib import Path

import numpy as np

from pysbagen.decoders.base import AudioDecoder, AudioFormat


class WavDecoder(AudioDecoder):
    """Decoder for WAV audio files."""

    def __init__(
        self,
        source: str,
        sample_rate: int = 44100,
        channels: int = 2,
    ):
        """Initialize the WAV decoder.

        Args:
            source: Path to WAV file
            sample_rate: Target sample rate
            channels: Target number of channels
        """
        super().__init__(source, sample_rate, channels)
        self._format = AudioFormat.WAV
        self._wave_file = None
        self._total_samples = 0
        self._open()

    def _open(self) -> None:
        """Open the WAV file."""
        try:
            self._wave_file = wave.open(str(self.source), "rb")
            self._total_samples = self._wave_file.getnframes()
        except Exception:
            self._wave_file = None
            self._total_samples = 0

    def read(self, num_samples: int) -> np.ndarray:
        """Read audio samples from the WAV file.

        Args:
            num_samples: Number of samples to read

        Returns:
            Array of shape (num_samples, channels)
        """
        if self._wave_file is None:
            return np.zeros((num_samples, self.channels), dtype=np.float64)

        try:
            frames = self._wave_file.readframes(num_samples)
            if not frames:
                return np.zeros((num_samples, self.channels), dtype=np.float64)

            n_frames = len(frames) // (self._wave_file.getsampwidth())
            data = np.frombuffer(frames, dtype=np.int16)
            data = data.reshape(-1, self._wave_file.getnchannels())

            if data.shape[1] == 1:
                data = np.repeat(data, 2, axis=1)

            if data.shape[1] > self.channels:
                data = data[:, : self.channels]

            samples = data.astype(np.float64) / 32768.0

            if samples.shape[1] < self.channels:
                padding = np.zeros(
                    (samples.shape[0], self.channels - samples.shape[1]),
                    dtype=np.float64,
                )
                samples = np.hstack([samples, padding])

            self._position += samples.shape[0]

            return samples

        except Exception:
            return np.zeros((num_samples, self.channels), dtype=np.float64)

    def seek(self, position: int) -> None:
        """Seek to a position in the file.

        Args:
            position: Position in samples
        """
        if self._wave_file:
            try:
                self._wave_file.setpos(position)
                self._position = position
            except Exception:
                pass

    def close(self) -> None:
        """Close the WAV file."""
        if self._wave_file:
            self._wave_file.close()
            self._wave_file = None
