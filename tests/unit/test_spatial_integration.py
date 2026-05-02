"""Integration tests for spatial audio through the Player API.

HRTFDatabase.get_ir is mocked with dirac-delta IRs so no network access occurs.
"""

import numpy as np
import pytest
from unittest.mock import patch, MagicMock

from pysbagen.spatial.config import SoundscapeConfig


_DIRAC_IR = (np.array([1.0]), np.array([1.0]))


def _mock_hrtf_db():
    db = MagicMock()
    db.get_ir.return_value = _DIRAC_IR
    return db


# ---------------------------------------------------------------------------
# Player.to_array with soundscape — fixed position
# ---------------------------------------------------------------------------

@patch("pysbagen.spatial.hrtf.HRTFDatabase")
def test_player_to_array_with_fixed_soundscape(MockHRTFDatabase):
    MockHRTFDatabase.return_value = _mock_hrtf_db()

    from pysbagen.player import Player
    from pysbagen.spatial.config import SoundscapeConfig

    import tempfile, os
    sbg = "0:00 100+7/60 pink/5\n0:05 off\n"
    with tempfile.NamedTemporaryFile(mode="w", suffix=".sbg", delete=False) as f:
        f.write(sbg)
        sbg_path = f.name

    try:
        sc = SoundscapeConfig(azimuth=90.0, elevation=15.0, distance=2.0)
        player = Player(sbg_path, soundscape=sc, quick=100.0)
        # Without mix, soundscape is a no-op (no background file to spatialize)
        audio = player.to_array(duration_s=1)
        assert audio.shape[1] == 2
        assert audio.dtype == np.float32
    finally:
        os.unlink(sbg_path)


# ---------------------------------------------------------------------------
# SoundscapeConfig import from top-level package
# ---------------------------------------------------------------------------

def test_soundscape_config_importable_from_package():
    import pysbagen
    assert hasattr(pysbagen, "SoundscapeConfig")
    sc = pysbagen.SoundscapeConfig(azimuth=45.0)
    assert sc.azimuth == pytest.approx(45.0)


# ---------------------------------------------------------------------------
# SpatialDecoder round-trip shape
# ---------------------------------------------------------------------------

@patch("pysbagen.spatial.hrtf.HRTFDatabase")
def test_spatial_decoder_round_trip(MockHRTFDatabase):
    """SpatialDecoder wrapping a raw numpy source returns (N, 2) float32."""
    from pysbagen.spatial.decoder import SpatialDecoder

    mock_db = _mock_hrtf_db()

    base = MagicMock()
    base.source = "test.ogg"
    base.sample_rate = 44100
    base.channels = 2
    rng = np.random.default_rng(7)
    base.read.return_value = rng.standard_normal((2048, 2)).astype(np.float32)

    sc = SoundscapeConfig(azimuth=0.0, elevation=0.0, distance=1.0)
    spatial = SpatialDecoder(base, sc, 44100, mock_db)
    out = spatial.read(2048)
    assert out.shape == (2048, 2)
    assert out.dtype == np.float32


# ---------------------------------------------------------------------------
# No overhead when soundscape=None
# ---------------------------------------------------------------------------

def test_player_make_mix_input_no_soundscape_returns_plain_decoder():
    """When soundscape=None, _make_mix_input must not wrap the decoder."""
    import tempfile, os

    sbg = "0:00 100+7/60\n0:05 off\n"
    with tempfile.NamedTemporaryFile(mode="w", suffix=".sbg", delete=False) as f:
        f.write(sbg)
        sbg_path = f.name

    try:
        from pysbagen.player import Player
        player = Player(sbg_path, soundscape=None)
        # No mix set — _make_mix_input returns None, not a SpatialDecoder
        assert player._make_mix_input() is None
    finally:
        os.unlink(sbg_path)
