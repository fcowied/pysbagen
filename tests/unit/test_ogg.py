"""Regression tests for reading SBAGEN_LOOPER metadata and mixing stereo loops."""

import shutil
import struct

import numpy as np
import pytest

from pysbagen import Player, Sequence
from pysbagen.analysis.looper import _write_looper_tag
from pysbagen.decoders.ogg import OggDecoder, OggLooper, _looper_tag


def test_vorbis_comment_across_pages(tmp_path):
    """Read a mixed-case custom field split across pages, ignoring other fields."""
    def field(data):
        return struct.pack("<I", len(data)) + data

    def page(sizes, data):
        return b"OggS\x00" + bytes(21) + bytes([len(sizes), *sizes]) + data

    packet = (b"\x03vorbis" + field(b"encoder") + struct.pack("<I", 2)
              + field(b"TITLE=SBAGEN_LOOPER=ignored" + b" " * 195)
              + field(b"Sbagen_Looper=d1 s4 f0.2") + b"\x01")
    path = tmp_path / "split.ogg"
    path.write_bytes(page([7, 255], b"\x01vorbis" + packet[:255])
                     + page([len(packet) - 255], packet[255:]))
    assert _looper_tag(path) == "d1 s4 f0.2"


def test_exact_stereo_crossfade_and_repeat():
    """Skip audio outside d/s, mix the tail with the head and consume the overlap once."""
    data = np.column_stack((np.arange(80), 500 - np.arange(80))).astype(np.int16)
    loop = OggLooper(data, 10, "d1.5 s4 f0.5")
    region = data[15:55].astype(float)
    ramp = np.linspace(0, 1, 5)[:, None]
    mixed = np.rint(region[-5:] * (1 - ramp) + region[:5] * ramp)
    cycle = np.vstack((region[5:-5], mixed))
    expected = np.vstack((region[:5], cycle, cycle, cycle))
    actual = np.vstack([loop.read(n) for n in (0, 12, 25, 1, 2, 70)])
    np.testing.assert_array_equal(actual, expected)
    for offset in (0, 35, 38, 40, 75, 91):
        loop.seek(offset)
        np.testing.assert_array_equal(loop.read(12), expected[offset:offset + 12])


@pytest.mark.parametrize("section", ["c1", "c2", "c2w0"])
def test_legacy_ranges(section):
    """Legacy ranges and layer settings stay in bounds and survive irregular reads."""
    data = np.zeros((1000, 2), dtype=np.int16)
    data[200:800] = [600, -200]
    loop = OggLooper(data, 100, f"d2-8s0-4 f0.2 #0 {section} #1 c1")
    assert (loop.seg0, loop.seg1) == (60, 400)
    assert loop.ch2 == section.startswith("c2")
    result = loop.read(2000)
    expected = [200, 200] if section == "c2" else [600, -200]
    np.testing.assert_array_equal(result, np.tile(expected, (2000, 1)))
    loop.seek(0)
    np.testing.assert_array_equal(loop.read(23), result[:23])


def test_random_segments_keep_their_position():
    """Seeking and different buffer sizes must reproduce the same random segments."""
    data = np.arange(1000, dtype=np.int16)
    loop = OggLooper(data, 100, "s1-3 f0.2 #0 c2 #1 c1")
    reference = loop.read(2000)
    loop.seek(323)
    np.testing.assert_array_equal(loop.read(1034), reference[323:1357])
    np.testing.assert_array_equal(reference[:, 0], reference[:, 1])


@pytest.mark.parametrize("spec", ["d0 s0 f0", "d12 s3 f1", "d0 s1 f0.6", "bad", "s4-1"])
def test_invalid_tags_warn_and_repeat_full_file(tmp_path, monkeypatch, spec):
    """Bad metadata must not cause silence or a partially initialized looper."""
    sf = pytest.importorskip("soundfile")
    path = tmp_path / "invalid.ogg"
    sf.write(path, np.linspace(-0.1, 0.1, 8000), 8000, subtype="VORBIS")
    monkeypatch.setattr("pysbagen.decoders.ogg._looper_tag", lambda source: spec)
    with pytest.warns(RuntimeWarning, match="SBAGEN_LOOPER"):
        decoder = OggDecoder(str(path), 8000)
    assert not decoder._is_looper
    first = decoder.read(8000)
    assert np.max(np.abs(first)) > 0
    np.testing.assert_array_equal(decoder.read(27), first[:27])


@pytest.mark.parametrize("rate", [8000, 12000])
def test_tagged_ogg_through_player(tmp_path, rate):
    """Read real metadata written by make-loopable with or without resampling."""
    sf = pytest.importorskip("soundfile")
    if not shutil.which("vorbiscomment"):
        pytest.skip("Requires vorbiscomment to create the tagged fixture")
    if rate != 8000:
        pytest.importorskip("scipy")
    source = tmp_path / "source.ogg"
    tagged = tmp_path / "tagged.ogg"
    t = np.arange(16000) / 8000
    sf.write(source, np.column_stack((0.1 * np.sin(300 * t), 0.2 * np.sin(550 * t))),
             8000, subtype="VORBIS")
    plain = OggDecoder(str(source), 8000)
    assert not plain._is_looper
    samples = plain.read(16000)
    np.testing.assert_array_equal(plain.read(800), samples[:800])
    _write_looper_tag(str(source), str(tagged), "d0.500 s1.000 f0.250", verbose=False)
    player = Player.from_sequence(Sequence.from_immediate(["mix/100"]), rate=rate, mix=str(tagged))
    decoder = player._make_mix_input()
    assert decoder._is_looper
    reference = decoder._data[rate // 2:rate * 5 // 4] / 32768.0
    actual = decoder.read(rate * 3)
    assert not np.array_equal(actual[:, 0], actual[:, 1])
    np.testing.assert_array_equal(actual[:len(reference)], reference)
    np.testing.assert_array_equal(actual[rate:2 * rate], actual[rate * 7 // 4:rate * 11 // 4])
    decoder.close()
    assert not decoder.read(25).any()
