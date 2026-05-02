"""SoundscapeConfig — configuration for HRTF-based 3D spatialization of background audio."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple


@dataclass
class SoundscapeConfig:
    """Configuration for HRTF-based 3D spatialization of the background (mix) audio.

    Either specify a fixed position via ``azimuth``, ``elevation``, and ``distance``,
    or provide a ``trajectory`` list of ``(time_s, azimuth, elevation, distance)`` waypoints
    to animate the sound source over time.

    Args:
        azimuth:    Horizontal angle in degrees. 0 = front, 90 = right, 180 = back, 270 = left.
        elevation:  Vertical angle in degrees. 0 = horizon, 90 = directly above, -90 = below.
        distance:   Distance in metres. Affects gain via 1/r law.
        trajectory: Animated path as list of (time_s, azimuth, elevation, distance).
                    If set, overrides azimuth/elevation/distance. Minimum 2 waypoints.
        hrtf:       HRTF dataset name. Currently only ``"kemar"`` is supported.
    """

    azimuth: float = 0.0
    elevation: float = 0.0
    distance: float = 1.0
    trajectory: Optional[List[Tuple[float, float, float, float]]] = field(default=None)
    hrtf: str = "kemar"

    def __post_init__(self) -> None:
        if self.trajectory is not None:
            if len(self.trajectory) < 2:
                raise ValueError("trajectory must have at least 2 waypoints")
            self.trajectory = sorted(self.trajectory, key=lambda w: w[0])
            for t, az, el, dist in self.trajectory:
                _validate_azimuth(az)
                _validate_elevation(el)
                _validate_distance(dist)
        else:
            _validate_azimuth(self.azimuth)
            _validate_elevation(self.elevation)
            _validate_distance(self.distance)

        if self.hrtf not in {"kemar"}:
            raise ValueError(f"Unknown HRTF dataset '{self.hrtf}'. Supported: 'kemar'")


def _validate_azimuth(az: float) -> None:
    if not (0.0 <= az < 360.0):
        raise ValueError(f"azimuth must be in [0, 360), got {az}")


def _validate_elevation(el: float) -> None:
    if not (-90.0 <= el <= 90.0):
        raise ValueError(f"elevation must be in [-90, 90], got {el}")


def _validate_distance(dist: float) -> None:
    if dist <= 0.0:
        raise ValueError(f"distance must be > 0, got {dist}")
