"""Automatic loop-point detection for audio files.

Finds start/end points in an audio file such that the transition
end→start is as seamless as possible, then writes a SBAGEN_LOOPER
Vorbis comment tag so OggLooper can loop the file automatically.

Tag format written: ``SBAGEN_LOOPER=d{start_s} s{duration_s} f{fade_s}``

where:
  d = datbase  (start of loop region in seconds)
  s = duration (length of loop in seconds — seg0 = seg1 = duration)
  f = fade     (crossfade duration in seconds)

Usage::

    from pysbagen.analysis.looper import find_loop_points, make_loopable

    # Just analyse
    candidates = find_loop_points("rain.ogg")
    for c in candidates[:3]:
        print(c)

    # Analyse + write tag
    make_loopable("rain.ogg", "rain-loop.ogg")
    make_loopable("track.ogg", "track-loop.ogg", min_loop_s=20, fade_s=3, preview=True)
"""

from __future__ import annotations

import dataclasses
import subprocess
import tempfile
import os
from typing import List, Optional, Tuple

import numpy as np


@dataclasses.dataclass
class LoopCandidate:
    """A candidate loop start/end pair with its quality score."""
    start_s: float          # loop start (= OggLooper's datbase)
    end_s: float            # loop end   (= start + duration)
    duration_s: float       # end_s - start_s
    score: float            # lower = better
    score_rms: float        # RMS continuity component
    score_spectral: float   # spectral similarity component
    score_waveform: float   # waveform correlation component

    def tag(self, fade_s: float = 2.0) -> str:
        """Return the SBAGEN_LOOPER tag value for this candidate."""
        return f"d{self.start_s:.3f} s{self.duration_s:.3f} f{fade_s:.3f}"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def find_loop_points(
    path: str,
    min_loop_s: float = 10.0,
    max_loop_s: float = 120.0,
    fade_s: float = 2.0,
    n_candidates: int = 3,
    audio_type_hint: Optional[str] = None,
) -> List[LoopCandidate]:
    """Find the best loop points for an audio file.

    Args:
        path:             Path to OGG/WAV/MP3 audio file.
        path:             Path to any supported audio file (OGG/WAV/MP3/FLAC/etc).
        min_loop_s:       Minimum acceptable loop duration in seconds.
        max_loop_s:       Maximum acceptable loop duration in seconds.
        fade_s:           Crossfade duration used in scoring (affects
                          the crossfade continuity check).
        n_candidates:     How many top candidates to return.
        audio_type_hint:  Force audio type ('nature_noise', 'broadband_noise',
                          'music_rhythmic', 'music_tonal', 'ambient').
                          If None, auto-detected.

    Returns:
        List of LoopCandidate sorted by score (best first).
    """
    import soundfile as sf
    from pysbagen.analysis.audio_type import classify_audio, AudioType

    with sf.SoundFile(path) as f:
        sr = f.samplerate
        total_frames = f.frames
        data = f.read(dtype="float32", always_2d=True)

    y = data.mean(axis=1)           # mono
    total_s = len(y) / sr

    # Classify
    if audio_type_hint:
        audio_type = AudioType(audio_type_hint)
        profile = None
    else:
        profile = classify_audio(y, sr)
        audio_type = profile.audio_type

    period_s = profile.period_s if profile else None

    # Build candidate pairs using the strategy appropriate for the audio type
    candidates = _find_candidates(
        y, sr, total_s, min_loop_s, max_loop_s, fade_s,
        audio_type, period_s, n_candidates,
    )
    return candidates


