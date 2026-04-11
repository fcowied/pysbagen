"""MP3 audio decoder using soundfile."""

import numpy as np

try:
    import soundfile as sf

    HAS_SOUNDFILE = True
except ImportError:
    HAS_SOUNDFILE = False

from pysbagen.decoders.base import AudioDecoder, AudioFormat


class Mp3Decoder(AudioDecoder):
    """Decoder for MP3 audio files using soundfile."""

    def __init__(
        self,
        source: str,
        sample_rate: int = 44100,
        channels: int = 2,
    ):
        """Initialize the MP3 decoder.

        Args:
            source: Path to MP3 file
            sample_rate: Target sample rate
            channels: Target number of channels
        """
        super().__init__(source, sample_rate, channels)
        self._format = AudioFormat.MP3
        self._data = None
        self._total_samples = 0
        self._position = 0
        self._open()

    def _open(self) -> None:
        """Open and load the audio file."""
        if not HAS_SOUNDFILE:
            return

        try:
            data, sr = sf.read(self.source, dtype="float64")
            if len(data.shape) == 1:
                data = data.reshape(-1, 1)
            self._data = data
            self._sample_rate = sr
            self._total_samples = len(data)
        except Exception:
            self._data = None
            self._total_samples = 0

    def read(self, num_samples: int) -> np.ndarray:
        """Read audio samples from the file.

        Args:
            num_samples: Number of samples to read

        Returns:
            Array of shape (num_samples, channels)
        """
        if self._data is None:
            return np.zeros((num_samples, self.channels), dtype=np.float64)

        start = self._position
        end = min(start + num_samples, self._total_samples)

        if start >= self._total_samples:
            return np.zeros((num_samples, self.channels), dtype=np.float64)

        data = self._data[start:end]

        if data.shape[1] == 1:
            data = np.repeat(data, 2, axis=1)

        if data.shape[1] > self.channels:
            data = data[:, : self.channels]

        if data.shape[1] < self.channels:
            padding = np.zeros(
                (data.shape[0], self.channels - data.shape[1]), dtype=np.float64
            )
            data = np.hstack([data, padding])

        self._position = end

        if len(data) < num_samples:
            padding = np.zeros(
                (num_samples - len(data), self.channels), dtype=np.float64
            )
            data = np.vstack([data, padding])

        return data

    def seek(self, position: int) -> None:
        """Seek to a position.

        Args:
            position: Position in samples
        """
        self._position = max(0, min(position, self._total_samples))

    def close(self) -> None:
        """Close the decoder."""
        self._data = None
