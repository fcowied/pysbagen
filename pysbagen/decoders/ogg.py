"""OGG audio decoder with support for SBAGEN_LOOPER Vorbis comments."""

import random
import re
import warnings
import weakref
from typing import Optional

import numpy as np

try:
    import soundfile as sf
except ImportError:
    sf = None

from pysbagen.decoders.base import AudioDecoder

HAS_SOUNDFILE = sf is not None


def _vorbis_comments(source):
    """Read the Vorbis comment packet, including packets split across Ogg pages.

    libsndfile's diagnostic extra_info omits custom fields. Only inspect the
    two header packets of the audio stream and bound the header buffer.
    """
    packet = bytearray()
    serial = None
    identified = False
    with open(source, "rb") as stream:
        while True:
            header = stream.read(27)
            if len(header) != 27 or header[:5] != b"OggS\x00":
                return
            sizes = stream.read(header[26])
            page = stream.read(sum(sizes))
            if len(sizes) != header[26] or len(page) != sum(sizes):
                raise ValueError("Truncated Ogg header")
            if serial is None:
                if not page.startswith(b"\x01vorbis"):
                    return
                serial = header[14:18]
            if serial != header[14:18]:
                continue
            offset = 0
            for size in sizes:
                packet.extend(page[offset:offset + size])
                offset += size
                if len(packet) > 16 * 1024 * 1024:
                    raise ValueError("Vorbis header exceeds 16 MiB")
                if size == 255:
                    continue
                if identified:
                    if packet.startswith(b"\x03vorbis"):
                        yield from _comment_fields(packet)
                    return
                identified = True
                packet.clear()


def _comment_fields(packet):
    """Yield length-prefixed comments after the vendor string."""
    pos = 7

    def read_length():
        """Read a little-endian unsigned length or count."""
        nonlocal pos
        if pos + 4 > len(packet):
            raise ValueError("Truncated Vorbis comment length")
        pos += 4
        return int.from_bytes(packet[pos - 4:pos], "little")

    vendor_size = read_length()
    pos += vendor_size
    for _ in range(read_length()):
        size = read_length()
        if pos + size > len(packet):
            raise ValueError("Truncated Vorbis comment")
        yield bytes(packet[pos:pos + size])
        pos += size


def _looper_tag(source):
    """Retrieve a case-insensitive Vorbis field without scanning audio data."""
    for comment in _vorbis_comments(source):
        key, separator, value = comment.partition(b"=")
        if separator and key.upper() == b"SBAGEN_LOOPER":
            return value.decode("utf-8").strip()
    return None


_NUMBER = r"(?:\d+(?:\.\d*)?|\.\d+)"
_TOKEN = re.compile(rf"([dsfcw#])({_NUMBER})(?:-({_NUMBER}))?", re.IGNORECASE)


class AStream:
    """Playback cursor for one layer of overlapping stereo segments."""

    def __init__(self, looper, seed):
        self.looper = weakref.proxy(looper)
        self.seed = seed
        self.seek(0)

    def _segment(self):
        """Select a fresh segment for legacy ranges or reuse the fixed region."""
        loop = self.looper
        if not loop.variable:
            return loop.datbase, loop.seg0
        length = self.rng.randint(loop.seg0, loop.seg1)
        start = loop.datbase + self.rng.randint(0, loop.datcnt - length)
        return start, length

    def _advance(self):
        """Consume the incoming head exactly once during the overlap."""
        self.start, self.length = self.next_segment
        self.position = self.looper.fade_cnt
        self.next_segment = self._segment()

    def seek(self, position):
        """Seek in output frames, repeating the original random choices on rewind."""
        self.rng = random.Random(self.seed)
        self.start, self.length = self._segment()
        self.next_segment = self._segment()
        self.position = 0
        if not self.looper.variable and position >= self.length:
            fade = self.looper.fade_cnt
            position = fade + (position - self.length) % (self.length - fade)
        while position >= self.length - self.position:
            position -= self.length - self.position
            self._advance()
        self.position += position

    def read(self, count):
        """Mix only the overlap regions, retaining the cursor across arbitrary reads."""
        data = self.looper.data
        fade = self.looper.fade_cnt
        output = np.empty((count, data.shape[1]), dtype=np.float64)
        written = 0
        while written < count:
            size = min(count - written, self.length - self.position)
            start = self.start + self.position
            block = output[written:written + size]
            block[:] = data[start:start + size]
            overlap = self.position + size - (self.length - fade)
            if overlap > 0:
                first = max(0, overlap - size)
                incoming = self.next_segment[0]
                weight = np.arange(first, overlap, dtype=np.float64)[:, None] / (fade - 1)
                tail = block[-len(weight):]
                tail += (data[incoming + first:incoming + overlap] - tail) * weight
            self.position += size
            written += size
            if self.position == self.length:
                self._advance()
        return output