def make_loopable(
    input_path: str,
    output_path: Optional[str] = None,
    *,
    min_loop_s: float = 10.0,
    max_loop_s: float = 120.0,
    fade_s: float = 2.0,
    audio_type_hint: Optional[str] = None,
    preview: bool = False,
    verbose: bool = True,
) -> LoopCandidate:
    """Find the best loop point, write SBAGEN_LOOPER tag, save to output_path.

    Requires ``vorbiscomment`` or ``ffmpeg`` to be available on PATH.
    To install ffmpeg:
      - macOS: brew install ffmpeg
      - Ubuntu/Debian: sudo apt update && sudo apt install ffmpeg
      - Windows: choco install ffmpeg (or scoop install ffmpeg)

    Output must be an OGG file (the tag is a Vorbis comment).

    Args:
        input_path:       Source audio file.
        output_path:      Destination OGG file (default: input_path with
                          '-loop' inserted before the extension).
        min_loop_s:       Minimum loop duration.
        max_loop_s:       Maximum loop duration.
        fade_s:           Crossfade duration in seconds.
        audio_type_hint:  Force audio type classification.
        preview:          If True, also export a WAV preview of the loop point.
        verbose:          Print analysis summary.

    Returns:
        The LoopCandidate that was used.
    """
    import soundfile as sf
    from pysbagen.analysis.audio_type import classify_file, AudioType

    if output_path is None:
        base, ext = os.path.splitext(input_path)
        output_path = base + "-loop.ogg"

    # Analyse
    if audio_type_hint:
        audio_type = AudioType(audio_type_hint)
        period_s = None
    else:
        profile = classify_file(input_path)
        audio_type = profile.audio_type
        period_s = profile.period_s

    candidates = find_loop_points(
        input_path,
        min_loop_s=min_loop_s,
        max_loop_s=max_loop_s,
        fade_s=fade_s,
        audio_type_hint=audio_type.value,
    )

    if not candidates:
        raise RuntimeError(
            f"No suitable loop points found in {input_path!r}. "
            "Try reducing --min-loop or increasing --max-loop."
        )

    best = candidates[0]
    tag_value = best.tag(fade_s)

    if verbose:
        with sf.SoundFile(input_path) as f:
            total_s = f.frames / f.samplerate
            sr = f.samplerate
        print(f"Analysing {input_path} ({total_s:.0f}s, {sr}Hz)...")
        print(f"Type detected: {audio_type.value}", end="")
        if period_s:
            print(f" (natural period ~{period_s:.1f}s)")
        else:
            print()
        print()
        print(f"Top {len(candidates)} candidates:")
        for i, c in enumerate(candidates):
            marker = " ← RECOMMENDED" if i == 0 else ""
            note = "  [short loop]" if c.duration_s < 15 else ""
            print(
                f"  {i+1}. start={c.start_s:.1f}s  "
                f"duration={c.duration_s:.1f}s  "
                f"score={c.score:.3f}{marker}{note}"
            )
        print()
        print(f"Tag: SBAGEN_LOOPER={tag_value}")

    _write_looper_tag(input_path, output_path, tag_value, verbose=verbose)

    if preview:
        preview_path = output_path.replace(".ogg", "-preview.wav")
        _write_preview(input_path, best, fade_s, preview_path, verbose=verbose)

    return best


# ---------------------------------------------------------------------------
# Candidate generation
# ---------------------------------------------------------------------------

def _find_candidates(
    y: np.ndarray,
    sr: int,
    total_s: float,
    min_loop_s: float,
    max_loop_s: float,
    fade_s: float,
    audio_type,
    period_s: Optional[float],
    n_candidates: int,
) -> List[LoopCandidate]:
    from pysbagen.analysis.audio_type import AudioType

    # Clamp max_loop_s to what's actually available
    max_loop_s = min(max_loop_s, total_s * 0.85)

    if audio_type == AudioType.BROADBAND_NOISE:
        return _candidates_broadband(y, sr, total_s, min_loop_s, max_loop_s, fade_s, n_candidates)

    if audio_type == AudioType.NATURE_NOISE and period_s and period_s > 0:
        return _candidates_periodic(y, sr, total_s, min_loop_s, max_loop_s, fade_s, period_s, n_candidates)

    if audio_type == AudioType.MUSIC_RHYTHMIC:
        return _candidates_rhythmic(y, sr, total_s, min_loop_s, max_loop_s, fade_s, n_candidates)

    # MUSIC_TONAL, AMBIENT, fallback
    return _candidates_spectral(y, sr, total_s, min_loop_s, max_loop_s, fade_s, n_candidates)


