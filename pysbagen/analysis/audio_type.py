"""Audio type classification for background audio files.

Classifies any audio file into one of five categories using signal-level
metrics (no ML), so results are deterministic and auditable.

Categories:
    nature_noise    — periodic natural sounds (waves, rain, wind, river)
    broadband_noise — flat-spectrum stationary noise (fan, AC, white noise)
    music_rhythmic  — music with a defined beat (electronic, percussion)
    music_tonal     — music without a strong beat (ambient, drone, classical)
    ambient         — mixed / unclassified

Usage::

    from pysbagen.analysis.audio_type import classify_file, classify_audio, AudioType

    audio_type = classify_file("background.ogg")
    print(audio_type)          # AudioType.NATURE_NOISE

    import numpy as np
    y, sr = soundfile.read("background.ogg", always_2d=False)
    if y.ndim == 2:
        y = y.mean(axis=1)
    result = classify_audio(y.astype(np.float32), sr)
    print(result.audio_type, result.period_s, result.spectral_flatness)
"""

from __future__ import annotations

import dataclasses
from enum import Enum
from typing import Optional

import numpy as np


class AudioType(str, Enum):
    NATURE_NOISE    = "nature_noise"
    BROADBAND_NOISE = "broadband_noise"
    MUSIC_RHYTHMIC  = "music_rhythmic"
    MUSIC_TONAL     = "music_tonal"
    AMBIENT         = "ambient"


@dataclasses.dataclass
class AudioProfile:
    """Full set of metrics produced by classify_audio()."""
    audio_type: AudioType

    # Spectral shape
    spectral_flatness: float   # 0 = tonal, 1 = noise
    spectral_centroid_hz: float

    # Dynamics
    rms_dbfs: float
    peak_dbfs: float
    dynamic_range_db: float    # p90 - p10 of per-window RMS (dB)

    # Periodicity
    period_s: Optional[float]  # dominant period in seconds, or None
    period_strength: float     # normalised autocorrelation peak [0, 1]

    # Band energy distribution (fraction of total power)
    band_sub_bass: float   # <80 Hz
    band_bass: float       # 80-300 Hz
    band_mid: float        # 300-2000 Hz
    band_hi_mid: float     # 2000-6000 Hz
    band_air: float        # >6000 Hz


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def classify_file(path: str, max_duration_s: float = 120.0) -> AudioProfile:
    """Load an audio file and classify it.

    Args:
        path:            Path to OGG/WAV/MP3 file.
        max_duration_s:  Only analyse the first N seconds (for speed).

    Returns:
        AudioProfile with audio_type and all intermediate metrics.
    """
    import soundfile as sf

    with sf.SoundFile(path) as f:
        sr = f.samplerate
        max_frames = int(max_duration_s * sr)
        data = f.read(frames=max_frames, dtype="float32", always_2d=True)

    y = data.mean(axis=1) if data.ndim == 2 else data.astype(np.float32)
    return classify_audio(y, sr)


def classify_audio(y: np.ndarray, sr: int) -> AudioProfile:
    """Classify pre-loaded mono audio.

    Args:
        y:   Mono float32 array, any length.
        sr:  Sample rate in Hz.

    Returns:
        AudioProfile with audio_type and all intermediate metrics.
    """
    y = np.asarray(y, dtype=np.float32)

    flatness         = _spectral_flatness(y, sr)
    centroid         = _spectral_centroid(y, sr)
    rms_db, peak_db  = _rms_peak(y)
    dyn_range        = _dynamic_range(y, sr)
    period_s, p_str  = _detect_period(y, sr)
    bands            = _band_energy(y, sr)
    audio_type       = _classify(flatness, centroid, period_s, p_str, dyn_range)

    return AudioProfile(
        audio_type=audio_type,
        spectral_flatness=float(flatness),
        spectral_centroid_hz=float(centroid),
        rms_dbfs=float(rms_db),
        peak_dbfs=float(peak_db),
        dynamic_range_db=float(dyn_range),
        period_s=period_s,
        period_strength=float(p_str),
        band_sub_bass=float(bands[0]),
        band_bass=float(bands[1]),
        band_mid=float(bands[2]),
        band_hi_mid=float(bands[3]),
        band_air=float(bands[4]),
    )


