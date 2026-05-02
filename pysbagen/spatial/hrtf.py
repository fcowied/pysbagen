"""HRTFDatabase — loads MIT KEMAR HRTF dataset and performs nearest-neighbour IR lookup."""

from __future__ import annotations

import os
import urllib.request
from pathlib import Path
from typing import Tuple

import numpy as np


_KEMAR_URL = "https://sofacoustics.org/data/database/mit/mit_kemar_normal_pinna.sofa"
_CACHE_DIR = Path.home() / ".cache" / "pysbagen" / "hrtf"
_KEMAR_PATH = _CACHE_DIR / "kemar.sofa"


class HRTFDatabase:
    """Loads and queries an HRTF dataset for impulse responses by direction.

    Args:
        name: Dataset name. Only ``"kemar"`` is currently supported.
    """

    def __init__(self, name: str = "kemar") -> None:
        if name != "kemar":
            raise ValueError(f"Unknown HRTF dataset '{name}'. Supported: 'kemar'")
        self._name = name
        self._sofa = None
        self._positions: np.ndarray | None = None  # (M, 2) array of (azimuth, elevation)
        self._irs: np.ndarray | None = None          # (M, 2, L) — left/right IRs

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_ir(self, azimuth: float, elevation: float) -> Tuple[np.ndarray, np.ndarray]:
        """Return (ir_left, ir_right) for the nearest measured direction.

        Uses nearest-neighbour lookup on the sphere of available HRTF positions.

        Args:
            azimuth:   Horizontal angle in degrees [0, 360), CW from front
                       (0=front, 90=right, 180=back, 270=left).
            elevation: Vertical angle in degrees [-90, 90].

        Returns:
            Tuple of (ir_left, ir_right) as 1-D float64 numpy arrays.
        """
        self._ensure_loaded()
        # SOFA convention is CCW (0=front, 90=LEFT, 270=RIGHT).
        # Convert CW user azimuth to CCW SOFA azimuth.
        sofa_az = (360.0 - azimuth) % 360.0
        idx = self._nearest_index(sofa_az, elevation)
        ir_left = self._irs[idx, 0, :]   # type: ignore[index]
        ir_right = self._irs[idx, 1, :]  # type: ignore[index]
        return ir_left, ir_right

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _ensure_loaded(self) -> None:
        if self._irs is not None:
            return
        path = self._ensure_downloaded()
        self._load_sofa(path)

    def _ensure_downloaded(self) -> Path:
        """Download kemar.sofa to cache directory if not already present."""
        if _KEMAR_PATH.exists():
            return _KEMAR_PATH
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        print(f"Downloading MIT KEMAR HRTF dataset to {_KEMAR_PATH} …")
        try:
            urllib.request.urlretrieve(_KEMAR_URL, _KEMAR_PATH)
        except Exception as exc:
            if _KEMAR_PATH.exists():
                os.unlink(_KEMAR_PATH)
            raise RuntimeError(
                f"Failed to download KEMAR HRTF from {_KEMAR_URL}: {exc}\n"
                "Check your internet connection or place the file manually at:\n"
                f"  {_KEMAR_PATH}"
            ) from exc
        print("Download complete.")
        return _KEMAR_PATH

    def _load_sofa(self, path: Path) -> None:
        """Parse SOFA file and extract positions + impulse responses."""
        try:
            import sofar as sf
        except ImportError:
            raise ImportError(
                "Spatial audio requires 'sofar'. Install with: pip install pysbagen[audio]"
            )

        sofa = sf.read_sofa(str(path))

        # SourcePosition: (M, 3) in AES convention — [azimuth, elevation, radius] in degrees/metres
        src_pos = np.asarray(sofa.SourcePosition, dtype=np.float64)
        # IRs: (M, 2, L) — receiver (L/R) x IR length
        irs = np.asarray(sofa.Data_IR, dtype=np.float64)

        # Store positions in SOFA convention (CCW). Conversion to CW happens in get_ir().
        self._positions = src_pos[:, :2]  # (M, 2): azimuth, elevation
        self._irs = irs                   # (M, 2, L)

    def _nearest_index(self, azimuth: float, elevation: float) -> int:
        """Find the index of the nearest HRTF measurement direction on the sphere."""
        assert self._positions is not None

        az_rad = np.deg2rad(self._positions[:, 0])
        el_rad = np.deg2rad(self._positions[:, 1])
        q_az = np.deg2rad(azimuth)
        q_el = np.deg2rad(elevation)

        # Convert to unit-sphere Cartesian for great-circle distance
        ref_x = np.cos(el_rad) * np.cos(az_rad)
        ref_y = np.cos(el_rad) * np.sin(az_rad)
        ref_z = np.sin(el_rad)

        qx = np.cos(q_el) * np.cos(q_az)
        qy = np.cos(q_el) * np.sin(q_az)
        qz = np.sin(q_el)

        dot = np.clip(ref_x * qx + ref_y * qy + ref_z * qz, -1.0, 1.0)
        return int(np.argmax(dot))
