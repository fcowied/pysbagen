"""Timeline management for playback."""

from functools import lru_cache
from typing import List, Optional

import numpy as np

from pysbagen._core.constants import CONSTANTS
from pysbagen._core.pink_noise import PinkNoiseGenerator
from pysbagen._core.sine_table import get_sine_table
from pysbagen.core.channel import Channel
from pysbagen.core.sequence import Sequence
from pysbagen.core.voice_spec import Voice, VoiceType


@lru_cache(maxsize=4)
def _block_arrays(size: int):
    """Share immutable indices and the seed-zero dither used by each block."""
    indices = np.arange(size, dtype=np.int64)
    dither = np.empty(size, dtype=np.int64)
    seed = 0
    for i in range(size):
        dither[i] = seed
        seed = (seed * 0x660D + 0xF35F) & 0xFFFF
    indices.flags.writeable = dither.flags.writeable = False
    return indices, dither


class Timeline:
    """Manages timeline and transitions during playback.

    Handles the generation of audio samples according to the sequence,
    including voice interpolation, fade calculations, and audio synthesis.
    """

    def __init__(
        self,
        sequence: Sequence,
        clock: "SystemClock",
        mix_input: Optional["MixInput"] = None,
    ):
        """Initialize a timeline.

        Args:
            sequence: Sequence to play
            clock: Clock for timing
            mix_input: Optional MixInput for external audio mixing
        """
        self.sequence = sequence
        self.clock = clock
        self.current_time: int = 0
        self.current_period: Optional[Period] = None
        self.fade_interval_ms: int = CONSTANTS.FADE_INTERVAL_DEFAULT

        # Keep integer multiplication wide even for a constant scalar gain.
        self._sine = np.asarray(get_sine_table().table, dtype=np.int64)
        self._channels = [Channel.create() for _ in range(CONSTANTS.N_CHANNELS)]
        self._pink_noise = PinkNoiseGenerator()
        self._noise_buf = np.zeros(256, dtype=np.int32)
        self._noise_off = 0
        self._bell_triggered = False
        self._wave_table = None
        self._mix_buf = np.zeros(1, dtype=np.int32)
        self._mix_input = mix_input
        self._mix_position = 0

        self._noise_buf[:] = self._pink_noise.generate_block(len(self._noise_buf))

    def set_time(self, time_ms: int) -> None:
        """Set the current playback time.

        Args:
            time_ms: Time in milliseconds
        """
        self.current_time = time_ms
        self.update()

    def update(self) -> bool:
        """Update timeline to current time.

        Returns:
            True if period changed
        """
        new_period = self.sequence.get_period_at(self.current_time)
        if new_period != self.current_period:
            self.current_period = new_period
            self._bell_triggered = True
            return True
        return False

    def get_voices_at(self, time_ms: Optional[int] = None) -> List[Voice]:
        """Get interpolated voices at a specific time.

        Args:
            time_ms: Time in milliseconds (uses current_time if None)

        Returns:
            List of 16 voices
        """
        if time_ms is None:
            time_ms = self.current_time

        period = self.sequence.get_period_at(time_ms)
        if period:
            return period.get_voices_at(time_ms)

        return [Voice.off() for _ in range(CONSTANTS.N_CHANNELS)]

    def get_fade_ratio(self, time_ms: int) -> float:
        """Get fade ratio at a specific time (0.0 to 1.0).

        Args:
            time_ms: Time in milliseconds

        Returns:
            Fade ratio from 0.0 to 1.0
        """
        period = self.sequence.get_period_at(time_ms)
        if not period:
            return 1.0

        duration = period.duration_ms()
        if duration <= 0:
            return 1.0

        t = (time_ms - period.start_time) / duration

        fade_duration = self.fade_interval_ms * 2

        if t < fade_duration / duration:
            return t * duration / fade_duration
        elif t > 1.0 - fade_duration / duration:
            return (1.0 - t) * duration / fade_duration

        return 1.0

    def get_fade_ratio_at_sample(
        self, sample_time_ms: int, sample_duration_ms: float
    ) -> np.ndarray:
        """Get fade ratio for each sample in a chunk.

        Args:
            sample_time_ms: Start time of the chunk in milliseconds
            sample_duration_ms: Duration of one sample in milliseconds

        Returns:
            Array of fade ratios (one per sample)
        """
        period = self.sequence.get_period_at(sample_time_ms)
        if not period:
            return np.ones(1, dtype=np.float64)

        duration = period.duration_ms()
        if duration <= 0:
            return np.ones(1, dtype=np.float64)

        fade_duration = self.fade_interval_ms * 2

        t_start = (sample_time_ms - period.start_time) / duration
        t_start = max(0.0, min(1.0, t_start))

        ratios = np.zeros(1, dtype=np.float64)
        for i in range(1):
            t = t_start + (i * sample_duration_ms) / duration
            t = max(0.0, min(1.0, t))

            if t < fade_duration / duration:
                ratios[i] = t * duration / fade_duration
            elif t > 1.0 - fade_duration / duration:
                ratios[i] = (1.0 - t) * duration / fade_duration
            else:
                ratios[i] = 1.0

        return ratios

    def _ensure_channels(
        self, voices: List[Voice], sample_rate: int, trigger: bool = False
    ) -> None:
        """Ensure channels are configured for the given voices.

        Args:
            voices: List of voice specifications
            sample_rate: Sample rate in Hz
            trigger: If True, trigger bells on voice type change
        """
        for i, voice in enumerate(voices):
            if i < len(self._channels):
                self._channels[i].apply_voice(voice, sample_rate, trigger)

    def generate_chunk(self, num_samples: int, sample_rate: int) -> np.ndarray:
        """Generate a chunk of audio samples (vectorized).

        Args:
            num_samples: Number of samples to generate
            sample_rate: Sample rate in Hz

        Returns:
            Array of shape (num_samples, 2) with stereo audio
        """
        st_mask = (CONSTANTS.ST_SIZ << 16) - 1

        # Voices at start and end of chunk (for per-sample amplitude interpolation)
        t_end = self.current_time + int(num_samples * 1000 / sample_rate)
        trigger = self.update()
        period = self.current_period
        if period and period.v0 and period.v0 == period.v1 and t_end < period.end_time:
            # A hold has no interpolation. Channel.apply_voice only reads these
            # specifications, and oscillator offsets live on the channels.
            voices_start = voices_end = period.v0
        else:
            voices_start = self.get_voices_at(self.current_time)
            voices_end = self.get_voices_at(t_end)

        self._ensure_channels(voices_start, sample_rate, trigger)

        # BELL requires stateful per-sample decay — fall back to loop
        has_bell = any(
            v.typ == VoiceType.BELL for v in voices_start if v
        )
        if has_bell:
            return self._generate_chunk_loop(num_samples, sample_rate)

        # Read mix buffer once for the whole chunk
        mix_20bit = None
        has_mix_voice = any(v.typ == VoiceType.MIX for v in voices_start if v)
        if self._mix_input is not None:
            raw = self._mix_input.read(num_samples)
            if raw is None:
                raw = np.zeros((num_samples, 2), dtype=np.float64)
            # C stores mix as 20-bit (16-bit << 4)
            mix_20bit = (raw * 32767).astype(np.int64) << 4

        # Pink noise block for the whole chunk
        noise_block = self._pink_noise.generate_block(num_samples)

        table = self._sine
        # Only retain ordinary playback buffers, never entire offline renders.
        if num_samples <= 16384:
            indices, rand = _block_arrays(num_samples)
        else:
            indices, rand = _block_arrays.__wrapped__(num_samples)

        out_l = np.zeros(num_samples, dtype=np.int64)
        out_r = np.zeros(num_samples, dtype=np.int64)

        # Passthrough mix (no MIX voice — rare but valid)
        if mix_20bit is not None and not has_mix_voice:
            out_l += mix_20bit[:, 0] << 12
            out_r += mix_20bit[:, 1] << 12

        for ch_idx in range(len(voices_start)):
            v0 = voices_start[ch_idx]
            v1 = voices_end[ch_idx]

            if v0.typ == VoiceType.OFF and v1.typ == VoiceType.OFF:
                continue

            # Per-sample amplitude interpolation (eliminates zipper noise)
            if v0.amp == v1.amp:
                amps = int(v0.amp)
            else:
                amps = np.linspace(v0.amp, v1.amp, num_samples).astype(np.int64)
            ch = self._channels[ch_idx]

            if v0.typ == VoiceType.BINAURAL:
                phases1 = (ch.off1 + indices * ch.inc1) & st_mask
                phases2 = (ch.off2 + indices * ch.inc2) & st_mask
                out_l += amps * table[phases1 >> 16]
                out_r += amps * table[phases2 >> 16]
                ch.off1 = int((ch.off1 + num_samples * ch.inc1) & st_mask)
                ch.off2 = int((ch.off2 + num_samples * ch.inc2) & st_mask)

            elif v0.typ == VoiceType.PINK_NOISE:
                out_l += amps * noise_block
                out_r += amps * noise_block

            elif v0.typ == VoiceType.SPIN:
                phases1 = (ch.off1 + indices * ch.inc1) & st_mask
                spin_vals = (ch.inc2 * table[phases1 >> 16]) >> 24
                noise_arr = np.asarray(self._noise_buf, dtype=np.int64)
                idx_l = (int(self._noise_off) + 128 + spin_vals) & 0xFF
                idx_r = (int(self._noise_off) + 128 - spin_vals) & 0xFF
                out_l += amps * noise_arr[idx_l]
                out_r += amps * noise_arr[idx_r]
                ch.off1 = int((ch.off1 + num_samples * ch.inc1) & st_mask)

            elif v0.typ == VoiceType.MIX:
                if mix_20bit is not None:
                    out_l += mix_20bit[:, 0] * amps
                    out_r += mix_20bit[:, 1] * amps

        # Dithering (same as C: add previous random word before right-shift)
        clamp = np.int64(0x7FFF0000)
        out_l = np.where(out_l <= clamp, out_l + rand, out_l)
        out_r = np.where(out_r <= clamp, out_r + rand, out_r)

        output = np.stack([
            out_l.astype(np.float64) / (65536.0 * 32768.0),
            out_r.astype(np.float64) / (65536.0 * 32768.0),
        ], axis=1)

        self.current_time = t_end
        self._noise_off = (self._noise_off + num_samples) & 0xFF

        return np.clip(output, -1.0, 1.0)

    def _generate_chunk_loop(self, num_samples: int, sample_rate: int) -> np.ndarray:
        """Fallback per-sample loop for chunks containing BELL voices."""
        table = get_sine_table().table
        st_mask = (CONSTANTS.ST_SIZ << 16) - 1

        voices = self.get_voices_at()
        has_mix_voice = any(v.typ == VoiceType.MIX for v in voices if v)

        if self._mix_input is not None:
            self._mix_buf = self._mix_input.read(num_samples)
            if self._mix_buf is None:
                self._mix_buf = np.zeros((num_samples, 2), dtype=np.float64)

        output = np.zeros((num_samples, 2), dtype=np.float64)
        rand0 = 0
        rand1 = 0

        noise = self._pink_noise.generate_block(num_samples)
        for i in range(num_samples):
            tot1 = 0
            tot2 = 0
            ns = int(noise[i])

            mix1 = mix2 = 0
            if self._mix_input is not None:
                mix1 = int(self._mix_buf[i, 0] * 32767) << 4
                mix2 = int(self._mix_buf[i, 1] * 32767) << 4
                if not has_mix_voice:
                    tot1 = mix1 << 12
                    tot2 = mix2 << 12

            for ch_idx in range(len(voices)):
                ch = self._channels[ch_idx]
                voice = voices[ch_idx]
                amp = int(voice.amp)

                if voice.typ == VoiceType.OFF:
                    continue

                if voice.typ == VoiceType.BINAURAL:
                    ch.off1 = (ch.off1 + ch.inc1) & st_mask
                    ch.off2 = (ch.off2 + ch.inc2) & st_mask
                    tot1 += amp * table[ch.off1 >> 16]
                    tot2 += int(ch.amp2) * table[ch.off2 >> 16]

                elif voice.typ == VoiceType.PINK_NOISE:
                    tot1 += ns * amp
                    tot2 += ns * amp

                elif voice.typ == VoiceType.BELL:
                    if ch.bell_decay > 0:
                        ch.off1 = (ch.off1 + ch.inc1) & st_mask
                        val = ch.bell_decay * table[ch.off1 >> 16]
                        tot1 += int(val)
                        tot2 += int(val)
                        ch.inc2 -= 1
                        if ch.inc2 < 0:
                            ch.inc2 = sample_rate // 20
                            ch.bell_decay = max(0, ch.bell_decay - 1 - ch.bell_decay // 12)

                elif voice.typ == VoiceType.SPIN:
                    ch.off1 = (ch.off1 + ch.inc1) & st_mask
                    val = (ch.inc2 * table[ch.off1 >> 16]) >> 24
                    noise_idx = (self._noise_off + 128 + val) & 0xFF
                    tot1 += amp * int(self._noise_buf[noise_idx])
                    noise_idx = (self._noise_off + 128 - val) & 0xFF
                    tot2 += amp * int(self._noise_buf[noise_idx])

                elif voice.typ == VoiceType.MIX:
                    if self._mix_input is not None:
                        tot1 += mix1 * amp
                        tot2 += mix2 * amp

            rand0 = rand1
            rand1 = (rand0 * 0x660D + 0xF35F) & 0xFFFF
            if tot1 <= 0x7FFF0000:
                tot1 += rand0
            if tot2 <= 0x7FFF0000:
                tot2 += rand0

            output[i, 0] = float(tot1 >> 16) / 32768.0
            output[i, 1] = float(tot2 >> 16) / 32768.0

        self.current_time += int(num_samples * 1000 / sample_rate)
        self._noise_off = (self._noise_off + num_samples) & 0xFF

        return output

    def play(
        self,
        output: "AudioOutput",
        duration_ms: Optional[int] = None,
        chunk_size: int = 1024,
        verbose: bool = False,
    ) -> None:
        """Play sequence to audio output.

        Args:
            output: Audio output to write to
            duration_ms: Duration in milliseconds (None for infinite)
            chunk_size: Number of samples per chunk
            verbose: If True, print status updates
        """
        sample_rate = output.sample_rate
        output.start()
        last_status_sec = -1
        chunk_duration_ms = chunk_size * 1000 // sample_rate
        prev_period_start = -1

        end_time_ms = (self.current_time + duration_ms) if duration_ms is not None else None

        if verbose:
            self._print_summary(sample_rate)

        try:
            while True:
                if end_time_ms is not None and self.current_time >= end_time_ms:
                    break

                chunk = self.generate_chunk(chunk_size, sample_rate)
                output.write(chunk)

                if verbose:
                    current_sec = self.current_time // 1000
                    if current_sec > last_status_sec:
                        period = self.sequence.get_period_at(self.current_time)
                        period_changed = period is None or period.start_time != prev_period_start
                        self._print_status(period_changed)
                        if period:
                            prev_period_start = period.start_time
                        last_status_sec = current_sec

        except KeyboardInterrupt:
            pass
        finally:
            output.stop()
            if verbose:
                print()

    def _print_summary(self, sample_rate: int) -> None:
        """Print sequence summary using rich."""
        from rich.console import Console
        from rich.panel import Panel
        from rich.text import Text

        console = Console()
        voices = self.get_voices_at()
        carrier_start = 0
        beat_start = 0

        for voice in voices:
            if voice and voice.typ in (VoiceType.BINAURAL, VoiceType.MIX):
                carrier_start = voice.carr
                beat_start = voice.res
                break

        carrier_end = carrier_start
        beat_end = beat_start
        seq_duration_sec = 0

        for period in self.sequence.periods:
            if period.v1:
                for voice in period.v1:
                    if voice and voice.typ in (VoiceType.BINAURAL, VoiceType.MIX):
                        carrier_end = voice.carr
                        beat_end = voice.res
            seq_duration_sec = max(seq_duration_sec, period.end_time // 1000)

        lines = []
        if carrier_start and beat_start:
            lines.append(f"Carrier: {carrier_start:.2f}Hz, Beat: {beat_start:.2f}Hz")

        carrier_minutes = seq_duration_sec / 60
        beat_minutes = carrier_minutes

        if carrier_start != carrier_end:
            lines.append(
                f"Carrier slides from {carrier_start:.0f}Hz to {carrier_end:.0f}Hz over {carrier_minutes:.0f} minutes"
            )
        if beat_start != beat_end:
            lines.append(
                f"Beat frequency slides from {beat_start:.1f}Hz to {beat_end:.1f}Hz over {beat_minutes:.0f} minutes"
            )

        lines.append(f"Sample rate: {sample_rate} Hz")

        if lines:
            for line in lines:
                console.print(line)
            console.print("")

    def _print_status(self, period_changed: bool = True) -> None:
        """Print current playback status with colors and ANSI cursor control."""
        import sys
        from rich.console import Console
        from rich.text import Text
        from io import StringIO

        is_tty = sys.stdout.isatty()

        period = self.sequence.get_period_at(self.current_time)
        ms = self.current_time
        h = ms // 3600000
        m = (ms % 3600000) // 60000
        s = (ms % 60000) // 1000

        def amp_display(amp: float) -> float:
            return amp / 40.96

        def voice_to_text(voice: Voice, prev: Voice, highlight: bool = False) -> Text:
            if not voice or voice.typ == VoiceType.OFF:
                return Text(" -", style="dim")
            if prev and voice.typ == prev.typ:
                if voice.typ == VoiceType.BINAURAL:
                    if (
                        voice.carr == prev.carr
                        and voice.res == prev.res
                        and abs(voice.amp - prev.amp) < 0.01
                    ):
                        return Text("  ::", style="dim")
                elif voice.typ == VoiceType.MIX and abs(voice.amp - prev.amp) < 0.01:
                    return Text("  ::", style="dim")
                elif voice.typ == VoiceType.PINK_NOISE and abs(voice.amp - prev.amp) < 0.01:
                    return Text("  ::", style="dim")

            if voice.typ == VoiceType.MIX:
                style = "cyan bold" if highlight else "cyan"
                return Text(f" mix/{amp_display(voice.amp):.2f}", style=style)
            elif voice.typ == VoiceType.PINK_NOISE:
                style = "magenta bold" if highlight else "magenta"
                return Text(f" pink/{amp_display(voice.amp):.2f}", style=style)
            elif voice.typ == VoiceType.BINAURAL:
                style = "green bold" if highlight else "green"
                return Text(
                    f" {voice.carr:.2f}+{voice.res:.2f}/{amp_display(voice.amp):.2f}", style=style
                )
            return Text(" -", style="dim")

        if period:
            v0 = period.v0
            v1 = period.v1
            nch = len([v for v in v0 if v and v.typ != VoiceType.OFF])

            line1 = Text()
            line1.append(
                f"* {h:02d}:{m:02d}:{s:02d}", style="yellow bold" if period_changed else "yellow"
            )
            prev = None
            for i in range(min(nch + 1, len(v0))):
                v = v0[i] if i < len(v0) else None
                line1.append(voice_to_text(v, prev, period_changed))
                prev = v

            line2 = Text()
            line2.append(f"  {h:02d}:{m:02d}:{s:02d}", style="yellow")
            prev = None
            for i in range(min(nch + 1, len(v1))):
                v = v1[i] if i < len(v1) else None
                line2.append(voice_to_text(v, prev))
                prev = v

            if is_tty:
                string_io = StringIO()
                console = Console(file=string_io, force_terminal=True, width=9999, soft_wrap=False)
                console.print(line2)
                line2_str = string_io.getvalue().rstrip("\n")
                if period_changed:
                    sys.stdout.write("\n")
                sys.stdout.write(f"\r\033[K{line2_str}")
                sys.stdout.flush()
            else:
                console = Console(soft_wrap=False)
                if period_changed:
                    console.print(line1)
                console.print(line2)
        else:
            voices = self.get_voices_at()
            parts = []
            for voice in voices:
                if voice and voice.typ != VoiceType.OFF:
                    if voice.typ == VoiceType.MIX:
                        parts.append(f"mix/{amp_display(voice.amp):.2f}")
                    elif voice.typ == VoiceType.PINK_NOISE:
                        parts.append(f"pink/{amp_display(voice.amp):.2f}")
                    elif voice.typ == VoiceType.BINAURAL:
                        parts.append(
                            f"{voice.carr:.2f}+{voice.res:.2f}/{amp_display(voice.amp):.2f}"
                        )
            console = Console(soft_wrap=False)
            console.print(f"{h:02d}:{m:02d}:{s:02d} {' '.join(parts)}")
