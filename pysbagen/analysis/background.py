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

    # Apply proposal to .sbg content in memory (no file I/O)
    content = open("session.sbg").read()
    patched = patch_sbg_content(content, proposal)
"""

from __future__ import annotations

import dataclasses
import re
import warnings as _warnings
from typing import Dict, List, Optional

import numpy as np


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclasses.dataclass
class AmplitudeProposal:
    """Proposed amplitudes for a binaural session with a background track."""

    mix: float          # mix/N  — background volume
    pink: float         # pink/N — pink noise complement
    binaural: float     # binaural/N — representative carrier amplitude (max per-carrier)

    audio_type: str
    rms_dbfs: float
    peak_dbfs: float
    spectral_centroid_hz: float

    explanation: str           # human-readable reasoning
    warnings: List[str]        # spectral masking warnings per carrier

    binaural_per_carrier: Dict[float, float] = dataclasses.field(default_factory=dict)
    # {carrier_hz: amp} — empty when no carriers given or no optimizer used.
    # When non-empty, apply_to_sbg() uses these values instead of the scalar binaural.

    def sbg_lines(self) -> str:
        """Return ready-to-use SBG amplitude specs."""
        lines = [f"mix/{self.mix:.1f}"]
        if self.pink > 0:
            lines.append(f"pink/{self.pink:.1f}")
        if self.binaural_per_carrier:
            for fc, amp in sorted(self.binaural_per_carrier.items()):
                lines.append(f"# binaural amplitude at {fc:.0f} Hz: {amp:.1f}%")
        else:
            lines.append(f"# binaural amplitude: {self.binaural:.1f}%")
            lines.append(f"# (apply to each binaural voice, e.g. 100+4/{self.binaural:.1f})")
        return "\n".join(lines)

    def __str__(self) -> str:
        lines = ["Suggested amplitudes:"]
        lines.append(f"  mix/{self.mix:.1f}")
        lines.append(f"  pink/{self.pink:.1f}")
        if self.binaural_per_carrier:
            lines.append(f"  binaural (per carrier):")
            for fc, amp in sorted(self.binaural_per_carrier.items()):
                lines.append(f"    {fc:.0f} Hz → {amp:.1f}")
        else:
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
    binaural_margin_db: float = 12.0,
    binaural_ceiling_db: float = 20.0,
    optimizer=None,   # Optional[PsychoacousticOptimizer]
) -> AmplitudeProposal:
    """Analyse a background audio file and propose balanced amplitudes.

    Args:
        path:                  Path to OGG/WAV/MP3 background file.
        carriers:              List of binaural carrier frequencies (Hz).
                               Used to measure masking at the exact carrier bands.
                               If None, checks a default range (50-400 Hz).
        target_rms_dbfs:       Target RMS for the mix in the final output
                               (default -12 dBFS).
        max_duration_s:        Only analyse the first N seconds (for speed).
        binaural_margin_db:    How many dB the binaural tone should be above the
                               noise floor in the critical band around the carrier
                               (default 12 dB = clearly audible, not intrusive).
        binaural_ceiling_db:   Maximum dB below the mix for binaural voices
                               (default 20). Lower → quieter, more subtle
                               entrainment. Higher → louder, more assertive tones.
        optimizer:             Optional PsychoacousticOptimizer. When provided,
                               each carrier's binaural amplitude is multiplied by
                               optimizer.weight(carrier_hz), subject to
                               binaural_ceiling_db.

    Returns:
        AmplitudeProposal with mix/pink/binaural values and reasoning.
    """
    from pysbagen.analysis.audio_type import classify_file

    profile = classify_file(path, max_duration_s=max_duration_s)
    return _propose(
        profile, carriers or [], target_rms_dbfs, path,
        binaural_margin_db, binaural_ceiling_db, optimizer,
    )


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
      - carrier±beat/N → carrier±beat/<per-carrier amp or proposal.binaural>
      - spin:W+F/N → spin:W+F/<proposal.binaural>

    When proposal.binaural_per_carrier is non-empty, each binaural voice gets
    its carrier-specific amplitude. Lines starting with '#' are left unchanged.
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


def patch_sbg_content(text: str, proposal: AmplitudeProposal) -> str:
    """Apply an AmplitudeProposal to .sbg text content and return the patched string.

    Like apply_to_sbg() but operates entirely in memory — no file I/O.
    Useful when the .sbg content is already loaded, generated programmatically,
    or needs to be post-processed before writing.

    When proposal.binaural_per_carrier is non-empty, each binaural voice gets
    its carrier-specific amplitude (same logic as apply_to_sbg).

    Args:
        text:     Raw .sbg file content as a string.
        proposal: AmplitudeProposal from analyze_background().

    Returns:
        Patched .sbg content as a string.

    Example::

        import pysbagen

        content = open("session.sbg").read()
        proposal = pysbagen.analyze_background("rain.ogg", carriers=[100.0, 200.0])
        patched = pysbagen.patch_sbg_content(content, proposal)
        # use patched directly, e.g. pass to SBGParser or write conditionally
    """
    patched, _ = _patch_sbg(text, proposal)
    return patched


# ---------------------------------------------------------------------------
# Amplitude proposal logic
# ---------------------------------------------------------------------------

def _propose(
    profile,
    carriers: List[float],
    target_rms_dbfs: float,
    path: str,
    binaural_margin_db: float = 12.0,
    binaural_ceiling_db: float = 20.0,
    optimizer=None,
) -> AmplitudeProposal:
    from pysbagen.analysis.audio_type import AudioType

    atype = profile.audio_type

    # --- MIX amplitude ---
    rms_db = profile.rms_dbfs
    delta_db = target_rms_dbfs - rms_db
    mix_amp = np.clip(100.0 * (10 ** (delta_db / 20.0)), 20.0, 200.0)

    # --- PINK amplitude ---
    if atype == AudioType.NATURE_NOISE:
        if profile.spectral_centroid_hz < 800:
            pink_ratio = 0.05
        else:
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
    binaural_per_carrier, warnings = _binaural_for_audibility(
        path, mix_amp, carriers, binaural_margin_db, binaural_ceiling_db, optimizer=optimizer
    )

    if binaural_per_carrier:
        binaural_amp = max(binaural_per_carrier.values())
    else:
        binaural_amp = float(np.clip(mix_amp * 0.10, 0.5, 50.0))

    # Round to 1 decimal
    mix_amp      = round(float(mix_amp),      1)
    pink_amp     = round(float(pink_amp),     1)
    binaural_amp = round(float(binaural_amp), 1)
    binaural_per_carrier = {fc: round(amp, 1) for fc, amp in binaural_per_carrier.items()}

    # --- Explanation ---
    db_mix_to_bin  = 20 * np.log10(binaural_amp / mix_amp) if mix_amp > 0 else 0
    db_mix_to_pink = 20 * np.log10(pink_amp / mix_amp)     if mix_amp > 0 else 0
    explanation = (
        f"Background: {profile.audio_type.value}  "
        f"RMS={profile.rms_dbfs:.1f} dBFS  "
        f"centroid={profile.spectral_centroid_hz:.0f} Hz\n"
        f"  mix/{mix_amp}: background at target {target_rms_dbfs} dBFS\n"
        f"  pink/{pink_amp}: spectral complement "
        f"({db_mix_to_pink:.0f} dB below mix)\n"
        f"  binaural/{binaural_amp}: "
        f"+{binaural_margin_db:.0f} dB above noise floor at carrier band "
        f"({db_mix_to_bin:.0f} dB below mix)"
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
        binaural_per_carrier=binaural_per_carrier,
    )


def _binaural_for_audibility(
    path: str,
    mix_amp: float,
    carriers: List[float],
    margin_db: float,
    ceiling_db: float = 20.0,
    band_hz: float = 100.0,
    optimizer=None,
) -> tuple:
    """Compute per-carrier binaural amplitudes (%) and masking warnings.

    The synthesis chain maps:
      mix output amplitude  = audio_sample * mix_amp/100
      binaural peak output  = binaural_amp/100   →  RMS = binaural_amp/(100*√2)

    Audibility condition (tone in noise, critical-band masking):
      binaural_rms  ≥  noise_rms_in_band * 10^(margin_db/20)

    Solving for binaural_amp:
      binaural_amp = √2 * mix_amp * √(PSD(f_carrier) * band_hz) * 10^(margin_db/20)

    floor_amp = binaural_amp (from masking formula above)
    max_amp   = mix_amp * 10^(-ceiling_db/20)

    Each carrier is clamped to [floor_amp, max_amp] after applying the optimizer
    weight. When floor_amp > max_amp, the background is so dense that the minimum
    audible binaural exceeds the ceiling — a warning is emitted and max_amp is used.

    Args:
        path:       Background audio file.
        mix_amp:    Mix amplitude (0-100%) already computed.
        carriers:   Binaural carrier frequencies in Hz (empty → default range).
        margin_db:  dB above noise floor for clear audibility (default 12).
        ceiling_db: Max dB below the mix for binaural voices (default 20).
        band_hz:    Critical band width in Hz (default 100).
        optimizer:  Optional PsychoacousticOptimizer.

    Returns:
        ({carrier_hz: binaural_amp, ...}, warnings)
        Empty dict when no detectable energy (fallback applied in _propose).
    """
    import soundfile as sf
    from scipy.signal import welch

    check_freqs = list(carriers) if carriers else [75.0, 150.0, 250.0, 350.0]
    warn_msgs = []
    max_amp = float(mix_amp * (10.0 ** (-ceiling_db / 20.0)))

    try:
        with sf.SoundFile(path) as f:
            sr = f.samplerate
            data = f.read(frames=min(f.frames, int(60 * sr)),
                          dtype="float32", always_2d=True)
        y = data.mean(axis=1).astype(np.float64)

        freqs, psd = welch(y, fs=sr, nperseg=4096)
        df = float(freqs[1] - freqs[0])

        result: Dict[float, float] = {}
        any_energy = False

        for fc in check_freqs:
            lo = max(0.0, fc - band_hz / 2)
            hi = fc + band_hz / 2
            mask = (freqs >= lo) & (freqs <= hi)
            if not mask.any():
                continue
            power = float(np.sum(psd[mask]) * df)
            if power < 1e-30:
                continue

            any_energy = True
            noise_rms = np.sqrt(power)
            floor_amp = float(
                np.sqrt(2.0) * mix_amp * noise_rms * (10.0 ** (margin_db / 20.0))
            )

            amp = floor_amp
            if optimizer is not None:
                amp *= optimizer.weight(fc)

            # Perceptual floor/ceiling clamp
            if floor_amp > max_amp:
                warn_msgs.append(
                    f"carrier {fc:.0f} Hz: noise floor so loud that binaural may be "
                    f"perceptible as a tone even at minimum audibility margin. "
                    f"Consider decreasing --binaural-ceiling or choosing a different carrier."
                )
                amp = max_amp
            else:
                amp = float(np.clip(amp, floor_amp, max_amp))

            # Physical safety cap
            amp = float(np.clip(amp, 0.5, 50.0))
            result[fc] = amp

            # Warning if band is unusually loud
            peak = np.max(y)
            if peak > 1e-9:
                band_db = 10 * np.log10(power / (peak ** 2 + 1e-30) + 1e-30)
                if band_db > -20.0:
                    warn_msgs.append(
                        f"carrier {fc:.0f} Hz: loud background band "
                        f"({band_db:.0f} dB). Binaural amplitude computed "
                        f"from actual noise floor."
                    )

        if not any_energy:
            return {}, warn_msgs

        return result, warn_msgs

    except Exception:
        return {}, warn_msgs


# ---------------------------------------------------------------------------
# .sbg carrier extractor
# ---------------------------------------------------------------------------

def extract_carriers_from_sbg(sbg_path: str) -> List[float]:
    """Return sorted unique binaural carrier frequencies found in a .sbg file.

    Parses the file with SBGParser and collects the carrier frequency from
    every Voice with VoiceType.BINAURAL, across all periods and all name defs.
    Returns an empty list if the file has no binaural voices or cannot be parsed.

    Args:
        sbg_path: Path to the .sbg file.

    Returns:
        Sorted list of unique carrier frequencies in Hz.

    Example::

        carriers = extract_carriers_from_sbg("session.sbg")
        proposal = analyze_background("rain.ogg", carriers=carriers)
    """
    try:
        from pysbagen.parsing.parser import SBGParser
        from pysbagen.core.voice import VoiceType
        from pysbagen.core.sequence import VoiceSet

        seq = SBGParser().parse_file(sbg_path)
        seen: set = set()

        for period in seq.periods:
            for voice in list(period.v0) + list(period.v1):
                if voice.typ == VoiceType.BINAURAL and voice.carr > 0:
                    seen.add(voice.carr)

        for defn in seq.name_defs.values():
            if isinstance(defn, VoiceSet):
                for voice in defn.voices:
                    if voice.typ == VoiceType.BINAURAL and voice.carr > 0:
                        seen.add(voice.carr)

        return sorted(seen)
    except Exception:
        return []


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
            spec = m.group(1)           # e.g. "200+4"
            if proposal.binaural_per_carrier:
                try:
                    fc = float(re.split(r"[+-]", spec)[0])
                    amp = proposal.binaural_per_carrier.get(fc, proposal.binaural)
                except (ValueError, IndexError):
                    amp = proposal.binaural
            else:
                amp = proposal.binaural
            return f"{spec}/{amp:.1f}"

        def _sub_spin(m):
            stats["spin"] += 1
            spec = m.group(1)           # e.g. "spin:10+200"
            if proposal.binaural_per_carrier:
                # Use the closest carrier in the dict
                try:
                    freq_str = spec.split("+", 1)[1]
                    spin_freq = float(freq_str)
                    closest = min(proposal.binaural_per_carrier, key=lambda k: abs(k - spin_freq))
                    amp = proposal.binaural_per_carrier[closest]
                except (ValueError, IndexError):
                    amp = proposal.binaural
            else:
                amp = proposal.binaural
            return f"{spec}/{amp:.1f}"

        line = _RE_MIX.sub(_sub_mix, line)
        line = _RE_PINK.sub(_sub_pink, line)
        line = _RE_SPIN.sub(_sub_spin, line)
        line = _RE_BINAURAL.sub(_sub_binaural, line)
        lines_out.append(line)

    return "".join(lines_out), stats
