"""Psychoacoustic profile and hardware correction weighting.

Usage::

    from pysbagen.analysis.psychoacoustic import PsychoacousticOptimizer, recommend_profile

    opt = PsychoacousticOptimizer(profile="healing", gear="airpods")
    weight = opt.weight(f_carrier=200.0)   # S(f) * T(f), clamped to [0.1, 3.0]

    profile = recommend_profile("nature_noise", spectral_centroid_hz=320.0)
"""

from __future__ import annotations
import numpy as np


class PsychoacousticOptimizer:
    """Frequency-dependent amplitude modifier.

    Final formula applied in background.py:
        A_i = A_masking(f_i) * S(f_i) * T(f_i)

    A_masking is the per-carrier amplitude derived from PSD masking.
    S and T are intent and hardware weights applied on top.
    """

    PROFILES = frozenset({"astral", "gamma_sync", "schumann", "healing", "focus", "deep"})
    GEAR     = frozenset({"airpods", "earbuds", "cheap", "studio", "open_back", "hifi"})

    def __init__(self, profile: str = "deep", gear: str = "hifi"):
        if profile not in self.PROFILES:
            raise ValueError(f"Unknown profile '{profile}'. Choose from: {sorted(self.PROFILES)}")
        if gear not in self.GEAR:
            raise ValueError(f"Unknown gear '{gear}'. Choose from: {sorted(self.GEAR)}")
        self.profile = profile
        self.gear = gear

    # ------------------------------------------------------------------
    # S(f) — Psychoacoustic profile
    # ------------------------------------------------------------------

    def s_factor(self, f: float) -> float:
        """Intent-based psychoacoustic weighting S(f)."""
        if self.profile == "astral":
            # Dual-peak: 50 Hz (body resonance) + 320 Hz (conscious clarity)
            return float(
                np.exp(-((f - 50) ** 2) / 450)
                + 0.75 * np.exp(-((f - 320) ** 2) / 5000)
            )
        elif self.profile == "gamma_sync":
            # Sharp low-cut + log-Gaussian peak at 440 Hz
            base = float(np.exp(-(np.log(max(f, 1) / 440) ** 2) / 0.6))
            return base if f >= 100 else base * 0.2
        elif self.profile == "schumann":
            # Earth resonance harmonics: ~73.8, 147.6, 221.4 Hz
            harmonics = [73.8, 147.6, 221.4]
            return float(sum(np.exp(-((f - h) ** 2) / (2 * 15 ** 2)) for h in harmonics))
        elif self.profile == "healing":
            # Pythagorean harmonic peaks at 60, 120, 240 Hz
            peaks = [(60, 30, 1.0), (120, 50, 0.85), (240, 90, 0.65)]
            return float(sum(w * np.exp(-((f - fc) ** 2) / (2 * s ** 2)) for fc, s, w in peaks))
        elif self.profile == "focus":
            # Sustained attention: log-Gaussian center 450 Hz
            return float(np.exp(-(np.log(max(f, 1) / 450) ** 2) / (2 * 0.7 ** 2)))
        elif self.profile == "deep":
            # Deep theta/delta: exponential decay from DC
            return float(np.exp(-f / 130))
        return 1.0

    # ------------------------------------------------------------------
    # T(f) — Hardware correction
    # ------------------------------------------------------------------

    def t_factor(self, f: float) -> float:
        """Gear-specific frequency-response compensation T(f)."""
        if self.gear in ("airpods", "earbuds"):
            # Boost sub-lows; dip the ~3 kHz presence peak typical in consumer buds
            tilt = 1.35 * np.exp(-f / 65) + 0.7
            if 2500 < f < 3800:
                tilt *= 0.8
            return float(tilt)
        elif self.gear == "cheap":
            # Compensate for thin bass and shrill highs of low-cost drivers
            return float(1.6 * np.exp(-f / 90) + 0.5 * (f / 1000))
        elif self.gear in ("studio", "open_back"):
            # Flat reference: slight warm shelf below 100 Hz
            return 1.1 if f < 100 else 1.0
        return 1.0  # hifi: no correction

    # ------------------------------------------------------------------
    # Combined weight
    # ------------------------------------------------------------------

    def weight(self, f_carrier: float) -> float:
        """Combined weight S(f) * T(f), clamped to [0.1, 3.0]."""
        return float(np.clip(self.s_factor(f_carrier) * self.t_factor(f_carrier), 0.1, 3.0))


def recommend_profile(audio_type: str, spectral_centroid_hz: float) -> str:
    """Suggest a psychoacoustic profile based on audio characteristics.

    Args:
        audio_type:            Value of AudioType (e.g. "nature_noise").
        spectral_centroid_hz:  Spectral centroid of the background in Hz.

    Returns:
        Profile name string, one of PsychoacousticOptimizer.PROFILES.
    """
    if audio_type in ("nature_noise", "broadband_noise"):
        if spectral_centroid_hz < 400:
            return "deep"      # bass-heavy: ocean, low rain — emphasise sub-100 Hz
        elif spectral_centroid_hz < 1200:
            return "healing"   # mid-range: forest, river — Pythagorean harmonic peaks
        else:
            return "schumann"  # high-frequency: birds, high rain — earth resonances
    elif audio_type == "music_rhythmic":
        if spectral_centroid_hz > 800:
            return "gamma_sync"  # energetic rhythmic music
        return "focus"           # slower rhythmic, sustained attention
    elif audio_type == "music_tonal":
        return "astral"          # drones, harmonic textures
    elif audio_type == "ambient":
        if spectral_centroid_hz < 600:
            return "deep"
        return "astral"
    return "deep"  # fallback