# ---------------------------------------------------------------------------
# Classification logic
# ---------------------------------------------------------------------------

def _classify(
    flatness: float,
    centroid: float,
    period_s: Optional[float],
    period_strength: float,
    dyn_range: float,
) -> AudioType:
    """Map metrics to an AudioType category.

    Decision tree (order matters):

    1. Flat spectrum (flatness > 0.30), no periodicity:
       flatness > 0.55 or centroid < 500 Hz → broadband_noise (AC, fan, white noise)
       otherwise → nature_noise (rain, river: flat but mid/high centroid)

    2. Strong periodicity (strength > 0.15) AND period < 8s:
       centroid < 1500 Hz  → nature_noise   (ocean, rain: energy in lows)
       centroid >= 1500 Hz → music_rhythmic  (drums, electronic: bright transients)

    3. Tonal with no periodicity (flatness < 0.05) → music_tonal

    4. Low dynamic range + moderate flatness (likely stationary) → broadband_noise

    5. Fallback → ambient
    """
    has_periodicity = (period_s is not None) and (period_strength > 0.15)

    # 1. Broadband noise — very flat spectrum with no strong periodicity.
    # Distinguish from nature noise (rain, river) which also looks flat but has
    # a mid/high centroid.  True broadband noise (AC, fan, white noise) has
    # either a very high flatness (> 0.55) or a low centroid (< 500 Hz).
    if flatness > 0.30 and not has_periodicity:
        if flatness > 0.55 or centroid < 500.0:
            return AudioType.BROADBAND_NOISE
        # Moderate flatness + mid/high centroid → treat as nature noise (rain, river)
        return AudioType.NATURE_NOISE

    # 2. Periodic signal
    if has_periodicity:
        if centroid < 1500.0:
            return AudioType.NATURE_NOISE
        else:
            return AudioType.MUSIC_RHYTHMIC

    # 3. Tonal / harmonic content, no clear rhythm
    if flatness < 0.05:
        return AudioType.MUSIC_TONAL

    # 4. Stationary noise that slipped through the flatness threshold
    if flatness > 0.15 and dyn_range < 6.0:
        return AudioType.BROADBAND_NOISE

    return AudioType.AMBIENT


# ---------------------------------------------------------------------------
# Signal metrics
# ---------------------------------------------------------------------------

def _spectral_flatness(y: np.ndarray, sr: int, nperseg: int = 4096) -> float:
    """Wiener entropy (geometric mean / arithmetic mean of PSD).

    Returns a value in [0, 1]: 0 = perfectly tonal, 1 = perfect noise.
    Averaged over multiple frames for stability.
    """
    from scipy.signal import welch

    _, psd = welch(y.astype(np.float64), fs=sr, nperseg=nperseg)
    psd = psd[psd > 0]
    if len(psd) < 4:
        return 0.5
    log_mean = np.mean(np.log(psd))
    arith_mean = np.mean(psd)
    geometric_mean = np.exp(log_mean)
    return float(np.clip(geometric_mean / (arith_mean + 1e-30), 0.0, 1.0))


def _spectral_centroid(y: np.ndarray, sr: int, nperseg: int = 4096) -> float:
    """Frequency centroid of the power spectrum in Hz."""
    from scipy.signal import welch

    freqs, psd = welch(y.astype(np.float64), fs=sr, nperseg=nperseg)
    total = np.sum(psd)
    if total < 1e-30:
        return 0.0
    return float(np.sum(freqs * psd) / total)


