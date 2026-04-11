"""Audio decoders."""

from pysbagen.decoders.base import AudioDecoder, AudioFormat
from pysbagen.decoders.wav import WavDecoder
from pysbagen.decoders.ogg import OggDecoder
from pysbagen.decoders.mp3 import Mp3Decoder
from pysbagen.decoders.raw import RawDecoder

__all__ = [
    "AudioDecoder",
    "AudioFormat",
    "WavDecoder",
    "OggDecoder",
    "Mp3Decoder",
    "RawDecoder",
]
