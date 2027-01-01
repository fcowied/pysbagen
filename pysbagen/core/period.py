"""Period class for sequence timing."""

from dataclasses import dataclass
from typing import List, Optional

from pysbagen.core.voice_spec import Voice, VoiceType
from pysbagen._core.constants import CONSTANTS


@dataclass
class FadeMode:
    """Fade mode for period transitions.

    Values match C implementation:
    0: HARDBR (<>)
    1: SMOOTH (--)
    2: CROSS (==)
    3: LINEAR

    Special negative values:
    -2: inherit from next (auto-created transitional period)
    -1: transitional period (at midpoint)
    -3: slide (->)
    """

    HARDBR = 0
    SMOOTH = 1
    CROSS = 2

    INHERIT = -2
    TRANSITIONAL = -1
    SLIDE = -3


@dataclass
class Period:
    """A time period with voice specifications.

    Represents a time period in the sequence with start and end times,
    and voice specifications for the beginning (v0) and end (v1) of
    the period for interpolation.

    Attributes:
        start_time: Start time in milliseconds from midnight
        end_time: End time in milliseconds from midnight
        v0: List of starting voices (one per channel)
        v1: List of ending voices (one per channel)
        fade_in: Fade mode at start of period (-1 = transitional, -2 = inherits from next)
        fade_out: Fade mode at end of period (-1 = transitional, -3 = slide)
        is_slide: Whether this is a continuous slide period
        fi_internal: Internal fade_in value for transitional periods
    """

    start_time: int
    end_time: int
    v0: List[Voice]
    v1: List[Voice]
    fade_in: int = FadeMode.SMOOTH
    fade_out: int = FadeMode.SMOOTH
    is_slide: bool = False
    fi_internal: Optional[int] = None

    def duration_ms(self) -> int:
        """Get duration in milliseconds."""
        return self.end_time - self.start_time

    def get_voice_at(self, time_ms: int, channel: int = 0) -> Voice:
        """Get interpolated voice for a specific channel at a specific time.

        Args:
            time_ms: Time in milliseconds
            channel: Channel index

        Returns:
            Interpolated voice
        """
        if not self.v0 or channel >= len(self.v0):
            return Voice.off()

        duration = self.duration_ms()
        if duration <= 0:
            return self.v0[channel].copy()

        t = (time_ms - self.start_time) / duration
        t = max(0.0, min(1.0, t))

        v0 = self.v0[channel] if channel < len(self.v0) else Voice.off()
        v1 = self.v1[channel] if channel < len(self.v1) else Voice.off()

        return v0.interpolate_to(v1, t)

    def get_voices_at(self, time_ms: int) -> List[Voice]:
        """Get interpolated voices at a specific time.

        Args:
            time_ms: Time in milliseconds

        Returns:
            List of interpolated voices (one per channel)
        """
        if not self.v0:
            return [Voice.off() for _ in range(CONSTANTS.N_CHANNELS)]
        duration = self.duration_ms()
        if duration <= 0:
            return [v.copy() for v in self.v0]
        if len(self.v0) != len(self.v1):
            return [self.get_voice_at(time_ms, i) for i in range(len(self.v0))]
        # Every channel uses the same time fraction. interpolate_to clamps it.
        t = (time_ms - self.start_time) / duration
        return [a.interpolate_to(b, t) for a, b in zip(self.v0, self.v1)]

    def copy(self) -> "Period":
        """Create a deep copy of this period."""
        return Period(
            start_time=self.start_time,
            end_time=self.end_time,
            v0=[v.copy() if v else Voice.off() for v in self.v0],
            v1=[v.copy() if v else Voice.off() for v in self.v1],
            fade_in=self.fade_in,
            fade_out=self.fade_out,
            is_slide=self.is_slide,
            fi_internal=self.fi_internal,
        )


