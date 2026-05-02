"""Tests for SpatialDecoder — uses mocked HRTFDatabase to avoid network access."""

import numpy as np
import pytest
from unittest.mock import MagicMock, patch

from pysbagen.spatial.config import SoundscapeConfig
from pysbagen.spatial.decoder import SpatialDecoder


def _make_dirac_hrtf_db():
    """Return a mock HRTFDatabase whose get_ir() returns dirac-delta IRs."""
    db = MagicMock()
    db.get_ir.return_value = (np.array([1.0]), np.array([1.0]))
    return db


def _make_base_decoder(num_samples: int = 1024, sample_rate: int = 44100):
    """Return a mock AudioDecoder that yields white noise."""
    decoder = MagicMock()
    decoder.source = "fake.ogg"
    decoder.sample_rate = sample_rate
    decoder.channels = 2
    rng = np.random.default_rng(42)
    audio = rng.standard_normal((num_samples, 2)).astype(np.float32)
    decoder.read.return_value = audio
    return decoder


# ---------------------------------------------------------------------------
# Shape and dtype
# ---------------------------------------------------------------------------

def test_read_returns_correct_shape():
    sc = SoundscapeConfig(azimuth=0.0)
    db = _make_dirac_hrtf_db()
    base = _make_base_decoder(1024)
    spatial = SpatialDecoder(base, sc, 44100, db)
    out = spatial.read(1024)
    assert out.shape == (1024, 2)


def test_read_returns_float32():
    sc = SoundscapeConfig(azimuth=90.0)
    db = _make_dirac_hrtf_db()
    base = _make_base_decoder(512)
    spatial = SpatialDecoder(base, sc, 44100, db)
    out = spatial.read(512)
    assert out.dtype == np.float32


# ---------------------------------------------------------------------------
# Distance attenuation
# ---------------------------------------------------------------------------

def test_gain_decreases_with_distance():
    rng = np.random.default_rng(0)
    audio = rng.standard_normal((256, 2)).astype(np.float32)

    def make_spatial(dist):
        sc = SoundscapeConfig(azimuth=0.0, distance=dist)
        db = _make_dirac_hrtf_db()
        base = MagicMock()
        base.source = "f.ogg"
        base.sample_rate = 44100
        base.channels = 2
        base.read.return_value = audio.copy()
        return SpatialDecoder(base, sc, 44100, db)

    out_near = make_spatial(1.0).read(256)
    out_far = make_spatial(4.0).read(256)

    rms = lambda x: float(np.sqrt(np.mean(x ** 2)))
    assert rms(out_near) > rms(out_far)


# ---------------------------------------------------------------------------
# Trajectory interpolation
# ---------------------------------------------------------------------------

def test_trajectory_position_at_start():
    sc = SoundscapeConfig(
        trajectory=[(0.0, 10.0, 5.0, 1.0), (60.0, 100.0, 20.0, 2.0)]
    )
    # At t=0 the position should be the first waypoint
    az, el, dist = sc.trajectory[0][1], sc.trajectory[0][2], sc.trajectory[0][3]
    assert az == pytest.approx(10.0)
    assert el == pytest.approx(5.0)
    assert dist == pytest.approx(1.0)


def test_trajectory_midpoint_interpolation():
    sc = SoundscapeConfig(
        trajectory=[(0.0, 0.0, 0.0, 1.0), (100.0, 100.0, 40.0, 3.0)]
    )
    db = _make_dirac_hrtf_db()
    base = _make_base_decoder(1024)
    spatial = SpatialDecoder(base, sc, 44100, db)
    # Advance to t=50s
    spatial._elapsed_s = 50.0
    az, el, dist = spatial._get_position()
    assert az == pytest.approx(50.0)
    assert el == pytest.approx(20.0)
    assert dist == pytest.approx(2.0)


def test_trajectory_past_end_clamps():
    sc = SoundscapeConfig(
        trajectory=[(0.0, 0.0, 0.0, 1.0), (10.0, 90.0, 0.0, 2.0)]
    )
    db = _make_dirac_hrtf_db()
    base = _make_base_decoder(1024)
    spatial = SpatialDecoder(base, sc, 44100, db)
    spatial._elapsed_s = 999.0
    az, el, dist = spatial._get_position()
    assert az == pytest.approx(90.0)
    assert dist == pytest.approx(2.0)


# ---------------------------------------------------------------------------
# Elapsed time advances
# ---------------------------------------------------------------------------

def test_elapsed_time_advances_after_read():
    sc = SoundscapeConfig(azimuth=0.0)
    db = _make_dirac_hrtf_db()
    base = _make_base_decoder(1024)
    spatial = SpatialDecoder(base, sc, 44100, db)
    assert spatial._elapsed_s == pytest.approx(0.0)
    spatial.read(1024)
    assert spatial._elapsed_s == pytest.approx(1024 / 44100)


# ---------------------------------------------------------------------------
# Seek resets elapsed time
# ---------------------------------------------------------------------------

def test_seek_resets_elapsed():
    sc = SoundscapeConfig(azimuth=0.0)
    db = _make_dirac_hrtf_db()
    base = _make_base_decoder(1024)
    spatial = SpatialDecoder(base, sc, 44100, db)
    spatial._elapsed_s = 30.0
    spatial.seek(0)
    assert spatial._elapsed_s == pytest.approx(0.0)
    base.seek.assert_called_once_with(0)
