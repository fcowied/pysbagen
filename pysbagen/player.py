"""High-level Python API for running SBaGen sequences."""

from __future__ import annotations

import tempfile
import os
from typing import TYPE_CHECKING, List, Optional

import numpy as np

if TYPE_CHECKING:
    from pysbagen.spatial.config import SoundscapeConfig

from pysbagen.clock.clock import PlaybackClock
from pysbagen.core.sequence import Sequence
from pysbagen.core.timeline import Timeline
from pysbagen.output.base import AudioOutput, WavOutput


class ArrayOutput(AudioOutput):
    """Captures audio into an in-memory numpy buffer instead of a file or device."""

    def __init__(self, sample_rate: int = 44100):
        self._sample_rate = sample_rate
        self._chunks: List[np.ndarray] = []

    @property
    def sample_rate(self) -> int:
        return self._sample_rate

    def start(self) -> None:
        self._chunks = []

    def write(self, samples: np.ndarray) -> None:
        self._chunks.append(samples.astype(np.float32))

    def stop(self) -> None:
        pass

    def result(self) -> np.ndarray:
        """Return all captured audio as a single (N, 2) float32 array."""
        if not self._chunks:
            return np.empty((0, 2), dtype=np.float32)
        return np.concatenate(self._chunks, axis=0)


