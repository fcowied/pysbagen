"""Pink noise generator — exact port of C's noise2() algorithm."""

import numpy as np

try:
    from pysbagen._core._noise import block as _native_block
except ImportError:
    _native_block = None

# Constants matching C's sbagen.c noise2() implementation
NS_BANDS = 9
NS_ADJ = 12
ST_AMP = 0x7FFFF              # 524287
NS_AMP = ST_AMP << NS_ADJ     # 2_147_479_552  (fits in int32)
BAND_CONTRIB = NS_AMP // 65535 // (NS_BANDS + 1)   # 3276
RAND_MULT = 75
RAND_MOD = 131074
RAND_OFFSET = 65535            # zrand() = seed - 65535, range [-65535, 65538]

_INT32_MASK = 0xFFFFFFFF
_INT32_SIGN = 0x80000000


def _i32(x: int) -> int:
    """Truncate to 32-bit signed integer, matching C 'int' overflow behaviour."""
    x = x & _INT32_MASK
    return x if x < _INT32_SIGN else x - 0x100000000


class PinkNoiseGenerator:
    """Pink noise generator — exact port of C's noise2().

    Uses 9 octave bands with linear interpolation between random targets
    (the `inc` technique), producing a spectral slope close to ideal 1/f.

    All internal arithmetic uses 32-bit signed integer semantics (with wrap-
    around on overflow), exactly as in the C implementation.  Output range
    after `>> NS_ADJ` is approximately ±16000.
    """

    def __init__(self, seed: int = 2):
        self._seed: int = seed
        self._val: list[int] = [0] * NS_BANDS   # ntbl[i].val
        self._inc: list[int] = [0] * NS_BANDS   # ntbl[i].inc
        self._off: int = 0                        # nt_off

    def reset(self, seed: int = 2) -> None:
        """Reset generator to initial state (same as constructing fresh)."""
        self._seed = seed
        self._val = [0] * NS_BANDS
        self._inc = [0] * NS_BANDS
        self._off = 0

    def _zrand(self) -> int:
        """C's zrand(): linear congruential RNG, returns int in [-65535, 65538]."""
        self._seed = self._seed * RAND_MULT % RAND_MOD
        return self._seed - RAND_OFFSET

    def next_sample(self) -> int:
        """Generate one pink noise sample (~±16000 range).

        Returns:
            int: sample value in range approximately [-16000, 16000]
        """
        tot = _i32(self._zrand() * BAND_CONTRIB)
        off = self._off
        self._off += 1
        cnt = 1
        i = 0
        # Update bands whose consecutive low bits all match the offset counter.
        # C expression: (val - ns->val) / (cnt += cnt)
        # cnt doubles BEFORE the division — that's what 'cnt += cnt' does as a
        # sub-expression in C.  Python must mirror this ordering exactly.
        while (cnt & off) and i < NS_BANDS:
            val = _i32(self._zrand() * BAND_CONTRIB)
            cnt <<= 1                                    # double first, then divide
            self._inc[i] = _i32((val - self._val[i]) // cnt)
            self._val[i] = _i32(self._val[i] + self._inc[i])
            tot = _i32(tot + self._val[i])
            i += 1
        # Advance remaining bands by their current interpolation step
        while i < NS_BANDS:
            self._val[i] = _i32(self._val[i] + self._inc[i])
            tot = _i32(tot + self._val[i])
            i += 1
        return tot >> NS_ADJ

    def generate_block(self, n: int) -> np.ndarray:
        """Generate a block of n samples as a numpy int64 array."""
        if _native_block is None or n <= 0:
            return np.array([self.next_sample() for _ in range(n)], dtype=np.int64)

        # Only the low nine offset bits affect band updates. Preserve the
        # unbounded Python counter for subsequent single-sample calls.
        data, self._seed = _native_block(
            n, self._seed % RAND_MOD, self._off & 511, self._val, self._inc
        )
        self._off += n
        return np.frombuffer(data, dtype=np.int64)
