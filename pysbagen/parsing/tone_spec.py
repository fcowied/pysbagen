"""Tone specification parser."""

import re
from typing import List, Optional

from pysbagen.core.voice_spec import Voice, VoiceType


class ToneSpecParser:
    """Parser for tone specifications like '200+10/30' or 'pink/40'."""

    _PATTERNS = {
        "binaural": re.compile(
            r"^(\d+(?:\.\d+)?)([+-])(\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)$"
        ),
        "pink": re.compile(r"^pink/(\d+(?:\.\d+)?)$"),
        "mix": re.compile(r"^mix/(\d+(?:\.\d+)?)$"),
        "bell": re.compile(r"^bell\+(\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)$"),
        "spin": re.compile(r"^spin:(\d+(?:\.\d+)?)\+(\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)$"),
        "off": re.compile(r"^-?$"),
    }

    def parse(self, spec: str) -> Voice:
        """Parse a tone specification.

        Args:
            spec: Tone specification string

        Returns:
            Voice object

        Raises:
            ValueError: If the specification is invalid
        """
        spec = spec.strip()

        if not spec:
            return Voice.off()

        if spec == "-":
            return Voice.off()

        if spec.startswith("pink/"):
            match = self._PATTERNS["pink"].match(spec)
            if match:
                amp = float(match.group(1))
                return Voice.pink_noise(amp)
            raise ValueError(f"Invalid pink noise spec: {spec}")

        if spec.startswith("mix/"):
            match = self._PATTERNS["mix"].match(spec)
            if match:
                amp = float(match.group(1))
                return Voice.mix(amp)
            raise ValueError(f"Invalid mix spec: {spec}")

        if spec.startswith("bell+"):
            match = self._PATTERNS["bell"].match(spec)
            if match:
                freq = float(match.group(1))
                amp = float(match.group(2))
                return Voice.bell(freq, amp)
            raise ValueError(f"Invalid bell spec: {spec}")

        if spec.startswith("spin:"):
            match = self._PATTERNS["spin"].match(spec)
            if match:
                width = float(match.group(1))
                freq = float(match.group(2))
                amp = float(match.group(3))
                return Voice.spin(width, freq, amp)
            raise ValueError(f"Invalid spin spec: {spec}")

        match = self._PATTERNS["binaural"].match(spec)
        if match:
            carrier = float(match.group(1))
            sign = match.group(2)
            beat = float(match.group(3))
            amp = float(match.group(4))

            if sign == "-":
                beat = -beat

            return Voice.binaural(carrier, beat, amp)

        raise ValueError(f"Invalid tone spec: {spec}")

    def parse_list(self, specs: List[str]) -> List[Voice]:
        """Parse a list of tone specifications.

        Args:
            specs: List of tone specification strings

        Returns:
            List of Voice objects
        """
        voices = []
        for spec in specs:
            voice = self.parse(spec)
            voices.append(voice)
        return voices