class OggLooper:
    """Play stereo PCM with linear crossfades matching make-loopable's preview.

    Fixed d/s/f tags select one precise region. Legacy sMIN-MAX tags
    choose a fresh position and duration within the allowed source range.
    """

    def __init__(self, data: np.ndarray, sample_rate: int, looper_spec: str = ""):
        self.sample_rate = sample_rate
        self.data = data[:, None] if data.ndim == 1 else data
        self.datbase = 0
        self.datcnt = len(data)
        self.seg0 = self.seg1 = len(data)
        self.fade_cnt = sample_rate
        self.ch2 = False
        self.ch2_swap = True
        self.variable = False
        self._parse_looper_spec(looper_spec)
        rng = random.SystemRandom()
        self.streams = [AStream(self, rng.getrandbits(64)) for _ in range(1 + self.ch2)]

    def _parse_looper_spec(self, spec):
        """Parse the common settings and the default #0 section in frame units."""
        pos = 0
        active = True
        segment = None
        while pos < len(spec):
            if spec[pos].isspace():
                pos += 1
                continue
            match = _TOKEN.match(spec, pos)
            if not match:
                raise ValueError(f"Invalid loop option at {spec[pos:]!r}")
            pos = match.end()
            flag, value, end = match.groups()
            flag = flag.lower()
            if flag == "#":
                active = int(value) == 0
                continue
            if not active:
                continue
            if end is not None and flag not in ("s", "d"):
                raise ValueError(f"Unexpected range for {flag}")
            if flag == "c":
                self.ch2 = float(value) > 1.5
            elif flag == "w":
                self.ch2_swap = float(value) > 0.5
            else:
                first = round(float(value) * self.sample_rate)
                last = round(float(end) * self.sample_rate) if end is not None else None
                if flag == "d":
                    self.datbase = first
                    stop = len(self.data) if last is None else min(last, len(self.data))
                    self.datcnt = stop - first
                elif flag == "s":
                    segment = (first, last)
                elif flag == "f":
                    self.fade_cnt = first

        if self.datcnt <= 0:
            raise ValueError("Loop start outside the audio region")
        self.seg0 = self.seg1 = self.datcnt
        if segment is not None:
            first, last = segment
            if last is None:
                # make-loopable writes times rounded to the nearest millisecond.
                if first > self.datcnt + self.sample_rate / 1000:
                    raise ValueError("Loop extends beyond the audio region")
                self.seg0 = self.seg1 = min(self.datcnt, first)
            else:
                self.variable = True
                self.seg0 = max(first, 3 * self.fade_cnt, 1)
                self.seg1 = min(self.datcnt, last)
        if self.seg1 < self.seg0 or self.seg0 < 1:
            raise ValueError("Invalid segment range")
        if self.fade_cnt == 1 or self.fade_cnt * 2 > self.seg0:
            raise ValueError("Invalid crossfade duration for the selected segment")

    def read(self, num_samples: int) -> np.ndarray:
        """Return signed PCM in stereo, preserving the input's channel separation."""
        output = self.streams[0].read(num_samples)
        if self.ch2:
            other = self.streams[1].read(num_samples)
            output += other[:, ::-1] if self.ch2_swap else other
            output *= 0.5
        if output.shape[1] == 1:
            output = np.repeat(output, 2, axis=1)
        return np.rint(output).astype(np.int32)

    def seek(self, position: int) -> None:
        """Move all layers to the same output frame."""
        for stream in self.streams:
            stream.seek(max(0, position))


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
        self._looper_spec = ""
        self._looper: Optional[OggLooper] = None
        self._is_looper = False
        self._open()

    def _open(self) -> None:
        """Decode first so invalid loop metadata can fall back to ordinary playback."""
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

        except (OSError, RuntimeError, ValueError, ImportError) as exc:
            warnings.warn(f"Cannot decode {self.source}: {exc}", RuntimeWarning, stacklevel=2)
            return

        try:
            spec = _looper_tag(self.source)
            if spec is not None:
                self._looper_spec = spec
                self._looper = OggLooper(data_int[:, :2], self.sample_rate, spec)
                self._is_looper = True
        except (OSError, ValueError, OverflowError) as exc:
            warnings.warn(
                f"Invalid SBAGEN_LOOPER in {self.source}: {exc}. Repeating the full file.",
                RuntimeWarning, stacklevel=2,
            )

    def read(self, num_samples: int) -> np.ndarray:
        """Read floating-point frames from the selected region or the whole file."""
        if self._looper is not None:
            output = self._looper.read(num_samples)
            self._position += num_samples
            if self.channels > 2:
                output = np.pad(output, ((0, 0), (0, self.channels - 2)))
            return output[:, :self.channels] / 32768.0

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
        """Seek by output frame for tagged files, otherwise by source frame."""
        if self._looper is not None:
            self._position = max(0, position)
            self._looper.seek(self._position)
            return
        self._position = max(0, min(position, self._total_samples))

    def close(self) -> None:
        """Release the PCM buffer and loop cursors."""
        self._is_looper = False
        self._data = None
        self._looper = None