def _candidates_broadband(y, sr, total_s, min_loop_s, max_loop_s, fade_s, n_candidates):
    """Broadband noise: prefer long loops, any start point is fine."""
    candidates = []
    # Try a handful of start points, prefer long duration
    for start_s in [5.0, total_s * 0.05, total_s * 0.10, 10.0]:
        start_s = max(fade_s * 2, start_s)
        for dur in [min(max_loop_s, total_s * 0.80),
                    min(max_loop_s, total_s * 0.60),
                    min(max_loop_s, total_s * 0.40)]:
            if dur < min_loop_s:
                continue
            end_s = start_s + dur
            if end_s + fade_s > total_s:
                continue
            score, sr_score, ss_score, sw_score = _score_pair(y, sr, start_s, end_s, fade_s)
            candidates.append(LoopCandidate(
                start_s=start_s, end_s=end_s, duration_s=dur,
                score=score, score_rms=sr_score,
                score_spectral=ss_score, score_waveform=sw_score,
            ))

    candidates.sort(key=lambda c: c.score)
    return _deduplicate(candidates)[:n_candidates]


def _candidates_periodic(y, sr, total_s, min_loop_s, max_loop_s, fade_s, period_s, n_candidates):
    """Nature noise with periodicity: prefer multiples of the natural period."""
    candidates = []
    # Try several start points
    start_offsets = [period_s, period_s * 2, period_s * 3,
                     total_s * 0.05, total_s * 0.10]
    for start_s in start_offsets:
        start_s = max(fade_s * 2, start_s)
        # Try loop durations that are multiples of the period
        n_min = max(1, int(min_loop_s / period_s))
        n_max = int(max_loop_s / period_s)
        for n_periods in range(n_min, n_max + 1):
            dur = n_periods * period_s
            if dur < min_loop_s or dur > max_loop_s:
                continue
            end_s = start_s + dur
            if end_s + fade_s > total_s:
                continue
            score, sr_score, ss_score, sw_score = _score_pair(y, sr, start_s, end_s, fade_s)
            candidates.append(LoopCandidate(
                start_s=start_s, end_s=end_s, duration_s=dur,
                score=score, score_rms=sr_score,
                score_spectral=ss_score, score_waveform=sw_score,
            ))

    # Fallback to exhaustive search if we didn't find enough
    if len(candidates) < n_candidates:
        candidates += _candidates_spectral(y, sr, total_s, min_loop_s, max_loop_s, fade_s, n_candidates)

    candidates.sort(key=lambda c: c.score)
    return _deduplicate(candidates)[:n_candidates]


def _candidates_rhythmic(y, sr, total_s, min_loop_s, max_loop_s, fade_s, n_candidates):
    """Music with beat: try to detect BPM and align loop points to bars."""
    try:
        import librosa
        tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
        beat_s = 60.0 / float(tempo)
        bar_s = beat_s * 4
    except Exception:
        bar_s = None

    candidates = []
    if bar_s and bar_s > 0:
        for start_s in [bar_s * 2, bar_s * 4, bar_s * 8]:
            start_s = max(fade_s * 2, start_s)
            for n_bars in range(max(1, int(min_loop_s / bar_s)),
                                int(max_loop_s / bar_s) + 1):
                dur = n_bars * bar_s
                if dur < min_loop_s or dur > max_loop_s:
                    continue
                end_s = start_s + dur
                if end_s + fade_s > total_s:
                    continue
                score, sr_score, ss_score, sw_score = _score_pair(y, sr, start_s, end_s, fade_s)
                candidates.append(LoopCandidate(
                    start_s=start_s, end_s=end_s, duration_s=dur,
                    score=score, score_rms=sr_score,
                    score_spectral=ss_score, score_waveform=sw_score,
                ))

    if len(candidates) < n_candidates:
        candidates += _candidates_spectral(y, sr, total_s, min_loop_s, max_loop_s, fade_s, n_candidates)

    candidates.sort(key=lambda c: c.score)
    return _deduplicate(candidates)[:n_candidates]


