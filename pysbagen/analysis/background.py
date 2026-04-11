"""Background audio analyzer and amplitude proposal engine.

Analyses any audio file (OGG/WAV/MP3) and proposes balanced amplitude
values for mix/N, pink/N, and binaural/N voices so that the final mix
sounds well-balanced: background audible, binaurals subtle but effective.

Usage::

    from pysbagen.analysis.background import analyze_background, apply_to_sbg

    # Analyse and get proposal
    proposal = analyze_background("background.ogg", carriers=[100.0, 200.0])
    print(proposal)
    print(proposal.sbg_lines())      # ready-to-paste SBG voice specs

    # Apply proposal to an existing .sbg file
    apply_to_sbg("session.sbg", proposal, "session-adjusted.sbg")
"""

from __future__ import annotations

import dataclasses
import re
from typing import List, Optional

import numpy as np


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclasses.dataclass
class AmplitudeProposal:
    """Proposed amplitudes for a binaural session with a background track."""

    mix: float          # mix/N  — background volume
    pink: float         # pink/N — pink noise complement
    binaural: float     # binaural/N — carrier amplitude

    audio_type: str
    rms_dbfs: float
    peak_dbfs: float
    spectral_centroid_hz: float

    explanation: str           # human-readable reasoning
    warnings: List[str]        # spectral masking warnings per carrier

    def sbg_lines(self) -> str:
        """Return ready-to-use SBG amplitude specs."""
        lines = [f"mix/{self.mix:.1f}"]
        if self.pink > 0:
            lines.append(f"pink/{self.pink:.1f}")
        lines.append(f"# binaural amplitude: {self.binaural:.1f}%")
        lines.append(f"# (apply to each binaural voice, e.g. 100+4/{self.binaural:.1f})")
        return "\n".join(lines)

    def __str__(self) -> str:
        lines = ["Suggested amplitudes:"]
        lines.append(f"  mix/{self.mix:.1f}")
        lines.append(f"  pink/{self.pink:.1f}")
        lines.append(f"  binaural/{self.binaural:.1f}   "
                     f"(apply to each binaural voice, e.g. 100+4/{self.binaural:.1f})")
        lines.append("")
        lines.append(self.explanation)
        if self.warnings:
            lines.append("")
            for w in self.warnings:
                lines.append(f"Note: {w}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyze_background(
    path: str,
    carriers: Optional[List[float]] = None,
    target_rms_dbfs: float = -12.0,
    max_duration_s: float = 120.0,
) -> AmplitudeProposal:
    """Analyse a background audio file and propose balanced amplitudes.

    Args:
        path:             Path to OGG/WAV/MP3 background file.
        carriers:         List of binaural carrier frequencies (Hz).
                          Used for spectral masking check. Can be None.
        target_rms_dbfs:  Target RMS for the mix in the final output
                          (default -12 dBFS).
        max_duration_s:   Only analyse the first N seconds (for speed).

    Returns:
        AmplitudeProposal with mix/pink/binaural values and reasoning.
    """
    from pysbagen.analysis.audio_type import classify_file

    profile = classify_file(path, max_duration_s=max_duration_s)
    return _propose(profile, carriers or [], target_rms_dbfs, path)


def apply_to_sbg(
    sbg_path: str,
    proposal: AmplitudeProposal,
    output_path: Optional[str] = None,
    *,
    verbose: bool = True,
) -> str:
    """Apply an AmplitudeProposal to a .sbg file by updating amplitudes in-place.

    Replaces:
      - mix/N      → mix/<proposal.mix>
      - pink/N     → pink/<proposal.pink>
      - carrier±beat/N → carrier±beat/<proposal.binaural>
      - spin:W+F/N → spin:W+F/<proposal.binaural>

    Lines starting with '#' are left unchanged.
    All other text (comments, timing, names) is preserved exactly.

    Args:
        sbg_path:    Source .sbg file.
        proposal:    AmplitudeProposal from analyze_background().
        output_path: Destination path (default: overwrite sbg_path).
        verbose:     Print a summary of substitutions made.

    Returns:
        The path of the written file.
    """
    if output_path is None:
        output_path = sbg_path

    with open(sbg_path, "r", encoding="utf-8", errors="replace") as f:
        original = f.read()

    patched, stats = _patch_sbg(original, proposal)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(patched)

    if verbose:
        print(f"Applying amplitudes to {sbg_path} → {output_path}")
        if stats["mix"]:
            print(f"  mix:      {stats['mix']} substitution(s) → mix/{proposal.mix:.1f}")
        if stats["pink"]:
            print(f"  pink:     {stats['pink']} substitution(s) → pink/{proposal.pink:.1f}")
        if stats["binaural"]:
            print(f"  binaural: {stats['binaural']} substitution(s) → .../{proposal.binaural:.1f}")
        if stats["spin"]:
            print(f"  spin:     {stats['spin']} substitution(s) → spin:.../{proposal.binaural:.1f}")
        total = sum(stats.values())
        if total == 0:
            print("  (no voices found to adjust in the file)")

    return output_path


