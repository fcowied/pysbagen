"""Unit tests for PinkNoiseGenerator (port of C's noise2())."""

import numpy as np
import pytest

from pysbagen._core.pink_noise import (
    NS_ADJ,
    NS_BANDS,
    PinkNoiseGenerator,
)


# ---------------------------------------------------------------------------
# Basic behaviour
# ---------------------------------------------------------------------------

def test_next_sample_returns_int():
    gen = PinkNoiseGenerator()
    assert isinstance(gen.next_sample(), int)


def test_samples_vary():
    gen = PinkNoiseGenerator()
    samples = [gen.next_sample() for _ in range(100)]
    assert len(set(samples)) > 10


def test_reset_reproducibility():
    """After reset, the sequence restarts identically."""
    gen = PinkNoiseGenerator()
    first_run = [gen.next_sample() for _ in range(50)]
    gen.reset()
    second_run = [gen.next_sample() for _ in range(50)]
    assert first_run == second_run


def test_generate_block_matches_next_sample():
    """generate_block() must produce the same values as next_sample() calls."""
    gen_a = PinkNoiseGenerator()
    block = gen_a.generate_block(200)

    gen_b = PinkNoiseGenerator()
    expected = np.array([gen_b.next_sample() for _ in range(200)], dtype=np.int64)

    np.testing.assert_array_equal(block, expected)


def test_generate_large_block():
    gen = PinkNoiseGenerator()
    block = gen.generate_block(10000)
    assert block.shape == (10000,)
    assert block.dtype == np.int64


# ---------------------------------------------------------------------------
# Amplitude range (matches C's noise_buf: ±~16000)
# ---------------------------------------------------------------------------

_ST_AMP = 0x7FFFF  # 524287 — same as sine-table amplitude


def test_output_range():
    """Samples must not exceed ±ST_AMP (same scale as the sine table).

    noise2() computes `tot >> NS_ADJ` where tot is a 32-bit int bounded by
    NS_AMP = ST_AMP << NS_ADJ, so the result is in [-ST_AMP, ST_AMP] = ±524287.
    In practice the signal is much smaller (RMS ~ tens of thousands); this test
    checks only that the generator doesn't produce runaway values.
    """
    gen = PinkNoiseGenerator()
    samples = np.array([gen.next_sample() for _ in range(44100)], dtype=np.int64)
    assert samples.max() <= _ST_AMP, f"max={samples.max()} exceeds ST_AMP={_ST_AMP}"
    assert samples.min() >= -_ST_AMP, f"min={samples.min()} below -ST_AMP={-_ST_AMP}"


def test_output_not_silent():
    """Generator must produce non-trivial amplitude."""
    gen = PinkNoiseGenerator()
    samples = np.array([gen.next_sample() for _ in range(1000)], dtype=np.int64)
    rms = np.sqrt(np.mean(samples.astype(np.float64) ** 2))
    assert rms > 100, f"RMS={rms:.1f} is too low — generator may be broken"


# ---------------------------------------------------------------------------
# Spectral slope — the key quality check
# ---------------------------------------------------------------------------

def _spectral_slope_db_per_octave(samples: np.ndarray, sr: int = 44100) -> float:
    """Estimate spectral slope in dB/octave via log-log linear regression.

    Uses Welch PSD and fits a line in log(freq) vs log(power) space.
    Excludes DC and frequencies above Nyquist/2 to avoid edge artefacts.
    """
    from scipy.signal import welch

    freqs, psd = welch(samples.astype(np.float64), fs=sr, nperseg=4096)

    # Keep 20Hz–10kHz for a clean octave range
    mask = (freqs >= 20) & (freqs <= 10000)
    freqs = freqs[mask]
    psd = psd[mask]

    log_f = np.log2(freqs)
    log_p = np.log10(psd)

    # Linear regression: slope in dB/octave (log2 x-axis, log10 y-axis)
    coeffs = np.polyfit(log_f, log_p, 1)
    # Convert slope from log10(power)/log2(f) to dB/octave:
    # dB = 10*log10(power), so multiply by 10
    return coeffs[0] * 10


def test_spectral_slope():
    """Spectral slope must be ~-3 to -6 dB/octave (ideal pink noise: ~-3 dB/oct).

    C's noise2() produces slope ≈ -0.48 on the log2/log10 scale used here,
    which corresponds to ≈ -4.8 dB/octave — comfortably within ±2 dB of ideal.
    """
    gen = PinkNoiseGenerator()
    samples = gen.generate_block(44100 * 10)  # 10 seconds at 44100 Hz

    slope = _spectral_slope_db_per_octave(samples)
    # Accept -3 to -7 dB/oct — generous tolerance for short signals
    assert -7.0 <= slope <= -2.0, (
        f"Spectral slope {slope:.2f} dB/oct is outside expected range for pink noise. "
        "Old Voss-McCartney 8-band was ~-7 dB/oct; ideal is ~-3 dB/oct."
    )


def test_spectral_slope_better_than_old_voss():
    """C port must produce a flatter spectrum than the old 8-band Voss (~-7 dB/oct)."""
    gen = PinkNoiseGenerator()
    samples = gen.generate_block(44100 * 10)
    slope = _spectral_slope_db_per_octave(samples)
    # Old implementation was around -7; C port should be above -6
    assert slope > -6.0, (
        f"Slope {slope:.2f} dB/oct suggests the old brown-ish spectrum. "
        "C noise2() should produce a flatter, closer-to-pink result."
    )


@pytest.mark.parametrize("seed", [0, 2, -1, 131073, 2**70 + 13])
def test_split_blocks_and_scalar_calls(seed):
    """Block boundaries, resets and backend switches preserve every state variable."""
    actual = PinkNoiseGenerator(seed)
    reference = PinkNoiseGenerator(seed)
    for size in (0, 1, 511, 512, 513, 960, 1024, 4097):
        assert actual.next_sample() == reference.next_sample()
        samples = actual.generate_block(size)
        np.testing.assert_array_equal(samples, [reference.next_sample() for _ in range(size)])
        assert samples.dtype == np.int64
        assert samples.flags.writeable
        assert vars(actual) == vars(reference)
    actual.reset()
    np.testing.assert_array_equal(actual.generate_block(1024), PinkNoiseGenerator().generate_block(1024))


def test_optional_backend_switch(monkeypatch):
    """The Python path can continue a block rendered by the compiled extension."""
    from pysbagen._core import pink_noise

    generator = PinkNoiseGenerator()
    first = generator.generate_block(960)
    monkeypatch.setattr(pink_noise, "_native_block", None)
    last = generator.generate_block(1400)
    expected = PinkNoiseGenerator().generate_block(2360)
    np.testing.assert_array_equal(np.concatenate([first, last]), expected)