def _candidates_spectral(y, sr, total_s, min_loop_s, max_loop_s, fade_s, n_candidates):
    """Generic exhaustive search using spectral + RMS similarity."""
    candidates = []

    # Sample a grid of start/end pairs (avoid O(n²) exhaustive search)
    n_steps = 20
    start_min = fade_s * 2
    start_max = total_s * 0.70

    starts = np.linspace(start_min, start_max, n_steps)
    for start_s in starts:
        # Try a few loop durations spread across [min, max]
        for dur in np.linspace(min_loop_s, min(max_loop_s, total_s * 0.80 - start_s), 6):
            if dur < min_loop_s:
                continue
            end_s = start_s + dur
            if end_s + fade_s > total_s:
                continue
            score, sr_score, ss_score, sw_score = _score_pair(y, sr, start_s, end_s, fade_s)
            candidates.append(LoopCandidate(
                start_s=float(start_s), end_s=float(end_s), duration_s=float(dur),
                score=score, score_rms=sr_score,
                score_spectral=ss_score, score_waveform=sw_score,
            ))

    candidates.sort(key=lambda c: c.score)
    return _deduplicate(candidates)[:n_candidates]


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def _score_pair(
    y: np.ndarray,
    sr: int,
    start_s: float,
    end_s: float,
    fade_s: float,
    window_s: float = 0.5,
) -> Tuple[float, float, float, float]:
    """Score a (start, end) loop point pair. Lower = better seam.

    Returns (total, rms_score, spectral_score, waveform_score).
    """
    win = int(window_s * sr)
    fade = int(fade_s * sr)

    i_start = int(start_s * sr)
    i_end   = int(end_s   * sr)

    n = len(y)
    # Guard: need enough context on both sides
    if i_start < win or i_end + win > n or i_end - i_start < 2 * win:
        return 1.0, 1.0, 1.0, 1.0

    seg_at_end   = y[i_end   - win : i_end]
    seg_at_start = y[i_start : i_start + win]

    # 1. RMS continuity: volume jump at the seam
    rms_end   = np.sqrt(np.mean(seg_at_end.astype(np.float64)   ** 2)) + 1e-9
    rms_start = np.sqrt(np.mean(seg_at_start.astype(np.float64) ** 2)) + 1e-9
    rms_score = abs(rms_end - rms_start) / max(rms_end, rms_start)

    # 2. Spectral similarity: cosine distance of STFT magnitudes
    from scipy.signal import welch
    _, psd_end   = welch(seg_at_end.astype(np.float64),   fs=sr, nperseg=min(win, 1024))
    _, psd_start = welch(seg_at_start.astype(np.float64), fs=sr, nperseg=min(win, 1024))
    norm_e = np.linalg.norm(psd_end)
    norm_s = np.linalg.norm(psd_start)
    if norm_e < 1e-12 or norm_s < 1e-12:
        spectral_score = 1.0
    else:
        cosine_sim = np.dot(psd_end, psd_start) / (norm_e * norm_s)
        spectral_score = float(1.0 - np.clip(cosine_sim, 0.0, 1.0))

    # 3. Waveform correlation: cross-correlation of the seam region (50ms)
    xc_win = min(win, int(0.05 * sr))
    xc_end   = y[i_end   - xc_win : i_end].astype(np.float64)
    xc_start = y[i_start : i_start + xc_win].astype(np.float64)
    if xc_end.std() < 1e-9 or xc_start.std() < 1e-9:
        waveform_score = 1.0
    else:
        corr = np.corrcoef(xc_end, xc_start)[0, 1]
        waveform_score = float(1.0 - np.clip(corr, -1.0, 1.0)) * 0.5  # [0,1]

    # 4. Short-loop penalty: penalise loops shorter than 15s
    duration_s = end_s - start_s
    short_penalty = max(0.0, (15.0 - duration_s) / 15.0) * 0.3

    total = (0.35 * rms_score
             + 0.40 * spectral_score
             + 0.15 * waveform_score
             + 0.10 * short_penalty)

    return float(total), float(rms_score), float(spectral_score), float(waveform_score)