# ---------------------------------------------------------------------------
# Amplitude proposal logic
# ---------------------------------------------------------------------------

def _propose(
    profile,
    carriers: List[float],
    target_rms_dbfs: float,
    path: str,
) -> AmplitudeProposal:
    from pysbagen.analysis.audio_type import AudioType

    atype = profile.audio_type

    # --- MIX amplitude ---
    # Scale so the background hits target_rms_dbfs
    rms_db = profile.rms_dbfs
    # In the synthesis chain: out = mix_amp/4096 * audio_sample
    # The audio samples are already in [-1,1], so:
    #   output_rms = (mix_amp/4096) * 10^(rms_db/20)
    #   target = (mix_amp/4096) * file_rms_linear
    # But pysbagen uses amp as percentage (0-100): amp/100 * 4096 internally.
    # The effective scale factor in the output is amp*40.96 * sample / 65536
    # Keeping it simple: mix_amp_percent = 10^((target-rms_db)/20) * 100
    delta_db = target_rms_dbfs - rms_db
    mix_amp = np.clip(100.0 * (10 ** (delta_db / 20.0)), 20.0, 200.0)

    # --- PINK amplitude ---
    # Type-specific rules (as fraction of mix_amp)
    if atype == AudioType.NATURE_NOISE:
        if profile.spectral_centroid_hz < 800:
            # Rich in lows (ocean): pink complements high end
            pink_ratio = 0.05
        else:
            # Mid-heavy (rain, river): pink barely audible
            pink_ratio = 0.02
    elif atype == AudioType.BROADBAND_NOISE:
        pink_ratio = 0.02
    elif atype == AudioType.MUSIC_RHYTHMIC:
        pink_ratio = 0.01
    elif atype == AudioType.MUSIC_TONAL:
        pink_ratio = 0.01
    else:  # ambient
        pink_ratio = 0.03

    pink_amp = np.clip(mix_amp * pink_ratio, 0.1, 50.0)

    # --- BINAURAL amplitude ---
    # Base: -25 dB relative to mix (~0.056 * mix_amp)
    if atype == AudioType.MUSIC_RHYTHMIC:
        binaural_ratio = 0.030   # rhythm masks more → louder
    elif atype == AudioType.NATURE_NOISE and profile.band_sub_bass > 0.5:
        binaural_ratio = 0.025   # lots of low energy → slightly louder
    elif atype in (AudioType.MUSIC_TONAL, AudioType.AMBIENT):
        binaural_ratio = 0.015   # quiet background → softer binaurals
    else:
        binaural_ratio = 0.020

    binaural_amp = np.clip(mix_amp * binaural_ratio, 0.5, 30.0)

    # --- Spectral masking check ---
    warnings = []
    import soundfile as sf
    if carriers:
        try:
            with sf.SoundFile(path) as f:
                sr = f.samplerate
                data = f.read(frames=min(f.frames, int(60 * sr)),
                              dtype="float32", always_2d=True)
            y = data.mean(axis=1)
            warnings = _masking_check(y, sr, carriers, binaural_amp, mix_amp)
            # If any carrier is masked, boost binaural by 50%
            if any("loud band" in w for w in warnings):
                binaural_amp = np.clip(binaural_amp * 1.5, 0.5, 30.0)
        except Exception:
            pass

    # Round to 1 decimal
    mix_amp      = round(float(mix_amp),      1)
    pink_amp     = round(float(pink_amp),     1)
    binaural_amp = round(float(binaural_amp), 1)

    # --- Explanation ---
    db_mix_to_bin = 20 * np.log10(binaural_amp / mix_amp) if mix_amp > 0 else 0
    db_mix_to_pink = 20 * np.log10(pink_amp / mix_amp) if mix_amp > 0 else 0
    explanation = (
        f"Background: {profile.audio_type.value}  "
        f"RMS={profile.rms_dbfs:.1f} dBFS  "
        f"centroid={profile.spectral_centroid_hz:.0f} Hz\n"
        f"  mix/{mix_amp}: background at target {target_rms_dbfs} dBFS\n"
        f"  pink/{pink_amp}: spectral complement "
        f"({db_mix_to_pink:.0f} dB below mix)\n"
        f"  binaural/{binaural_amp}: "
        f"entrainment ({db_mix_to_bin:.0f} dB below mix)"
    )

    return AmplitudeProposal(
        mix=mix_amp,
        pink=pink_amp,
        binaural=binaural_amp,
        audio_type=profile.audio_type.value,
        rms_dbfs=profile.rms_dbfs,
        peak_dbfs=profile.peak_dbfs,
        spectral_centroid_hz=profile.spectral_centroid_hz,
        explanation=explanation,
        warnings=warnings,
    )


