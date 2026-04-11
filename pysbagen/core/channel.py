"""Channel runtime state."""

from dataclasses import dataclass, field

from pysbagen.core.voice_spec import Voice, VoiceType


@dataclass
class Channel:
    """Runtime state of a channel during audio generation.

    Maintains the current voice specification and computed parameters
    needed for audio generation, including phase offsets and increments
    for the sine table lookup.
    """

    voice: Voice = field(default_factory=Voice.off)
    amp: float = 0.0
    amp2: float = 0.0
    inc1: int = 0
    inc2: int = 0
    off1: int = 0
    off2: int = 0
    bell_decay: int = 0
    bell_counter: int = 0

    @staticmethod
    def create() -> "Channel":
        """Create a new channel with default OFF voice."""
        return Channel(voice=Voice.off())

    def apply_voice(self, voice: Voice, rate: int, trigger: bool = False) -> None:
        """Apply a voice specification and compute channel parameters.

        Args:
            voice: Voice specification to apply
            rate: Sample rate in Hz
            trigger: If True, trigger bells on voice type change
        """
        from pysbagen._core.constants import CONSTANTS

        typ_changed = self.voice.typ != voice.typ
        self.voice = voice
        self.amp = voice.amp
        self.amp2 = voice.amp

        st_siz = CONSTANTS.ST_SIZ

        if voice.typ == VoiceType.BINAURAL:
            f1 = voice.carr + voice.res / 2.0
            f2 = voice.carr - voice.res / 2.0
            self.inc1 = int(f1 * st_siz * 65536.0 / rate)
            self.inc2 = int(f2 * st_siz * 65536.0 / rate)
            if typ_changed:
                self.off1 = 0
                self.off2 = 0

        elif voice.typ == VoiceType.BELL:
            self.inc1 = int(voice.carr * st_siz * 65536.0 / rate)
            self.inc2 = 0
            if typ_changed:
                self.off1 = 0
                self.off2 = 0
                self.bell_decay = 0
                self.bell_counter = 0
            if trigger and typ_changed:
                self.bell_decay = self.amp
                self.off2 = self.amp
                self.bell_counter = 0

        elif voice.typ == VoiceType.SPIN:
            self.inc1 = int(voice.res * st_siz * 65536.0 / rate)
            self.inc2 = int(voice.carr * 1e-6 * rate * (1 << 24) / CONSTANTS.ST_AMP)
            if typ_changed:
                self.off1 = 0
                self.off2 = 0

        elif voice.typ == VoiceType.MIX:
            self.inc1 = 0
            self.inc2 = 0

        elif voice.typ == VoiceType.PINK_NOISE:
            self.inc1 = 0
            self.inc2 = 0

        else:
            self.inc1 = 0
            self.inc2 = 0

    def reset(self) -> None:
        """Reset channel state."""
        self.off1 = 0
        self.off2 = 0
        self.bell_decay = 0
        self.bell_counter = 0
