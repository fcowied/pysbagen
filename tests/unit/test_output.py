"""Unit tests for output classes."""

import pytest
import tempfile
import os
import numpy as np

from pysbagen.output.base import FileOutput, WavOutput, StdoutOutput


def test_file_output_initialization(tmp_path):
    """Test FileOutput initialization."""
    output_file = tmp_path / "test.raw"
    output = FileOutput(str(output_file), 44100)
    assert output is not None
    assert output.sample_rate == 44100


def test_file_output_write(tmp_path):
    """Test writing to FileOutput."""
    output_file = tmp_path / "test.raw"
    output = FileOutput(str(output_file), 44100)

    chunk = np.zeros((512, 2), dtype=np.float64)
    output.write(chunk)
    output.stop()

    assert os.path.exists(str(output_file))


def test_file_output_multiple_chunks(tmp_path):
    """Test writing multiple chunks."""
    output_file = tmp_path / "test.raw"
    output = FileOutput(str(output_file), 44100)

    for _ in range(10):
        chunk = np.zeros((512, 2), dtype=np.float64)
        output.write(chunk)

    output.stop()
    assert os.path.getsize(str(output_file)) > 0


def test_wav_output_initialization(tmp_path):
    """Test WavOutput initialization."""
    output_file = tmp_path / "test.wav"
    output = WavOutput(str(output_file), 44100)
    assert output is not None
    assert output.sample_rate == 44100


def test_wav_output_write(tmp_path):
    """Test writing WAV file."""
    output_file = tmp_path / "test.wav"
    output = WavOutput(str(output_file), 44100)

    chunk = np.zeros((512, 2), dtype=np.float64)
    output.write(chunk)
    output.stop()

    assert os.path.exists(str(output_file))
    assert os.path.getsize(str(output_file)) > 44


def test_stdout_output_initialization():
    """Test StdoutOutput initialization."""
    output = StdoutOutput(44100)
    assert output is not None
    assert output.sample_rate == 44100


def test_output_stereo_format(tmp_path):
    """Test stereo audio format."""
    output_file = tmp_path / "test.raw"
    output = FileOutput(str(output_file), 44100)

    chunk = np.zeros((100, 2), dtype=np.float64)
    output.write(chunk)
    output.stop()

    assert output._channels == 2


def test_output_sample_rate(tmp_path):
    """Test sample rate."""
    output_file = tmp_path / "test.raw"
    output = FileOutput(str(output_file), 48000)
    assert output.sample_rate == 48000


def test_wav_finalizes_multiple_blocks(tmp_path):
    """Closing the stream records the full frame count and the last partial block."""
    import wave

    path = tmp_path / "blocks.wav"
    output = WavOutput(str(path), 48000)
    for size in (960, 960, 120):
        output.write(np.zeros((size, 2)))
    output.stop()
    with wave.open(str(path), "rb") as stream:
        assert stream.getnframes() == 2040
        assert len(stream.readframes(2040)) == 2040 * 4