def _masking_check(
    y: np.ndarray,
    sr: int,
    carriers: List[float],
    binaural_amp: float,
    mix_amp: float,
    band_hz: float = 100.0,
    threshold_dbfs: float = -20.0,
) -> List[str]:
    """Check if any carrier frequency falls in a loud band of the background.

    Returns a list of warning strings, one per problematic carrier.
    """
    from scipy.signal import welch

    _, psd = welch(y.astype(np.float64), fs=sr, nperseg=4096)
    freqs = np.fft.rfftfreq(4096, d=1.0 / sr)
    if len(freqs) != len(psd):
        freqs = np.linspace(0, sr / 2, len(psd))

    peak = np.max(np.abs(y))
    if peak < 1e-9:
        return []

    # Normalise PSD to dBFS-equivalent
    psd_db = 10 * np.log10(psd / (peak ** 2 + 1e-30) + 1e-30)

    warnings = []
    for carrier in carriers:
        lo = max(0, carrier - band_hz / 2)
        hi = carrier + band_hz / 2
        mask = (freqs >= lo) & (freqs <= hi)
        if not mask.any():
            continue
        band_level = float(np.max(psd_db[mask]))
        if band_level > threshold_dbfs:
            warnings.append(
                f"carrier {carrier:.1f} Hz falls in a loud band of the background "
                f"in a loud band of the background ({band_level:.0f} dBFS within ±{band_hz/2:.0f} Hz). "
                f"binaural_amp boosted 50% → binaural/{binaural_amp * 1.5:.1f}. "
                f"Adjust if the tones feel distracting."
            )
    return warnings


# ---------------------------------------------------------------------------
# .sbg text patcher
# ---------------------------------------------------------------------------

# Patterns that match amplitude specs inside a .sbg file.
# We are careful NOT to match inside comments (lines starting with #).
_RE_MIX      = re.compile(r'\bmix/(\d+(?:\.\d+)?)\b')
_RE_PINK     = re.compile(r'\bpink/(\d+(?:\.\d+)?)\b')
# binaural: carrier[+-]beat/amp  — amp is the LAST /N group
_RE_BINAURAL = re.compile(r'(\d+(?:\.\d+)?[+-]\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)')
# spin: spin:width+freq/amp
_RE_SPIN     = re.compile(r'(spin:\d+(?:\.\d+)?\+\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)')


def _patch_sbg(text: str, proposal: AmplitudeProposal) -> tuple[str, dict]:
    """Return (patched_text, substitution_counts)."""
    stats = {"mix": 0, "pink": 0, "binaural": 0, "spin": 0}
    lines_out = []

    for line in text.splitlines(keepends=True):
        stripped = line.lstrip()
        if stripped.startswith("#"):
            lines_out.append(line)
            continue

        def _sub_mix(m):
            stats["mix"] += 1
            return f"mix/{proposal.mix:.1f}"

        def _sub_pink(m):
            stats["pink"] += 1
            return f"pink/{proposal.pink:.1f}"

        def _sub_binaural(m):
            stats["binaural"] += 1
            return f"{m.group(1)}/{proposal.binaural:.1f}"

        def _sub_spin(m):
            stats["spin"] += 1
            return f"{m.group(1)}/{proposal.binaural:.1f}"

        line = _RE_MIX.sub(_sub_mix, line)
        line = _RE_PINK.sub(_sub_pink, line)
        line = _RE_SPIN.sub(_sub_spin, line)
        line = _RE_BINAURAL.sub(_sub_binaural, line)
        lines_out.append(line)

    return "".join(lines_out), stats
