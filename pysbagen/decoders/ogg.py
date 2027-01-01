"""OGG audio decoder with looper support."""

import numpy as np
from typing import Optional, List

try:
    import soundfile as sf

    HAS_SOUNDFILE = True
except ImportError:
    HAS_SOUNDFILE = False

from pysbagen.decoders.base import AudioDecoder


class AStream:
    """Audio stream for the looper."""

    MODE_INACTIVE = 0
    MODE_WAITING = 1
    MODE_FADE_IN = 2
    MODE_HOLD = 3
    MODE_FADE_OUT = 4

    def __init__(self):
        self.mode = self.MODE_INACTIVE
        self.off = 0
        self.chan = 0
        self.cnt = 0
        self.cnt_all = 0
        self.amp = 0
        self.del_amp = 0
        self.buf = np.zeros(2048, dtype=np.int16)
        self.b_rd = 0
        self.b_end = 0


class OggLooper:
    """OGG looper with cross-fade support.

    Implements the looper functionality from sbagen's oggdec.c,
    including:
    - 3 concurrent audio streams
    - Random segment selection
    - Cross-fade between segments
    - SBAGEN_LOOPER tag support
    """

    def __init__(self, data: np.ndarray, sample_rate: int, looper_spec: str = ""):
        self.data = data
        self.sample_rate = sample_rate
        self.datcnt = len(data)
        self.datbase = 0
        self.datcnt0 = self.datcnt

        self.seg0 = self.datcnt
        self.seg1 = self.datcnt
        self.fade_cnt = sample_rate
        self.ch2 = False
        self.ch2_swap = True
        self.ogg_mult = 16

        self._parse_looper_spec(looper_spec)

        self.streams: List[AStream] = [AStream(), AStream(), AStream()]

        self.zxrand_seed = 0xFFFF & (id(self) % 65536)

        self._schedule()

    def zxrand_0_65536(self) -> int:
        self.zxrand_seed = (1 + self.zxrand_seed) * 75 % 65537 - 1
        return self.zxrand_seed

    def zxrand(self, r0: int, r1: int) -> int:
        if r1 <= r0:
            return r0
        return r0 + (self.zxrand_0_65536() * (r1 - r0) >> 16)

    def zxrandM(self, default: int, ranges: List[tuple]) -> int:
        total = 0
        for lo, hi in ranges:
            if hi > lo:
                total += hi - lo
        if total == 0:
            return default
        val = self.zxrand_0_65536() * total >> 16
        for lo, hi in ranges:
            cnt = hi - lo
            if cnt > 0:
                if val < cnt:
                    return lo + val
                val -= cnt
        return default

    def _parse_looper_spec(self, spec: str) -> None:
        if not spec:
            return

        on = True
        pos = 0
        while pos < len(spec):
            if spec[pos].isspace():
                pos += 1
                continue

            flag = spec[pos]
            pos += 1

            if flag == "#":
                val = 0
                while pos < len(spec) and spec[pos].isdigit():
                    val = val * 10 + int(spec[pos])
                    pos += 1
                on = val == 0
                continue

            if flag == "-":
                continue

            val_str = ""
            while pos < len(spec) and (spec[pos].isdigit() or spec[pos] == "."):
                val_str += spec[pos]
                pos += 1

            if not val_str:
                continue

            val = float(val_str)

            if not on:
                continue

            if flag == "s":
                if "-" in val_str:
                    self.seg0 = int(float(val_str.split("-")[0]) * self.sample_rate)
                    self.seg1 = int(float(val_str.split("-")[1]) * self.sample_rate)
                else:
                    self.seg0 = self.seg1 = int(val * self.sample_rate)
            elif flag == "f":
                self.fade_cnt = int(val * self.sample_rate)
            elif flag == "c":
                self.ch2 = val > 1.5
            elif flag == "w":
                self.ch2_swap = val > 0.5
            elif flag == "d":
                self.datbase = int(val * self.sample_rate)
                self.datcnt = self.datcnt0 - self.datbase

        if self.fade_cnt < self.sample_rate // 50:
            self.fade_cnt = self.sample_rate // 50
        if self.datcnt + self.datbase > self.datcnt0:
            self.datcnt = self.datcnt0 - self.datbase
        if self.seg0 > self.datcnt:
            self.seg0 = self.datcnt
        if self.seg1 > self.datcnt:
            self.seg1 = self.datcnt
        if self.seg0 > self.seg1:
            self.seg0 = self.seg1
        if self.seg0 < 3 * self.fade_cnt:
            self.seg0 = 3 * self.fade_cnt
        if self.seg1 < self.seg0:
            self.seg1 = self.seg0

    def _cnt_to_end(self, aa: AStream) -> int:
        if aa.mode == self.MODE_WAITING:
            return aa.cnt_all + aa.cnt
        elif aa.mode == self.MODE_FADE_IN:
            return aa.cnt_all - self.fade_cnt + aa.cnt
        elif aa.mode == self.MODE_HOLD:
            return self.fade_cnt + aa.cnt
        elif aa.mode == self.MODE_FADE_OUT:
            return aa.cnt
        return 0

    def _schedule(self) -> None:
        if self.ch2:
            self._schedule2()
            return

        while True:
            aa = self.streams[0]
            bb = self.streams[1]

            if aa.mode and bb.mode:
                break

            if bb.mode and not aa.mode:
                aa, bb = bb, aa

            if not aa.mode:
                aa = None

            bb.off = -1
            bb.mode = self.MODE_WAITING
            bb.cnt = 0
            bb.amp = 0
            bb.b_rd = bb.b_end = 0
            bb.buf = np.zeros(2048, dtype=np.int16)

            if aa:
                bb.cnt = self._cnt_to_end(aa) - self.fade_cnt
                if bb.cnt < 0:
                    bb.cnt = 0

            bb.cnt_all = cnt_all = self.zxrand(self.seg0, self.seg1 + 1)

            if aa:
                bb.off = self.zxrandM(
                    -1, [(0, aa.off - cnt_all), (aa.off + aa.cnt_all, self.datcnt - cnt_all)]
                )

            if bb.off < 0:
                bb.off = self.zxrand(0, self.datcnt - cnt_all)

    def _schedule2(self) -> None:
        aa = self.streams[0]
        bb = self.streams[1]
        cc = self.streams[2]

        if not aa.mode and bb.mode:
            aa, bb = bb, aa
        if not aa.mode and cc.mode:
            aa, cc = cc, aa
        if not bb.mode and cc.mode:
            bb, cc = cc, bb

        if not bb.mode:
            bb.chan = 0 if not aa.mode else (1 - aa.chan)
            bb.off = -1
            bb.mode = self.MODE_WAITING
            bb.amp = 0
            bb.cnt = 0
            bb.buf = np.zeros(2048, dtype=np.int16)
            bb.b_rd = bb.b_end = 0

            if not aa:
                cnt_all = self.zxrand(self.seg0, self.seg1 + 1)
            else:
                end = self._cnt_to_end(aa)
                cnt_all = self.zxrandM(
                    -1,
                    [
                        (self.seg0, self.seg1 + 1),
                        (self.seg0, end - self.fade_cnt),
                        (end + self.fade_cnt, self.seg1 + 1),
                    ],
                )
                if cnt_all < 0:
                    bb.cnt = end + self.fade_cnt - self.seg1
                    cnt_all = self.seg1

            bb.cnt_all = cnt_all
            if bb.cnt < 0:
                bb.cnt = 0

            if aa:
                bb.off = self.zxrandM(
                    -1, [(0, aa.off - cnt_all), (aa.off + aa.cnt_all, self.datcnt - cnt_all)]
                )

            if bb.off < 0:
                bb.off = self.zxrand(0, self.datcnt - cnt_all)
            return

        if aa.chan == bb.chan:
            return

        if self._cnt_to_end(aa) > self._cnt_to_end(bb):
            aa, bb = bb, aa

        cc.chan = aa.chan
        cc.cnt = self._cnt_to_end(aa) - self.fade_cnt
        cc.off = -1
        cc.mode = self.MODE_WAITING
        cc.amp = 0
        cc.buf = np.zeros(2048, dtype=np.int16)
        cc.b_rd = cc.b_end = 0

        end = self._cnt_to_end(bb) - cc.cnt
        cnt_all = self.zxrandM(
            -1,
            [
                (self.seg0, self.seg1 + 1),
                (self.seg0, end - self.fade_cnt),
                (end + self.fade_cnt, self.seg1 + 1),
            ],
        )
        if cnt_all < 0:
            if end - self.fade_cnt > self.fade_cnt * 2:
                cnt_all = end - self.fade_cnt
            else:
                cnt_all = end + self.fade_cnt
        cc.cnt_all = cnt_all

        r0, r1 = aa.off, aa.off + aa.cnt_all
        r2, r3 = bb.off, bb.off + bb.cnt_all

        if r0 > r2:
            r0, r1, r2, r3 = r2, r3, r0, r1

        cc.off = self.zxrandM(
            -1, [(0, r0 - cnt_all), (r1, r2 - cnt_all), (r3, self.datcnt - cnt_all)]
        )

        if cc.off < 0:
            cc.off = self.zxrand(0, self.datcnt - cnt_all)

    def _get_sample(self, stream: AStream) -> Optional[int]:
        if stream.b_rd >= stream.b_end:
            start = self.datbase + stream.off + len(stream.buf) - stream.b_end
            end = start + len(stream.buf)
            if end > self.datcnt:
                end = self.datcnt
            if start < self.datcnt:
                avail = end - start
                if avail > 0:
                    stream.buf[:avail] = self.data[start:end]
                    stream.b_end = avail
            stream.b_rd = 0

        if stream.b_rd >= stream.b_end:
            return 0

        sample = stream.buf[stream.b_rd]
        stream.b_rd += 1
        return sample

    def read(self, num_samples: int) -> np.ndarray:
        output = np.zeros((num_samples, 2), dtype=np.int32)

        for _ in range(num_samples):
            max_len = num_samples
            for stream in self.streams:
                if stream.mode and stream.cnt < max_len:
                    max_len = stream.cnt

            for stream in self.streams:
                if not stream.mode:
                    continue

                cnt = max_len
                while cnt > 0:
                    if stream.mode > 1 and stream.b_rd >= stream.b_end:
                        break

                    if stream.mode == self.MODE_WAITING:
                        stream.cnt -= cnt
                        cnt = 0
                        continue

                    sample = self._get_sample(stream)
                    if sample is None:
                        break

                    amp = (~stream.amp >> 16) & 0xFFFF
                    amp = (~(amp * amp >> 21)) & 0xFFFF
                    amp = (amp * self.ogg_mult) >> 11

                    if stream.chan and self.ch2_swap:
                        output[max_len - cnt, 1] += int(sample * amp)
                        output[max_len - cnt, 0] += int(
                            self._get_sample(stream) * amp if stream.b_rd < stream.b_end else 0
                        )
                    else:
                        output[max_len - cnt, 0] += int(sample * amp)
                        output[max_len - cnt, 1] += int(sample * amp)

                    stream.amp += stream.del_amp
                    stream.cnt -= 1
                    cnt -= 1

                if not stream.cnt:
                    if stream.mode == self.MODE_WAITING:
                        stream.mode = self.MODE_FADE_IN
                        stream.cnt = self.fade_cnt
                        stream.del_amp = 0xFFFFFFFF // self.fade_cnt
                    elif stream.mode == self.MODE_FADE_IN:
                        stream.mode = self.MODE_HOLD
                        stream.cnt = stream.cnt_all - 2 * self.fade_cnt
                        stream.del_amp = 0
                    elif stream.mode == self.MODE_HOLD:
                        stream.mode = self.MODE_FADE_OUT
                        stream.cnt = self.fade_cnt
                        stream.del_amp = -(0xFFFFFFFF // self.fade_cnt)
                    elif stream.mode == self.MODE_FADE_OUT:
                        stream.mode = self.MODE_INACTIVE
                        self._schedule()

        return output


class OggDecoder(AudioDecoder):
    """Decoder for OGG audio files with looper support."""

    def __init__(
        self,
        source: str,
        sample_rate: int = 44100,
        channels: int = 2,
    ):
        super().__init__(source, sample_rate, channels)
        self._data = None
        self._total_samples = 0
        self._position = 0
        self._sample_rate = 0
        self._looper_spec = ""
        self._looper: Optional[OggLooper] = None
        self._is_looper = False
        self._open()

    def _open(self) -> None:
        if not HAS_SOUNDFILE:
            return

        try:
            data, sr = sf.read(self.source, dtype="float64")
            if len(data.shape) == 1:
                data = data.reshape(-1, 1)

            if sr != self.sample_rate:
                from scipy import signal

                gcd = np.gcd(sr, self.sample_rate)
                up = self.sample_rate // gcd
                down = sr // gcd
                data = signal.resample_poly(data, up, down, axis=0)
                if len(data.shape) == 1:
                    data = data.reshape(-1, 1)

            data_int = (data * 32767).astype(np.int16)
            self._data = data_int
            self._orig_sr = sr
            self._total_samples = len(data)

            try:
                info = sf.info(self.source)
                extra = info.extra_info or ""
                for line in extra.splitlines():
                    line = line.strip()
                    if "SBAGEN_LOOPER=" in line:
                        self._looper_spec = line.split("SBAGEN_LOOPER=", 1)[1].strip()
                        self._is_looper = True
                        # OggLooper expects 1-D int16 data
                        looper_data = data_int[:, 0] if data_int.ndim > 1 else data_int
                        self._looper = OggLooper(
                            looper_data, self.sample_rate, self._looper_spec
                        )
                        break
            except Exception:
                pass

        except Exception:
            self._data = None
            self._total_samples = 0

    def read(self, num_samples: int) -> np.ndarray:
        if self._is_looper and self._looper:
            output = self._looper.read(num_samples)
            output = np.clip(output / 32768.0, -1.0, 1.0)
            return output

        if self._data is None or self._total_samples == 0:
            return np.zeros((num_samples, self.channels), dtype=np.float64)

        chunks = []
        remaining = num_samples
        pos = self._position

        while remaining > 0:
            if pos >= self._total_samples:
                pos = 0  # loop back to beginning
            chunk_end = min(pos + remaining, self._total_samples)
            chunk = self._data[pos:chunk_end]
            chunk_len = len(chunk)
            if chunk_len == 0:
                break

            if chunk.ndim == 1:
                chunk = np.repeat(chunk.reshape(-1, 1), self.channels, axis=1)
            if chunk.shape[1] > self.channels:
                chunk = chunk[:, : self.channels]
            elif chunk.shape[1] < self.channels:
                pad = np.zeros((chunk_len, self.channels - chunk.shape[1]), dtype=np.int16)
                chunk = np.hstack([chunk, pad])

            chunks.append(chunk.astype(np.float64) / 32768.0)
            pos = chunk_end
            remaining -= chunk_len

        self._position = pos
        # Most reads stay inside one pass through the background.
        if len(chunks) == 1:
            return chunks[0]
        if not chunks:
            return np.zeros((num_samples, self.channels), dtype=np.float64)
        return np.vstack(chunks)

    def seek(self, position: int) -> None:
        if self._is_looper:
            return
        self._position = max(0, min(position, self._total_samples))

    def close(self) -> None:
        self._data = None
        self._looper = None