class Player:
    """High-level controller for playing or rendering SBaGen sequences.

    Usage::

        # From a .sbg file
        player = Player("session.sbg")
        player.render("output.wav")
        audio = player.to_array(duration_s=60)

        # From SBG text
        player = Player.from_string("0:00 100+7/60 pink/5\\n10:00 off\\n")
        player.play()

        # With background audio
        player = Player("session.sbg", mix="background.ogg", rate=44100)
        player.render("output.wav", duration_s=1800)

        # With 3D spatialization
        from pysbagen.spatial.config import SoundscapeConfig
        sc = SoundscapeConfig(azimuth=90, elevation=15, distance=2.0)
        player = Player("session.sbg", mix="rain.ogg", soundscape=sc)
        player.render("output.wav")
    """

    def __init__(
        self,
        sbg_file: str,
        *,
        rate: int = 44100,
        mix: Optional[str] = None,
        quick: Optional[float] = None,
        soundscape: Optional["SoundscapeConfig"] = None,
    ):
        """
        Args:
            sbg_file:   Path to a .sbg sequence file.
            rate:       Sample rate in Hz (default 44100).
            mix:        Path to background audio file (OGG/WAV/MP3).
            quick:      Speed multiplier (e.g. 10.0 = 10x faster than real-time).
                        None means real-time (system clock).
            soundscape: Optional SoundscapeConfig for HRTF-based 3D spatialization of
                        the background audio. None means no spatialization (default).
        """
        from pysbagen.parsing.parser import SBGParser

        self._rate = rate
        self._mix_path = mix
        self._quick = quick
        self._soundscape = soundscape

        parser = SBGParser()
        self._sequence = parser.parse_file(sbg_file)

        # Apply file-level options (mix_bg, length, etc.) only when not overridden
        file_opts = self._sequence.file_options
        if file_opts.get("mix_bg") and self._mix_path is None:
            self._mix_path = file_opts["mix_bg"]

    @classmethod
    def from_string(
        cls,
        sbg_text: str,
        *,
        rate: int = 44100,
        mix: Optional[str] = None,
        quick: Optional[float] = None,
        soundscape: Optional["SoundscapeConfig"] = None,
    ) -> "Player":
        """Create a Player from SBG-formatted text instead of a file.

        Args:
            sbg_text:   SBG sequence as a string.
            rate, mix, quick, soundscape: Same as __init__.
        """
        # Write to a temp file so the existing parser can handle it normally
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".sbg", delete=False, encoding="utf-8"
        ) as f:
            f.write(sbg_text)
            tmp_path = f.name
        try:
            instance = cls(tmp_path, rate=rate, mix=mix, quick=quick, soundscape=soundscape)
        finally:
            os.unlink(tmp_path)
        return instance

    @classmethod
    def from_sequence(
        cls,
        sequence: Sequence,
        *,
        rate: int = 44100,
        mix: Optional[str] = None,
        quick: Optional[float] = None,
        soundscape: Optional["SoundscapeConfig"] = None,
    ) -> "Player":
        """Create a Player from an existing Sequence object.

        Args:
            sequence:   Sequence object to render or play.
            rate:       Sample rate in Hz (default 44100).
            mix:        Path to background audio file (OGG/WAV/MP3).
            quick:      Speed multiplier for faster-than-realtime playback.
            soundscape: Optional SoundscapeConfig for HRTF-based spatialization.
        """
        instance = cls.__new__(cls)
        instance._rate = rate
        instance._mix_path = mix
        instance._quick = quick
        instance._soundscape = soundscape
        instance._sequence = sequence

        file_opts = sequence.file_options
        if file_opts.get("mix_bg") and instance._mix_path is None:
            instance._mix_path = file_opts["mix_bg"]

        return instance

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def sequence(self) -> Sequence:
        """The parsed Sequence object."""
        return self._sequence

    @property
    def periods(self):
        """List of Period objects in the sequence."""
        return self._sequence.periods

    @property
    def duration_ms(self) -> Optional[int]:
        """Total sequence duration in milliseconds, or None if unbounded."""
        if not self._sequence.periods:
            return None
        return self._sequence.periods[-1].end_time

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _make_mix_input(self):
        if self._mix_path is None:
            return None
        from pysbagen.decoders.ogg import OggDecoder
        from pysbagen.decoders.wav import WavDecoder

        ext = self._mix_path.lower().rsplit(".", 1)[-1]
        if ext == "ogg":
            decoder = OggDecoder(self._mix_path, self._rate)
        else:
            decoder = WavDecoder(self._mix_path, self._rate)

        if self._soundscape is not None:
            from pysbagen.spatial.hrtf import HRTFDatabase
            from pysbagen.spatial.decoder import SpatialDecoder
            hrtf_db = HRTFDatabase(self._soundscape.hrtf)
            return SpatialDecoder(decoder, self._soundscape, self._rate, hrtf_db)

        return decoder

    def _make_clock(self):
        # Python API always starts from the beginning of the sequence
        return PlaybackClock(self._quick if self._quick is not None else 1.0)

    def _make_timeline(self) -> Timeline:
        return Timeline(self._sequence, self._make_clock(), self._make_mix_input())

    @staticmethod
    def _parse_duration(duration_s: Optional[float], duration_ms: Optional[int]) -> Optional[int]:
        """Resolve duration arguments to milliseconds."""
        if duration_ms is not None:
            return duration_ms
        if duration_s is not None:
            return int(duration_s * 1000)
        return None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def play(
        self,
        duration_s: Optional[float] = None,
        duration_ms: Optional[int] = None,
        verbose: bool = True,
    ) -> None:
        """Play to the system audio device.

        Requires ``sounddevice`` (installed with ``pip install pysbagen[audio]``).

        Args:
            duration_s:  Stop after this many seconds (float).
            duration_ms: Stop after this many milliseconds (int).
            verbose:     Print status to stdout while playing.
        """
        try:
            from pysbagen.output.base import AudioDevice
        except ImportError:
            raise RuntimeError(
                "sounddevice is not installed. Install it with: pip install pysbagen[audio]"
            )

        output = AudioDevice(self._rate)
        dur = self._parse_duration(duration_s, duration_ms)
        self._make_timeline().play(output, dur, verbose=verbose)

    def render(
        self,
        path: str,
        duration_s: Optional[float] = None,
        duration_ms: Optional[int] = None,
        verbose: bool = False,
    ) -> None:
        """Render the sequence to a WAV file.

        Args:
            path:        Output file path (.wav).
            duration_s:  Stop after this many seconds.
            duration_ms: Stop after this many milliseconds.
            verbose:     Print status to stdout while rendering.
        """
        output = WavOutput(path, self._rate)
        dur = self._parse_duration(duration_s, duration_ms)
        self._make_timeline().play(output, dur, verbose=verbose)

    def to_array(
        self,
        duration_s: Optional[float] = None,
        duration_ms: Optional[int] = None,
        verbose: bool = False,
    ) -> np.ndarray:
        """Render the sequence to a numpy array.

        Args:
            duration_s:  Stop after this many seconds.
            duration_ms: Stop after this many milliseconds.
            verbose:     Print status to stdout while rendering.

        Returns:
            numpy array of shape (N, 2), dtype float32, values in [-1, 1].
        """
        output = ArrayOutput(self._rate)
        dur = self._parse_duration(duration_s, duration_ms)
        self._make_timeline().play(output, dur, verbose=verbose)
        return output.result()
