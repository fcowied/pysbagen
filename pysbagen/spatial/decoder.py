"""SpatialDecoder — wraps an AudioDecoder and applies HRTF convolution chunk by chunk."""

from __future__ import annotations

from typing import Optional, Tuple

import numpy as np

from pysbagen.decoders.base import AudioDecoder
from pysbagen.spatial.config import SoundscapeConfig
from pysbagen.spatial.hrtf import HRTFDatabase


class SpatialDecoder(AudioDecoder):
    """Reads from a base AudioDecoder and applies HRTF-based 3D spatialization.

    Uses overlap-add convolution to avoid block-boundary artefacts: the tail of
    each block's convolution is saved and added to the start of the next block.

    Collapses stereo input to mono before convolving with left and right HRTFs,
    then applies 1/r distance attenuation.

    Args:
        base:        Underlying audio decoder (any AudioDecoder subclass).
        config:      SoundscapeConfig with position or trajectory.
        sample_rate: Playback sample rate in Hz.
        hrtf_db:     HRTFDatabase instance.
    """

    def __init__(
        self,
        base: AudioDecoder,
        config: SoundscapeConfig,
        sample_rate: int,
        hrtf_db: HRTFDatabase,
    ) -> None:
        # We don't call super().__init__() because base already owns the file resource.
        self.source = base.source
        self.sample_rate = sample_rate
        self.channels = 2
        self._position = 0

        self._base = base
        self._config = config
        self._sample_rate = sample_rate
        self._hrtf_db = hrtf_db
        self._elapsed_s: float = 0.0

        # Overlap-add tail buffers: carry the convolution tail across block boundaries.
        self._tail_l: np.ndarray = np.array([], dtype=np.float64)
        self._tail_r: np.ndarray = np.array([], dtype=np.float64)

        # Track last IR index for trajectory crossfades.
        self._last_ir_idx: Optional[int] = None

    # ------------------------------------------------------------------
    # AudioDecoder interface
    # ------------------------------------------------------------------

    def read(self, num_samples: int) -> np.ndarray:
        """Read num_samples from the base decoder and apply HRTF spatialization.

        Returns:
            Array of shape (num_samples, 2), dtype float32.
        """
        try:
            from scipy.signal import fftconvolve
        except ImportError:
            raise ImportError(
                "Spatial audio requires 'scipy'. Install with: pip install pysbagen[audio]"
            )

        raw = self._base.read(num_samples)           # (N, 2)
        mono = raw.mean(axis=1).astype(np.float64)   # (N,) mono

        az, el, dist = self._get_position()
        ir_l, ir_r = self._hrtf_db.get_ir(az, el)

        # Full linear convolution — length N + L - 1.
        # This avoids the block-boundary artefacts that mode="same" causes.
        full_l = fftconvolve(mono, ir_l, mode="full")
        full_r = fftconvolve(mono, ir_r, mode="full")

        # Overlap-add: mix in the tail saved from the previous block.
        tl = len(self._tail_l)
        if tl > 0:
            full_l[:tl] += self._tail_l
        tr = len(self._tail_r)
        if tr > 0:
            full_r[:tr] += self._tail_r

        # Save the new tail (samples beyond the current block).
        self._tail_l = full_l[num_samples:].copy()
        self._tail_r = full_r[num_samples:].copy()

        out_l = full_l[:num_samples]
        out_r = full_r[:num_samples]

        gain = 1.0 / max(dist, 0.1)
        result = np.stack([out_l * gain, out_r * gain], axis=1).astype(np.float32)

        self._elapsed_s += num_samples / self._sample_rate
        return result

    def seek(self, position: int) -> None:
        self._base.seek(position)
        self._elapsed_s = position / self._sample_rate
        # Flush tail — silence at seek point is acceptable.
        self._tail_l = np.array([], dtype=np.float64)
        self._tail_r = np.array([], dtype=np.float64)
        self._last_ir_idx = None

    def close(self) -> None:
        self._base.close()

    # ------------------------------------------------------------------
    # Position helpers
    # ------------------------------------------------------------------

    def _get_position(self) -> Tuple[float, float, float]:
        """Return (azimuth, elevation, distance) at the current playback time."""
        cfg = self._config
        if cfg.trajectory is None:
            return cfg.azimuth, cfg.elevation, cfg.distance

        traj = cfg.trajectory  # sorted list of (time_s, az, el, dist)
        t = self._elapsed_s

        if t <= traj[0][0]:
            return traj[0][1], traj[0][2], traj[0][3]
        if t >= traj[-1][0]:
            return traj[-1][1], traj[-1][2], traj[-1][3]

        for i in range(len(traj) - 1):
            t0, az0, el0, d0 = traj[i]
            t1, az1, el1, d1 = traj[i + 1]
            if t0 <= t <= t1:
                alpha = (t - t0) / (t1 - t0)
                return (
                    az0 + alpha * (az1 - az0),
                    el0 + alpha * (el1 - el0),
                    d0 + alpha * (d1 - d0),
                )

        return traj[-1][1], traj[-1][2], traj[-1][3]
