"""PySBaGen - Sequenced Binaural Beat Generator.

A Python implementation of SBaGen for generating binaural beats and pink noise.

Quick start::

    import pysbagen

    # Render a .sbg file to WAV
    pysbagen.render("session.sbg", "output.wav")

    # Render 60 seconds to a numpy array
    audio = pysbagen.to_array("session.sbg", duration_s=60)

    # Play to audio device
    pysbagen.play("session.sbg")

    # Immediate mode (no .sbg file needed)
    pysbagen.play_spec("100+7/60 pink/5", duration_s=30)
"""

from __future__ import annotations

from typing import Optional

import numpy as np

from pysbagen.analysis.background import (
    AmplitudeProposal,
    analyze_background,
    apply_to_sbg,
    patch_sbg_content,
    extract_carriers_from_sbg,
)
from pysbagen.analysis.psychoacoustic import PsychoacousticOptimizer, recommend_profile
from pysbagen.core.period import FadeMode, Period
from pysbagen.core.sequence import Sequence
from pysbagen.core.timeline import Timeline
from pysbagen.core.voice_spec import Voice, VoiceType
from pysbagen.parsing.parser import SBGParser
from pysbagen.player import ArrayOutput, Player
from pysbagen.spatial.config import SoundscapeConfig

__version__ = "1.4.5"
__author__ = "Based on SBaGen by Jim Peters"

__all__ = [
    # High-level API
    "Player",
    "ArrayOutput",
    "SoundscapeConfig",
    "play",
    "render",
    "to_array",
    "play_spec",
    # Background analysis
    "analyze_background",
    "apply_to_sbg",
    "patch_sbg_content",
    "extract_carriers_from_sbg",
    "AmplitudeProposal",
    "PsychoacousticOptimizer",
    "recommend_profile",
    # Core types
    "Sequence",
    "Timeline",
    "Voice",
    "VoiceType",
    "Period",
    "FadeMode",
    "SBGParser",
]


# ---------------------------------------------------------------------------
# Convenience functions
# ---------------------------------------------------------------------------

def play(
    sbg_file: str,
    *,
    rate: int = 44100,
    mix: Optional[str] = None,
    duration_s: Optional[float] = None,
    duration_ms: Optional[int] = None,
    quick: Optional[float] = None,
    soundscape: Optional[SoundscapeConfig] = None,
    verbose: bool = True,
) -> None:
    """Play a .sbg file to the system audio device.

    Requires ``sounddevice`` (``pip install pysbagen[audio]``).

    Args:
        sbg_file:    Path to a .sbg sequence file.
        rate:        Sample rate in Hz (default 44100).
        mix:         Path to background audio file (OGG/WAV/MP3).
        duration_s:  Stop after this many seconds.
        duration_ms: Stop after this many milliseconds.
        quick:       Speed multiplier (e.g. 10.0 = 10× real-time).
        soundscape:  Optional SoundscapeConfig for 3D spatialization of background audio.
        verbose:     Print playback status.

    Example::

        pysbagen.play("alpha.sbg", mix="rain.ogg")
    """
    Player(sbg_file, rate=rate, mix=mix, quick=quick, soundscape=soundscape).play(
        duration_s=duration_s, duration_ms=duration_ms, verbose=verbose
    )


def render(
    sbg_file: str,
    output_path: str,
    *,
    rate: int = 44100,
    mix: Optional[str] = None,
    duration_s: Optional[float] = None,
    duration_ms: Optional[int] = None,
    quick: Optional[float] = None,
    soundscape: Optional[SoundscapeConfig] = None,
    verbose: bool = False,
) -> None:
    """Render a .sbg file to a WAV file.

    Args:
        sbg_file:    Path to a .sbg sequence file.
        output_path: Destination WAV file path.
        rate:        Sample rate in Hz (default 44100).
        mix:         Path to background audio file (OGG/WAV/MP3).
        duration_s:  Stop after this many seconds.
        duration_ms: Stop after this many milliseconds.
        quick:       Speed multiplier for faster-than-realtime rendering.
        soundscape:  Optional SoundscapeConfig for 3D spatialization of background audio.
        verbose:     Print status while rendering.

    Example::

        pysbagen.render("session.sbg", "output.wav", duration_s=3600)
    """
    Player(sbg_file, rate=rate, mix=mix, quick=quick, soundscape=soundscape).render(
        output_path, duration_s=duration_s, duration_ms=duration_ms, verbose=verbose
    )


def to_array(
    sbg_file: str,
    *,
    rate: int = 44100,
    mix: Optional[str] = None,
    duration_s: Optional[float] = None,
    duration_ms: Optional[int] = None,
    quick: Optional[float] = None,
    soundscape: Optional[SoundscapeConfig] = None,
    verbose: bool = False,
) -> np.ndarray:
    """Render a .sbg file to a numpy array.

    Args:
        sbg_file:    Path to a .sbg sequence file.
        rate:        Sample rate in Hz (default 44100).
        mix:         Path to background audio file (OGG/WAV/MP3).
        duration_s:  Stop after this many seconds.
        duration_ms: Stop after this many milliseconds.
        quick:       Speed multiplier for faster-than-realtime rendering.
        soundscape:  Optional SoundscapeConfig for 3D spatialization of background audio.
        verbose:     Print status while rendering.

    Returns:
        numpy array of shape (N, 2), dtype float32, values in [-1, 1].

    Example::

        audio = pysbagen.to_array("session.sbg", duration_s=60, quick=100)
        # audio.shape == (2646000, 2)
    """
    return Player(sbg_file, rate=rate, mix=mix, quick=quick, soundscape=soundscape).to_array(
        duration_s=duration_s, duration_ms=duration_ms, verbose=verbose
    )


def play_spec(
    spec: str,
    *,
    rate: int = 44100,
    mix: Optional[str] = None,
    duration_s: Optional[float] = None,
    duration_ms: Optional[int] = None,
    verbose: bool = True,
) -> None:
    """Play an immediate-mode tone spec without a .sbg file.

    Args:
        spec:        Space-separated tone specs, e.g. ``"100+7/60 pink/5"``.
        rate:        Sample rate in Hz.
        mix:         Path to background audio file.
        duration_s:  Stop after this many seconds.
        duration_ms: Stop after this many milliseconds.
        verbose:     Print playback status.

    Example::

        pysbagen.play_spec("100+7/60 pink/5", duration_s=30)
    """
    sbg_text = f"0:00 {spec}\n"
    Player.from_string(sbg_text, rate=rate, mix=mix).play(
        duration_s=duration_s, duration_ms=duration_ms, verbose=verbose
    )
