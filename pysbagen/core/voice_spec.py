"""Voice specification for a channel."""

from dataclasses import dataclass
from typing import Optional

from pysbagen.core.voice import VoiceType


@dataclass
class Voice:
    """Represents a voice specification for a channel.

    Attributes:
        typ: Type of voice (VoiceType enum)
        amp: Amplitude (internal scale 0-4096)
        carr: Carrier frequency in Hz (or width for spin)
        res: Resonance/beat frequency in Hz
    """

    typ: VoiceType = VoiceType.OFF
    amp: float = 0.0
    carr: float = 0.0
    res: float = 0.0

    @staticmethod
    def off() -> "Voice":
        """Create an OFF (silent) voice."""
        return Voice(typ=VoiceType.OFF, amp=0.0, carr=0.0, res=0.0)

    @staticmethod
    def binaural(carrier: float, beat: float, amp_percent: float) -> "Voice":
        """Create a binaural beat voice.

        Args:
            carrier: Carrier frequency in Hz
            beat: Beat frequency in Hz
            amp_percent: Amplitude as percentage (0-100)

        Returns:
            Voice configured for binaural beat
        """
        amp = (amp_percent / 100.0) * 4096.0
        return Voice(typ=VoiceType.BINAURAL, amp=amp, carr=carrier, res=beat)

    @staticmethod
    def pink_noise(amp_percent: float) -> "Voice":
        """Create a pink noise voice.

        Args:
            amp_percent: Amplitude as percentage (0-100)

        Returns:
            Voice configured for pink noise
        """
        amp = (amp_percent / 100.0) * 4096.0
        return Voice(typ=VoiceType.PINK_NOISE, amp=amp, carr=0.0, res=0.0)

    @staticmethod
    def bell(freq: float, amp_percent: float) -> "Voice":
        """Create a bell voice.

        Args:
            freq: Bell frequency in Hz
            amp_percent: Amplitude as percentage (0-100)

        Returns:
            Voice configured for bell sound
        """
        amp = (amp_percent / 100.0) * 4096.0
        return Voice(typ=VoiceType.BELL, amp=amp, carr=freq, res=0.0)

    @staticmethod
    def spin(width_us: float, freq: float, amp_percent: float) -> "Voice":
        """Create a spinning pink noise voice.

        Args:
            width_us: Spin width in microseconds
            freq: Spin frequency in Hz
            amp_percent: Amplitude as percentage (0-100)

        Returns:
            Voice configured for spinning pink noise
        """
        amp = (amp_percent / 100.0) * 4096.0
        return Voice(typ=VoiceType.SPIN, amp=amp, carr=width_us, res=freq)

    @staticmethod
    def mix(amp_percent: float) -> "Voice":
        """Create a mix voice for external audio input.

        Args:
            amp_percent: Amplitude as percentage (0-100)

        Returns:
            Voice configured for external audio mix
        """
        amp = (amp_percent / 100.0) * 4096.0
        return Voice(typ=VoiceType.MIX, amp=amp, carr=0.0, res=0.0)

    def copy(self) -> "Voice":
        """Create a deep copy of this voice."""
        return Voice(typ=self.typ, amp=self.amp, carr=self.carr, res=self.res)

    def interpolate_to(self, other: "Voice", t: float) -> "Voice":
        """Interpolate to another voice.

        Args:
            other: Target voice
            t: Interpolation factor (0.0=self, 1.0=other)

        Returns:
            Interpolated voice
        """
        t = max(0.0, min(1.0, t))
        return Voice(
            typ=self.typ if t < 0.5 else other.typ,
            amp=self.amp + (other.amp - self.amp) * t,
            carr=self.carr + (other.carr - self.carr) * t,
            res=self.res + (other.res - self.res) * t,
        )

    def to_percent(self) -> float:
        """Convert amplitude to percentage (0-100)."""
        return (self.amp / 4096.0) * 100.0
