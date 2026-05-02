"""Tests for SoundscapeConfig validation."""

import pytest
from pysbagen.spatial.config import SoundscapeConfig


def test_default_values():
    sc = SoundscapeConfig()
    assert sc.azimuth == 0.0
    assert sc.elevation == 0.0
    assert sc.distance == 1.0
    assert sc.trajectory is None
    assert sc.hrtf == "kemar"


def test_valid_fixed_position():
    sc = SoundscapeConfig(azimuth=90.0, elevation=15.0, distance=2.5)
    assert sc.azimuth == 90.0
    assert sc.elevation == 15.0
    assert sc.distance == 2.5


def test_azimuth_out_of_range_low():
    with pytest.raises(ValueError, match="azimuth"):
        SoundscapeConfig(azimuth=-1.0)


def test_azimuth_out_of_range_high():
    with pytest.raises(ValueError, match="azimuth"):
        SoundscapeConfig(azimuth=360.0)


def test_azimuth_boundary_zero():
    sc = SoundscapeConfig(azimuth=0.0)
    assert sc.azimuth == 0.0


def test_azimuth_boundary_359():
    sc = SoundscapeConfig(azimuth=359.9)
    assert sc.azimuth == pytest.approx(359.9)


def test_elevation_out_of_range_low():
    with pytest.raises(ValueError, match="elevation"):
        SoundscapeConfig(elevation=-91.0)


def test_elevation_out_of_range_high():
    with pytest.raises(ValueError, match="elevation"):
        SoundscapeConfig(elevation=91.0)


def test_elevation_boundaries():
    assert SoundscapeConfig(elevation=-90.0).elevation == -90.0
    assert SoundscapeConfig(elevation=90.0).elevation == 90.0


def test_distance_zero():
    with pytest.raises(ValueError, match="distance"):
        SoundscapeConfig(distance=0.0)


def test_distance_negative():
    with pytest.raises(ValueError, match="distance"):
        SoundscapeConfig(distance=-1.0)


def test_trajectory_single_point():
    with pytest.raises(ValueError, match="at least 2"):
        SoundscapeConfig(trajectory=[(0.0, 0.0, 0.0, 1.0)])


def test_trajectory_two_points_valid():
    sc = SoundscapeConfig(
        trajectory=[(0.0, 0.0, 0.0, 1.0), (60.0, 90.0, 0.0, 2.0)]
    )
    assert len(sc.trajectory) == 2


def test_trajectory_sorted_by_time():
    sc = SoundscapeConfig(
        trajectory=[(60.0, 90.0, 0.0, 2.0), (0.0, 0.0, 0.0, 1.0)]
    )
    assert sc.trajectory[0][0] == 0.0
    assert sc.trajectory[1][0] == 60.0


def test_trajectory_invalid_azimuth():
    with pytest.raises(ValueError, match="azimuth"):
        SoundscapeConfig(
            trajectory=[(0.0, 400.0, 0.0, 1.0), (60.0, 90.0, 0.0, 2.0)]
        )


def test_trajectory_invalid_distance():
    with pytest.raises(ValueError, match="distance"):
        SoundscapeConfig(
            trajectory=[(0.0, 0.0, 0.0, -1.0), (60.0, 90.0, 0.0, 2.0)]
        )


def test_unknown_hrtf():
    with pytest.raises(ValueError, match="Unknown HRTF"):
        SoundscapeConfig(hrtf="unknown_dataset")
