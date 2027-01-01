"""Audio output modules."""

from abc import ABC, abstractmethod
from pathlib import Path

import numpy as np


class AudioOutput(ABC):
    """Abstract base class for audio output."""

    @property
    @abstractmethod
    def sample_rate(self) -> int:
        """Get sample rate."""
        pass

    @abstractmethod
    def start(self) -> None:
        """Start the output."""
        pass

    @abstractmethod
    def stop(self) -> None:
        """Stop the output."""
        pass

    @abstractmethod
    def write(self, samples: np.ndarray) -> None:
        """Write audio samples.

        Args:
            samples: Array of shape (num_samples, 2) with stereo audio
        """
        pass


class FileOutput(AudioOutput):
    """Raw file output."""

    def __init__(self, path: str, sample_rate: int = 44100, channels: int = 2):
        """Initialize file output."""
        self._path = Path(path)
        self._sample_rate = sample_rate
        self._channels = channels
        self._file = None
        self._started = False

    @property
    def sample_rate(self) -> int:
        """Get sample rate."""
        return self._sample_rate

    def start(self) -> None:
        """Start the output."""
        self._file = open(self._path, "wb")
        self._started = True

    def write(self, samples: np.ndarray) -> None:
        """Write audio samples to the file."""
        if not self._started:
            self.start()

        samples = np.clip(samples, -1.0, 1.0)
        int_samples = (samples * 32767).astype(np.int16)
        self._file.write(int_samples.tobytes())

    def stop(self) -> None:
        """Stop and close the file."""
        if self._file:
            self._file.close()
            self._file = None
            self._started = False


class StdoutOutput(AudioOutput):
    """Raw stdout output for piping to other programs."""

    def __init__(self, sample_rate: int = 44100, channels: int = 2):
        """Initialize stdout output."""
        self._sample_rate = sample_rate
        self._channels = channels
        self._started = False

    @property
    def sample_rate(self) -> int:
        """Get sample rate."""
        return self._sample_rate

    def start(self) -> None:
        """Start the output."""
        import sys

        self._file = sys.stdout.buffer
        self._started = True

    def write(self, samples: np.ndarray) -> None:
        """Write audio samples to stdout."""
        if not self._started:
            self.start()

        samples = np.clip(samples, -1.0, 1.0)
        int_samples = (samples * 32767).astype(np.int16)
        self._file.write(int_samples.tobytes())

    def stop(self) -> None:
        """Stop the output."""
        self._started = False


class WavOutput(AudioOutput):
    """WAV file output with proper headers."""

    def __init__(self, path: str, sample_rate: int = 44100, channels: int = 2):
        """Initialize WAV output."""
        self._path = Path(path)
        self._sample_rate = sample_rate
        self._channels = channels
        self._file = None
        self._started = False
        self._total_frames = 0

    @property
    def sample_rate(self) -> int:
        """Get sample rate."""
        return self._sample_rate

    def start(self) -> None:
        """Start the output."""
        import wave

        self._file = wave.open(str(self._path), "wb")
        self._file.setnchannels(self._channels)
        self._file.setsampwidth(2)
        self._file.setframerate(self._sample_rate)
        self._started = True
        self._total_frames = 0

    def write(self, samples: np.ndarray) -> None:
        """Write audio samples to the WAV file."""
        if not self._started:
            self.start()

        samples = np.clip(samples, -1.0, 1.0)
        int_samples = (samples * 32767).astype(np.int16)
        # wave.close() finalizes both lengths once. Updating the header on
        # every block forces multiple seeks and flushes per audio write.
        self._file.writeframesraw(int_samples.tobytes())
        self._total_frames += len(samples)

    def stop(self) -> None:
        """Stop and close the file."""
        if self._file:
            self._file.close()
            self._file = None
            self._started = False


class AudioDevice(AudioOutput):
    """System audio device output using sounddevice."""

    def __init__(self, sample_rate: int = 44100):
        """Initialize audio device output."""
        self._sample_rate = sample_rate
        self._stream = None

    @property
    def sample_rate(self) -> int:
        """Get sample rate."""
        return self._sample_rate

    def start(self) -> None:
        """Start the audio stream."""
        try:
            import sounddevice as sd

            self._stream = sd.OutputStream(
                samplerate=self._sample_rate,
                channels=2,
                dtype="float32",
            )
            self._stream.start()
        except ImportError:
            raise RuntimeError("sounddevice not installed")

    def write(self, samples: np.ndarray) -> None:
        """Write audio samples to the device."""
        if self._stream is None:
            self.start()

        if samples.dtype != np.float32:
            samples = samples.astype(np.float32)
        self._stream.write(samples)

    def stop(self) -> None:
        """Stop the audio stream."""
        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None