def _rms_peak(y: np.ndarray) -> tuple[float, float]:
    """Return (RMS dBFS, peak dBFS)."""
    rms = np.sqrt(np.mean(y.astype(np.float64) ** 2))
    peak = np.max(np.abs(y))
    rms_db  = 20 * np.log10(max(rms,  1e-9))
    peak_db = 20 * np.log10(max(peak, 1e-9))
    return float(rms_db), float(peak_db)


def _dynamic_range(y: np.ndarray, sr: int, window_s: float = 0.5) -> float:
    """P90 - P10 of per-window RMS (dB) — measures loudness variation."""
    win = max(1, int(window_s * sr))
    n_frames = len(y) // win
    if n_frames < 4:
        return 0.0
    frames = y[:n_frames * win].reshape(n_frames, win)
    rms_per_frame = np.sqrt(np.mean(frames.astype(np.float64) ** 2, axis=1))
    rms_per_frame = rms_per_frame[rms_per_frame > 1e-9]
    if len(rms_per_frame) < 2:
        return 0.0
    db = 20 * np.log10(rms_per_frame)
    return float(np.percentile(db, 90) - np.percentile(db, 10))


def _detect_period(
    y: np.ndarray,
    sr: int,
    min_period_s: float = 0.3,
    max_period_s: float = 12.0,
    analysis_s: float = 60.0,
) -> tuple[Optional[float], float]:
    """Detect the dominant periodic cycle via RMS envelope autocorrelation.

    Uses a downsampled RMS envelope to be fast even on long files.

    Returns:
        (period_s, strength) — period in seconds and normalised [0,1] strength.
        period_s is None if no clear periodicity found.
    """
    # Work on first analysis_s seconds only
    y_short = y[: int(analysis_s * sr)]

    # Downsample to RMS envelope at ~100 Hz (50ms windows)
    hop = max(1, sr // 100)
    n_frames = len(y_short) // hop
    if n_frames < 8:
        return None, 0.0
    frames = y_short[:n_frames * hop].reshape(n_frames, hop)
    env = np.sqrt(np.mean(frames.astype(np.float64) ** 2, axis=1))

    # Zero-mean autocorrelation
    env -= env.mean()
    std = env.std()
    if std < 1e-9:
        return None, 0.0
    env /= std

    acf = np.correlate(env, env, mode="full")
    acf = acf[len(acf) // 2:]          # positive lags only
    acf /= acf[0] + 1e-30              # normalise

    # Convert lag bounds to envelope-frame units
    env_sr = sr / hop
    min_lag = max(1, int(min_period_s * env_sr))
    max_lag = min(len(acf) - 1, int(max_period_s * env_sr))

    if min_lag >= max_lag:
        return None, 0.0

    segment = acf[min_lag:max_lag]
    peak_idx = int(np.argmax(segment))
    strength = float(segment[peak_idx])
    period_s = (peak_idx + min_lag) / env_sr

    if strength < 0.10:
        return None, float(strength)

    return float(period_s), float(strength)


def _band_energy(y: np.ndarray, sr: int, nperseg: int = 4096) -> list[float]:
    """Fractional power in five standard bands.

    Returns [sub_bass, bass, mid, hi_mid, air] each in [0, 1] summing to 1.
    Bands: <80, 80-300, 300-2000, 2000-6000, >6000 Hz.
    """
    from scipy.signal import welch

    freqs, psd = welch(y.astype(np.float64), fs=sr, nperseg=nperseg)
    total = np.sum(psd)
    if total < 1e-30:
        return [0.0, 0.0, 0.0, 0.0, 0.0]

    thresholds = [0, 80, 300, 2000, 6000, sr // 2 + 1]
    bands = []
    for lo, hi in zip(thresholds[:-1], thresholds[1:]):
        mask = (freqs >= lo) & (freqs < hi)
        bands.append(float(np.sum(psd[mask]) / total))
    return bands
