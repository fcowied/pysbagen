"""Predefined sequence generators."""

import math
import re
from dataclasses import dataclass
from typing import Dict, List, Optional

from pysbagen._core.constants import CONSTANTS
from pysbagen.core.period import Period
from pysbagen.core.voice_spec import Voice

BRAINWAVE_STATES: Dict[str, Dict[str, float]] = {
    "delta": {"beat": 2.0, "description": "Deep sleep (0.5-4 Hz)"},
    "theta": {"beat": 6.0, "description": "Drowsiness, light sleep (4-8 Hz)"},
    "alpha": {"beat": 10.0, "description": "Relaxed, calm (8-13 Hz)"},
    "low-alpha": {"beat": 9.0, "description": "Low alpha (7-10 Hz)"},
    "mid-range": {"beat": 10.5, "description": "Mid-range alpha (10-12 Hz)"},
    "sigma": {"beat": 14.0, "description": "Sleep spindle (12-16 Hz)"},
    "beta": {"beat": 18.0, "description": "Active thinking (13-30 Hz)"},
    "low-beta": {"beat": 15.0, "description": "Low beta (12-15 Hz)"},
    "high-beta": {"beat": 22.0, "description": "High beta (18-30 Hz)"},
    "gamma": {"beat": 40.0, "description": "Peak performance (30-100 Hz)"},
}

BEAT_TARGETS = [4.4, 3.7, 3.1, 2.5, 2.0, 1.5, 1.2, 0.9, 0.7, 0.5, 0.4, 0.3]
STEP_LENGTHS = {"s": 1, "k": 1, "default": 3}


@dataclass
class DropConfig:
    """Configuration for drop sequences."""

    drop_minutes: int = 30
    hold_minutes: int = 30
    wake_minutes: int = 3
    carrier_hz: float = 200.0
    level: int = 2
    slide: bool = False
    continuous: bool = False
    wakeup: bool = False
    amplitude: float = 100.0

    @classmethod
    def from_spec(cls, spec: str, time_spec: Optional[str] = None) -> "DropConfig":
        """Parse a drop specification string."""
        match = re.match(r"^(\d{2})([a-l])([sk])?(\+)?(\^)?(?:/(\d+(?:\.\d+)?))?$", spec)

        if not match:
            raise ValueError(f"Invalid drop spec: {spec}")

        level = int(match.group(1))
        depth = match.group(2)
        mode = match.group(3)
        continuous = match.group(4) is not None
        wakeup = match.group(5) is not None
        amplitude = float(match.group(6)) if match.group(6) else 100.0

        config = cls(
            level=level,
            slide=(mode == "s"),
            continuous=continuous,
            wakeup=wakeup,
            amplitude=amplitude,
        )

        if time_spec:
            time_match = re.match(r"t(\d+),?(\d+)?,?(\d+)?", time_spec)
            if time_match:
                config.drop_minutes = int(time_match.group(1))
                if time_match.group(2):
                    config.hold_minutes = int(time_match.group(2))
                if time_match.group(3):
                    config.wake_minutes = int(time_match.group(3))

        return config


@dataclass
class SlideConfig:
    """Configuration for slide sequences."""

    duration_minutes: int = 30
    carrier_start_hz: float = 205.0
    carrier_end_hz: float = 200.0
    beat_hz: float = 4.0
    amplitude: float = 100.0

    @classmethod
    def from_spec(cls, spec: str, time_spec: Optional[str] = None) -> "SlideConfig":
        """Parse a slide specification string."""
        match = re.match(r"^(\d+(?:\.\d+)?)([+-])(\d+(?:\.\d+)?)(?:/(\d+(?:\.\d+)?))?$", spec)

        if not match:
            raise ValueError(f"Invalid slide spec: {spec}")

        carrier = float(match.group(1))
        sign = match.group(2)
        beat = float(match.group(3))
        amplitude = float(match.group(4)) if match.group(4) else 100.0

        config = cls(
            carrier_start_hz=carrier,
            carrier_end_hz=carrier,
            beat_hz=beat,
            amplitude=amplitude,
        )

        if sign == "-":
            config.carrier_end_hz = carrier - beat

        if time_spec:
            time_match = re.match(r"t(\d+)", time_spec)
            if time_match:
                config.duration_minutes = int(time_match.group(1))

        return config