def correct_periods(periods: List[Period], fade_interval_ms: int = 60000) -> List[Period]:
    """Correct periods by creating transitional periods for all fade types.

    This implements the same logic as correctPeriods() in the C version.

    For each adjacent pair (A, B):
    - SLIDE (->): A's voices slide to B's voices over A's full duration.
    - All other modes: create first_half (fade out) + second_half (fade in) around
      the midpoint, going through silence when voice types differ (unless CROSS mode).

    Args:
        periods: List of periods to correct
        fade_interval_ms: Default fade interval in milliseconds (default 60000)

    Returns:
        List of corrected periods
    """
    if not periods:
        return periods

    periods = [p.copy() for p in periods]
    max_channels = CONSTANTS.N_CHANNELS

    def t_per0(t1: int, t2: int) -> int:
        """Calculate period duration, handling 24-hour wrap."""
        if t2 >= t1:
            return t2 - t1
        return CONSTANTS.H24 - t1 + t2

    def t_mid(t1: int, t2: int) -> int:
        """Calculate midpoint time, handling 24-hour wrap."""
        per = t_per0(t1, t2)
        return (t1 + per // 2) % CONSTANTS.H24

    def voices_equal(v1: List[Voice], v2: List[Voice]) -> bool:
        """Check if two voice lists are equal."""
        if len(v1) != len(v2):
            return False
        for a, b in zip(v1, v2):
            if a.typ != b.typ or abs(a.amp - b.amp) > 0.01 or a.carr != b.carr or a.res != b.res:
                return False
        return True

    result: List[Period] = []
    i = 0

    while i < len(periods):
        p = periods[i]

        # SLIDE period: the full duration is a sliding transition from this
        # period's voices to the next period's voices.
        if p.fade_in == FadeMode.SLIDE:
            nxt = periods[i + 1] if i + 1 < len(periods) else None

            if nxt is None:
                # No next period — append as-is (likely silence at end of session)
                result.append(p)
                i += 1
                continue

            v0_data = [v.copy() if v else Voice.off() for v in p.v1]
            v1_data = [v.copy() if v else Voice.off() for v in nxt.v0]

            # For OFF<->non-OFF: give the OFF side the non-OFF type with amp=0
            # so interpolation works smoothly instead of switching type abruptly.
            for ch in range(max_channels):
                vp = v0_data[ch]
                vq = v1_data[ch]
                if vp.typ == VoiceType.OFF and vq.typ not in (VoiceType.OFF, VoiceType.BELL):
                    v0_data[ch] = vq.copy()
                    v0_data[ch].amp = 0.0
                elif vp.typ not in (VoiceType.OFF, VoiceType.BELL) and vq.typ == VoiceType.OFF:
                    v1_data[ch] = vp.copy()
                    v1_data[ch].amp = 0.0

            result.append(Period(
                start_time=p.start_time,
                end_time=nxt.start_time,
                v0=v0_data,
                v1=v1_data,
                fade_in=FadeMode.CROSS,
                fade_out=FadeMode.CROSS,
                is_slide=True,
            ))
            i += 1
            continue

        # Non-SLIDE period: create a transitional period to the next.
        # Skip if the next period is SLIDE — it handles its own incoming transition.
        if i + 1 < len(periods) and periods[i + 1].fade_in != FadeMode.SLIDE:
            nxt = periods[i + 1]
            mid_time = t_mid(p.start_time, nxt.start_time)

            fo = p.fade_out
            fi = nxt.fade_in

            # Use end state of current period (v1) as the start of the transition.
            v0_data = [v.copy() if v else Voice.off() for v in p.v1]
            v1_data = [v.copy() if v else Voice.off() for v in nxt.v0]

            midpt = 0

            for ch in range(max_channels):
                vp = v0_data[ch]
                vq = v1_data[ch]

                # For CROSS mode, different voice types do NOT force silence —
                # interpolation handles the type transition smoothly.
                need_silence = (
                    (fo == FadeMode.HARDBR or fi == FadeMode.HARDBR)
                    or (fo != FadeMode.CROSS and vp.typ != vq.typ)
                    or (
                        (fo == FadeMode.SMOOTH or fi == FadeMode.SMOOTH)
                        and vp.typ in (VoiceType.BINAURAL, VoiceType.SPIN)
                        and (vp.carr != vq.carr or vp.res != vq.res)
                    )
                )

                if need_silence:
                    midpt = 1
                    vp.amp = 0.0
                    vq.amp = 0.0
                elif vp.typ == VoiceType.BELL:
                    v0_data[ch] = Voice.off()
                    v1_data[ch] = Voice.off()
                else:
                    vp.amp = vq.amp = (vp.amp + vq.amp) / 2
                    if vp.typ in (VoiceType.BINAURAL, VoiceType.SPIN):
                        vp.carr = vq.carr = (vp.carr + vq.carr) / 2
                        vp.res = vq.res = (vp.res + vq.res) / 2

                v0_data[ch] = vp
                v1_data[ch] = vq

            if midpt:
                first_half = Period(
                    start_time=p.start_time,
                    end_time=mid_time,
                    v0=p.v0,
                    v1=v0_data,
                    fade_in=p.fade_in,
                    fade_out=FadeMode.CROSS,
                )
                second_half = Period(
                    start_time=mid_time,
                    end_time=nxt.start_time,
                    v0=v1_data,
                    v1=nxt.v0,
                    fade_in=FadeMode.CROSS,
                    fade_out=nxt.fade_out,
                )
                result.append(first_half)
                result.append(second_half)
            else:
                result.append(Period(
                    start_time=p.start_time,
                    end_time=nxt.start_time,
                    v0=p.v0,
                    v1=nxt.v0,
                    fade_in=p.fade_in,
                    fade_out=nxt.fade_out,
                ))

            i += 1
            continue

        result.append(p)
        i += 1

    merged: List[Period] = []
    for p in result:
        if p.duration_ms() <= 0:
            continue
        # Only merge adjacent constant (v0==v1) periods with the same voice.
        # Merging slides or mixed constant/slide would alter the interpolation.
        if (merged
                and merged[-1].end_time == p.start_time
                and voices_equal(merged[-1].v0, merged[-1].v1)
                and voices_equal(p.v0, p.v1)
                and voices_equal(merged[-1].v1, p.v0)):
            merged[-1].end_time = p.end_time
        else:
            merged.append(p)

    # Fade-in from silence at start: if the sequence ends in silence (last
    # input period is all-OFF/zero-amp) and the first output period doesn't
    # start from silence, set result[0].v0 to silence so it fades in naturally.
    # This replicates the intent of "NOW off ->" in sbg files where NOW == t0.
    def _is_silence(voices: List[Voice]) -> bool:
        return all(v.typ == VoiceType.OFF or v.amp == 0.0 for v in voices)

    last_input = periods[-1]
    if (merged
            and _is_silence(last_input.v0)
            and _is_silence(last_input.v1)
            and not _is_silence(merged[0].v0)):
        first = merged[0]
        new_v0 = []
        for v in first.v0:
            if v.typ == VoiceType.OFF:
                new_v0.append(v.copy())
            else:
                faded = v.copy()
                faded.amp = 0.0
                new_v0.append(faded)
        merged[0] = Period(
            start_time=first.start_time,
            end_time=first.end_time,
            v0=new_v0,
            v1=first.v1,
            fade_in=first.fade_in,
            fade_out=first.fade_out,
            is_slide=first.is_slide,
            fi_internal=first.fi_internal,
        )

    return merged
