"""Sequence and Timeline classes."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Union

from pysbagen.core.period import Period
from pysbagen.core.voice_spec import Voice


@dataclass
class BlockDef:
    """Block definition for reusable sequence blocks."""

    lines: List[str] = field(default_factory=list)


@dataclass
class VoiceSet:
    """A named set of voices."""

    voices: List[Voice] = field(default_factory=list)


@dataclass
class Sequence:
    """A collection of periods forming a complete sequence."""

    periods: List[Period] = field(default_factory=list)
    name_defs: Dict[str, Union[VoiceSet, BlockDef]] = field(default_factory=dict)
    file_options: Dict = field(default_factory=dict)

    def add_period(self, period: Period) -> None:
        """Add a period to the sequence, maintaining sorted order."""
        self.periods.append(period)
        self.periods.sort(key=lambda p: p.start_time)

    def add_name_def(self, name: str, definition: Union[VoiceSet, BlockDef]) -> None:
        """Add a named definition."""
        self.name_defs[name] = definition

    def get_period_at(self, time_ms: int) -> Optional[Period]:
        """Get the period active at a specific time.

        Args:
            time_ms: Time in milliseconds from midnight

        Returns:
            Period or None
        """
        for period in self.periods:
            if period.start_time <= time_ms < period.end_time:
                return period
        return None

    def validate(self) -> List[str]:
        """Validate the sequence.

        Returns:
            List of error messages
        """
        errors = []
        for i, period in enumerate(self.periods):
            if period.start_time >= period.end_time:
                errors.append(f"Period {i}: start_time >= end_time")
            if not period.v0:
                errors.append(f"Period {i}: no v0 voices")
        return errors

    @classmethod
    def from_file(cls, path: str) -> "Sequence":
        """Load from a .sbg file."""
        from pysbagen.parsing.parser import SBGParser

        parser = SBGParser()
        return parser.parse_file(path)

    @classmethod
    def from_immediate(cls, specs: List[str]) -> "Sequence":
        """Create from immediate mode specifications."""
        from pysbagen.parsing.tone_spec import ToneSpecParser

        parser = ToneSpecParser()
        voices = parser.parse_list(specs)

        while len(voices) < 16:
            voices.append(Voice.off())

        period = Period(
            start_time=0,
            end_time=86400000,
            v0=voices,
            v1=voices,
        )

        return cls(periods=[period])