def _deduplicate(
    candidates: List[LoopCandidate],
    min_distance_s: float = 2.0,
) -> List[LoopCandidate]:
    """Remove candidates that are too close to a better one."""
    kept = []
    for c in candidates:
        too_close = any(
            abs(c.start_s - k.start_s) < min_distance_s
            and abs(c.end_s - k.end_s) < min_distance_s
            for k in kept
        )
        if not too_close:
            kept.append(c)
    return kept


# ---------------------------------------------------------------------------
# Tag writing
# ---------------------------------------------------------------------------

def _write_looper_tag(
    input_path: str,
    output_path: str,
    tag_value: str,
    verbose: bool = True,
) -> None:
    """Write SBAGEN_LOOPER tag to output OGG using vorbiscomment or ffmpeg."""
    # Check if the file is an Ogg container by looking for the "OggS" magic bytes.
    is_ogg = False
    try:
        with open(input_path, "rb") as f:
            is_ogg = f.read(4) == b"OggS"
    except Exception:
        pass

    # Use vorbiscomment only if input is Ogg and the tool is available
    if is_ogg and _which("vorbiscomment"):
        _write_via_vorbiscomment(input_path, output_path, tag_value, verbose)
        return

    # Fallback: ffmpeg
    if _which("ffmpeg"):
        _write_via_ffmpeg(input_path, output_path, tag_value, verbose)
        return

    raise RuntimeError(
        "Neither 'vorbiscomment' nor 'ffmpeg' found on PATH. "
        "Please install one of them to write OGG tags:\n"
        "  - macOS: brew install ffmpeg vorbis-tools\n"
        "  - Ubuntu/Debian: sudo apt update && sudo apt install ffmpeg vorbis-tools\n"
        "  - Windows: choco install ffmpeg\n"
        "  - Arch Linux: sudo pacman -S ffmpeg vorbis-tools"
    )


def _write_via_vorbiscomment(input_path, output_path, tag_value, verbose):
    tag = f"SBAGEN_LOOPER={tag_value}"
    # vorbiscomment -w (write/replace) -t TAG in -o out
    cmd = ["vorbiscomment", "-w", "-t", tag, input_path, output_path]
    if verbose:
        print(f"Exporting {output_path}...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"vorbiscomment failed: {result.stderr.strip()}")


def _write_via_ffmpeg(input_path, output_path, tag_value, verbose):
    tag = f"SBAGEN_LOOPER={tag_value}"
    cmd = [
        "ffmpeg", "-y", "-i", input_path,
        "-c:a", "libvorbis",
        "-metadata", tag,
        output_path,
    ]
    if verbose:
        print(f"Exporting {output_path}...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {result.stderr.strip()}")


def _which(cmd: str) -> bool:
    """Return True if cmd is available on PATH."""
    import shutil
    return shutil.which(cmd) is not None


# ---------------------------------------------------------------------------
# Preview export
# ---------------------------------------------------------------------------

def _write_preview(
    input_path: str,
    candidate: LoopCandidate,
    fade_s: float,
    output_path: str,
    verbose: bool = True,
) -> None:
    """Export a short WAV demonstrating the loop seam with crossfade."""
    import soundfile as sf

    data, sr = sf.read(input_path, dtype="float32", always_2d=True)

    i_start = int(candidate.start_s * sr)
    i_end   = int(candidate.end_s   * sr)
    fade    = int(fade_s * sr)

    # Take a window: 3s before end + crossfade + 3s after start
    context = min(int(3 * sr), i_start, len(data) - i_end)
    before  = data[i_end - context - fade : i_end]
    after   = data[i_start : i_start + context + fade]

    # Simple linear crossfade
    xf_out  = np.linspace(1.0, 0.0, fade, dtype=np.float32).reshape(-1, 1)
    xf_in   = np.linspace(0.0, 1.0, fade, dtype=np.float32).reshape(-1, 1)
    before[-fade:] = before[-fade:] * xf_out + after[:fade] * xf_in

    preview = np.concatenate([before, after[fade:]], axis=0)
    sf.write(output_path, preview, sr)
    if verbose:
        print(f"Preview: {output_path}")
