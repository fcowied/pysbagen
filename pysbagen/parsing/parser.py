"""SBG file parser."""

import argparse
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

from pysbagen._core.constants import CONSTANTS
from pysbagen.core.period import FadeMode, Period, correct_periods
from pysbagen.core.sequence import BlockDef, Sequence, VoiceSet
from pysbagen.core.voice_spec import Voice
from pysbagen.parsing.tone_spec import ToneSpecParser


class SBGParser:
    """Parser for .sbg sequence files."""

    _TIME_PATTERN = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$")
    _REL_TIME_PATTERN = re.compile(r"^\+(\d{1,2}):(\d{2})(?::(\d{2}))?$")

    def __init__(self):
        """Initialize the parser."""
        self._tone_parser = ToneSpecParser()
        self._name_defs: Dict[str, Union[VoiceSet, BlockDef]] = {}
        self._opt_E = False
        self._opt_Wo: Optional[str] = None
        self._opt_m: Optional[str] = None
        self._opt_L: Optional[str] = None
        self._opt_r: Optional[int] = None
        self._opt_Q: bool = False
        self._opt_W: bool = False
        self._opt_o: Optional[str] = None

    def parse_file(self, path: str) -> Sequence:
        """Parse a .sbg file.

        Args:
            path: Path to the .sbg file

        Returns:
            Parsed sequence
        """
        content = Path(path).read_text()
        return self.parse_string(content)

    def parse_string(self, content: str) -> Sequence:
        """Parse .sbg content from a string."""
        self._name_defs.clear()
        self._opt_E = False
        self._opt_Wo = None
        self._opt_m = None
        self._opt_L = None
        self._opt_r = None
        self._opt_Q = False
        self._opt_W = False
        self._opt_o = None

        lines = content.strip().split("\n")
        periods: List[Period] = []
        last_time: Optional[int] = None
        last_abs_time: Optional[int] = None
        i = 0

        while i < len(lines):
            line = lines[i].strip()

            if not line or line.startswith("#"):
                i += 1
                continue

            if line.startswith("*"):
                line = line[1:].strip()
                if not line:
                    i += 1
                    continue
            elif not (line.startswith("+") or line[0].isdigit()):
                if not self._looks_like_valid_input(line):
                    i += 1
                    continue

            if line.startswith("-"):
                self._parse_options(line)
                i += 1
                continue

            if ":" in line and self._is_name_def(line, lines, i):
                end_i = self._parse_name_def(lines, i)
                i = end_i
                continue

            main_period = self._parse_time_line(line, last_abs_time, lines, i)
            if main_period:
                periods.append(main_period)
                last_time = main_period.start_time
                if not line.startswith("+"):
                    last_abs_time = main_period.start_time

            i += 1

        for j in range(len(periods) - 1):
            periods[j].end_time = periods[j + 1].start_time

        periods = correct_periods(periods, fade_interval_ms=CONSTANTS.FADE_INTERVAL_DEFAULT)

        seq = Sequence(periods=periods, name_defs=self._name_defs)
        seq.file_options = {
            "output": self._opt_Wo or self._opt_o,
            "mix_bg": self._opt_m,
            "length": self._opt_L,
            "rate": self._opt_r,
            "quiet": self._opt_Q,
            "wav": self._opt_W,
        }
        return seq

    def _is_name_def(self, line: str, lines: List[str], start_idx: int) -> bool:
        """Check if a line is a name definition."""
        match = re.match(r"^([a-zA-Z_][a-zA-Z0-9_-]*):", line)
        if not match:
            return False

        name = match.group(1)
        parts = line.split(":", 1)

        if len(parts) != 2:
            return False

        value = parts[1].strip()

        if name.startswith("wave") and len(name) == 6:
            try:
                int(name[4:6])
                return True
            except ValueError:
                pass

        if value == "{":
            return True

        if not value:
            return False

        return True

    def _parse_name_def(self, lines: List[str], start_idx: int) -> int:
        """Parse a name definition line."""
        line = lines[start_idx]
        name, rest = line.split(":", 1)
        rest = rest.strip()

        if name.startswith("wave") and len(name) == 6:
            try:
                wave_id = int(name[4:6])
            except ValueError:
                return start_idx + 1
            return start_idx + 1

        if rest == "{":
            return self._parse_block_def(lines, start_idx)

        voices = self._tone_parser.parse_list(rest.split())
        while len(voices) < CONSTANTS.N_CHANNELS:
            voices.append(Voice.off())

        self._name_defs[name] = VoiceSet(voices)
        return start_idx + 1

    def _parse_block_def(self, lines: List[str], start_idx: int) -> int:
        """Parse a block definition."""
        line = lines[start_idx]
        name = line.split(":")[0].strip()

        block_lines: List[str] = []
        i = start_idx + 1

        while i < len(lines):
            block_line = lines[i].strip()
            if block_line == "}":
                self._name_defs[name] = BlockDef(block_lines)
                return i + 1
            if block_line:
                block_lines.append(block_line)
            i += 1

        return i

    def _parse_time_line(
        self, line: str, last_abs_time: Optional[int], lines: List[str], line_idx: int
    ) -> Optional[Period]:
        """Parse a time line.

        Returns:
            Period object or None if not a valid time line.
        """
        parts = line.split()
        if not parts:
            return None

        if parts[0] == "*":
            parts = parts[1:]
            if not parts:
                return None

        time_str = parts[0]
        time_ms = self._parse_time(time_str, last_abs_time)

        if last_abs_time is not None and time_ms < last_abs_time:
            time_ms += CONSTANTS.H24

        fade_in = FadeMode.SMOOTH
        fade_out = FadeMode.SMOOTH

        mode = None
        for part in parts[1:]:
            if part in ("<>", "-", "--", "=="):
                mode = part
                break

        if mode:
            if mode == "<>":
                fade_in = FadeMode.HARDBR
                fade_out = FadeMode.HARDBR
            elif mode in ("--", "=="):
                fade_in = FadeMode.CROSS
                fade_out = FadeMode.CROSS

        remaining_parts = parts[1:]
        name = ""
        has_slide = False

        for part in remaining_parts:
            if part in ("<>", "-", "=", "--", "=="):
                continue
            if part == "->":
                has_slide = True
            elif not name:
                name = part

        fade_in_val = fade_in
        if has_slide:
            fade_in_val = FadeMode.SLIDE

        if name in self._name_defs:
            defn = self._name_defs[name]
            if isinstance(defn, VoiceSet):
                voices_copy = [v.copy() if v else Voice.off() for v in defn.voices]
                while len(voices_copy) < CONSTANTS.N_CHANNELS:
                    voices_copy.append(Voice.off())
                return Period(
                    start_time=time_ms,
                    end_time=time_ms + CONSTANTS.H24,
                    v0=voices_copy,
                    v1=[v.copy() if v else Voice.off() for v in defn.voices[: CONSTANTS.N_CHANNELS]]
                    + [Voice.off() for _ in range(max(0, CONSTANTS.N_CHANNELS - len(defn.voices)))],
                    fade_in=fade_in_val,
                    fade_out=fade_out,
                )
            else:
                return Period(
                    start_time=time_ms,
                    end_time=time_ms + CONSTANTS.H24,
                    v0=[Voice.off() for _ in range(CONSTANTS.N_CHANNELS)],
                    v1=[Voice.off() for _ in range(CONSTANTS.N_CHANNELS)],
                    fade_in=fade_in_val,
                    fade_out=fade_out,
                )
        elif name:
            try:
                voices = self._tone_parser.parse_list([name])
                while len(voices) < CONSTANTS.N_CHANNELS:
                    voices.append(Voice.off())
                return Period(
                    start_time=time_ms,
                    end_time=time_ms + CONSTANTS.H24,
                    v0=[v.copy() if v else Voice.off() for v in voices[: CONSTANTS.N_CHANNELS]],
                    v1=[v.copy() if v else Voice.off() for v in voices[: CONSTANTS.N_CHANNELS]],
                    fade_in=fade_in_val,
                    fade_out=fade_out,
                )
            except ValueError:
                pass

        return Period(
            start_time=time_ms,
            end_time=time_ms + CONSTANTS.H24,
            v0=[Voice.off() for _ in range(CONSTANTS.N_CHANNELS)],
            v1=[Voice.off() for _ in range(CONSTANTS.N_CHANNELS)],
            fade_in=fade_in_val,
            fade_out=fade_out,
        )

    def _parse_time(self, time_str: str, last_abs_time: Optional[int] = None) -> int:
        """Parse a time string to milliseconds.

        Args:
            time_str: Time string (e.g., "00:05:08" or "+00:00:16")
            last_abs_time: Last absolute time seen (for relative time calculation)
        """
        if time_str.startswith("+"):
            match = self._REL_TIME_PATTERN.match(time_str)
            if not match:
                raise ValueError(f"Invalid time format: {time_str}")
            hours = int(match.group(1))
            minutes = int(match.group(2))
            seconds = int(match.group(3)) if match.group(3) else 0
            offset_ms = (hours * 3600 + minutes * 60 + seconds) * 1000
            return last_abs_time + offset_ms if last_abs_time is not None else offset_ms

        match = self._TIME_PATTERN.match(time_str)
        if not match:
            raise ValueError(f"Invalid time format: {time_str}")

        hours = int(match.group(1))
        minutes = int(match.group(2))
        seconds = int(match.group(3)) if match.group(3) else 0

        return (hours * 3600 + minutes * 60 + seconds) * 1000

    def _looks_like_valid_input(self, line: str) -> bool:
        """Check if a line looks like valid SBG input."""
        if not line:
            return False
        if line.startswith("-") or line.startswith("mix/") or line.startswith("pink/"):
            return True
        if ":" in line:
            name = line.split(":")[0]
            if name.isidentifier() or name.startswith("wave"):
                return True
        return False

    def _parse_options(self, line: str) -> None:
        """Parse command-line options from the file."""
        parser = argparse.ArgumentParser(add_help=False)
        parser.add_argument("-S", action="store_true")
        parser.add_argument("-E", action="store_true")
        parser.add_argument("-Q", action="store_true")
        parser.add_argument("-W", action="store_true")
        parser.add_argument("-q", type=float)
        parser.add_argument("-r", type=int)
        parser.add_argument("-T", type=str)
        parser.add_argument("-L", type=str)
        parser.add_argument("-Wo", type=str)
        parser.add_argument("-o", type=str)
        parser.add_argument("-m", type=str)

        try:
            args, _ = parser.parse_known_args(line.split())
            if args.E:
                self._opt_E = True
            if args.Q:
                self._opt_Q = True
            if args.W:
                self._opt_W = True
            if args.Wo:
                self._opt_Wo = args.Wo
            if args.o:
                self._opt_o = args.o
            if args.m:
                self._opt_m = args.m
            if args.L:
                self._opt_L = args.L
            if args.r:
                self._opt_r = args.r
        except SystemExit:
            pass