class PredefinedGenerator:
    """Generator for predefined sequences."""

    @staticmethod
    def generate_drop(config: DropConfig) -> List[Period]:
        """Generate a drop sequence matching the C implementation."""
        periods: List[Period] = []

        step_sec = 180 if not config.slide else 60
        len0 = config.drop_minutes * 60
        len1 = config.hold_minutes * 60
        len2 = config.wake_minutes * 60

        n_step = 1 + (len0 - 1) // step_sec
        len0 = n_step * step_sec

        beat_target = BEAT_TARGETS[min(config.level, len(BEAT_TARGETS) - 1)]

        c0 = config.carrier_hz + 5.0
        c2 = config.carrier_hz

        beats = []
        for i in range(n_step):
            beat = 10.0 * math.exp(math.log(beat_target / 10.0) * i / (n_step - 1))
            beats.append(beat)

        current_time = 0
        end = len0 if not config.continuous else len0 + len1

        if config.slide:
            for i in range(n_step):
                tim = i * len0 // max(1, n_step - 1)
                carr = c0 + (c2 - c0) * tim / max(1, len0)
                beat = beats[i]
                amp_percent = config.amplitude

                next_i = i + 1 if i < n_step - 1 else i
                next_tim = (i + 1) * len0 // max(1, n_step - 1)
                next_carr = c0 + (c2 - c0) * next_tim / max(1, len0)
                next_beat = beats[next_i]

                v0 = [Voice.binaural(carr, beat, amp_percent)] + [
                    Voice.off() for _ in range(CONSTANTS.N_CHANNELS - 1)
                ]
                v1 = [Voice.binaural(next_carr, next_beat, amp_percent)] + [
                    Voice.off() for _ in range(CONSTANTS.N_CHANNELS - 1)
                ]

                period_end = (
                    (i + 1) * len0 // max(1, n_step - 1)
                    if i < n_step - 1
                    else (len0 if not config.continuous else end)
                )
                period_end *= 1000

                period = Period(
                    start_time=current_time,
                    end_time=period_end,
                    v0=v0,
                    v1=v1,
                    is_slide=True,
                )
                periods.append(period)
                current_time = period_end
        else:
            stepslide = 5 if step_sec < 90 else 10
            lim = len0 // step_sec

            for i in range(lim):
                tim0 = i * step_sec
                tim1 = (i + 1) * step_sec
                carr = c0 + (c2 - c0) * tim1 / max(1, len0)
                beat_i = min(i, n_step - 1)
                beat = beats[beat_i]
                amp_percent = config.amplitude

                v0 = [Voice.binaural(carr, beat, amp_percent)] + [
                    Voice.off() for _ in range(CONSTANTS.N_CHANNELS - 1)
                ]

                next_i = min(i + 1, n_step - 1)
                next_beat = beats[next_i]
                v1 = [Voice.binaural(carr, next_beat, amp_percent)] + [
                    Voice.off() for _ in range(CONSTANTS.N_CHANNELS - 1)
                ]

                period_end = (tim1 - stepslide) * 1000

                period = Period(
                    start_time=current_time,
                    end_time=period_end,
                    v0=v0,
                    v1=v1,
                    is_slide=False,
                )
                periods.append(period)
                current_time = period_end

        if config.wakeup and len2 > 0:
            v0 = [
                Voice.binaural(c2, beats[-1], config.amplitude) for _ in range(CONSTANTS.N_CHANNELS)
            ]
            v1 = [
                Voice.binaural(c0, beats[0], config.amplitude) for _ in range(CONSTANTS.N_CHANNELS)
            ]
            wake_period = Period(
                start_time=current_time,
                end_time=current_time + len2 * 1000,
                v0=v0,
                v1=v1,
                is_slide=True,
            )
            periods.append(wake_period)

        off_period = Period(
            start_time=current_time,
            end_time=current_time + 10000,
            v0=[Voice.off() for _ in range(CONSTANTS.N_CHANNELS)],
            v1=[Voice.off() for _ in range(CONSTANTS.N_CHANNELS)],
        )
        periods.append(off_period)

        return periods

    @staticmethod
    def generate_slide(config: SlideConfig) -> List[Period]:
        """Generate a slide sequence."""
        duration_ms = config.duration_minutes * 60 * 1000
        amp_percent = config.amplitude

        v0 = [
            Voice.binaural(config.carrier_start_hz, config.beat_hz, amp_percent)
            for _ in range(CONSTANTS.N_CHANNELS)
        ]
        v1 = [
            Voice.binaural(config.carrier_end_hz, config.beat_hz, amp_percent)
            for _ in range(CONSTANTS.N_CHANNELS)
        ]

        period = Period(
            start_time=0,
            end_time=duration_ms,
            v0=v0,
            v1=v1,
            is_slide=True,
        )

        return [period]


def parse_drop_spec(spec: str, time_spec: Optional[str] = None) -> DropConfig:
    """Parse a drop specification string."""
    return DropConfig.from_spec(spec, time_spec)


def parse_slide_spec(spec: str, time_spec: Optional[str] = None) -> SlideConfig:
    """Parse a slide specification string."""
    return SlideConfig.from_spec(spec, time_spec)
