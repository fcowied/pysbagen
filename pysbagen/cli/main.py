"""pysbagen CLI entry point."""

import argparse
import sys
from typing import List, Optional

from pysbagen.clock.clock import SystemClock, PlaybackClock
from pysbagen.core.period import Period
from pysbagen.core.sequence import Sequence
from pysbagen.core.timeline import Timeline
from pysbagen.core.voice_spec import Voice
from pysbagen.output.base import FileOutput, StdoutOutput, WavOutput
from pysbagen.parsing.parser import SBGParser
from pysbagen.parsing.predefined import (
    BRAINWAVE_STATES,
    PredefinedGenerator,
    parse_drop_spec,
    parse_slide_spec,
)


# ---------------------------------------------------------------------------
# analyze-bg subcommand
# ---------------------------------------------------------------------------

def _cmd_analyze_bg(args: argparse.Namespace) -> int:
    from pysbagen.analysis.background import (
        analyze_background, apply_to_sbg, extract_carriers_from_sbg,
    )
    from pysbagen.analysis.psychoacoustic import PsychoacousticOptimizer, recommend_profile

    carriers = []
    if args.carriers:
        try:
            carriers = [float(c) for c in args.carriers.split(",")]
        except ValueError:
            print("Error: --carriers must be a comma-separated list of numbers, e.g. 100,200",
                  file=sys.stderr)
            return 1
    elif args.sbg:
        carriers = extract_carriers_from_sbg(args.sbg)

    optimizer = None
    if args.profile:
        optimizer = PsychoacousticOptimizer(profile=args.profile, gear=args.gear)

    try:
        proposal = analyze_background(
            args.background,
            carriers=carriers,
            binaural_margin_db=args.binaural_margin,
            binaural_ceiling_db=args.binaural_ceiling,
            optimizer=optimizer,
        )
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    print(f"Background: {args.background}")
    print(f"  Type:    {proposal.audio_type}")
    print(f"  RMS:     {proposal.rms_dbfs:.1f} dBFS")
    print(f"  Peak:    {proposal.peak_dbfs:.1f} dBFS")
    print(f"  Centroid:{proposal.spectral_centroid_hz:.0f} Hz")
    print()
    print(str(proposal))

    # When no profile was requested, show per-gear recommendations.
    # Use the carriers that were actually analysed (from the proposal), which may
    # include the internal defaults when neither --carriers nor --sbg was given.
    effective_carriers = sorted(proposal.binaural_per_carrier.keys()) if proposal.binaural_per_carrier else carriers
    if not args.profile and effective_carriers:
        rec_profile = recommend_profile(proposal.audio_type, proposal.spectral_centroid_hz)
        print()
        print(f"Recommended profile: {rec_profile}")
        print(f"Binaural amplitudes with --profile {rec_profile}:")
        gear_order = ["hifi", "studio", "open_back", "airpods", "earbuds", "cheap"]
        for gear in gear_order:
            opt = PsychoacousticOptimizer(profile=rec_profile, gear=gear)
            try:
                p = analyze_background(
                    args.background,
                    carriers=effective_carriers,
                    binaural_margin_db=args.binaural_margin,
                    binaural_ceiling_db=args.binaural_ceiling,
                    optimizer=opt,
                )
            except Exception:
                continue
            if p.binaural_per_carrier:
                amps = "  ".join(
                    f"{fc:.0f}Hz→{amp:.1f}" for fc, amp in sorted(p.binaural_per_carrier.items())
                )
            else:
                amps = f"all→{p.binaural:.1f}"
            print(f"  --gear {gear:<10} {amps}")

    if args.apply and args.sbg:
        print()
        apply_to_sbg(args.sbg, proposal, output_path=args.output, verbose=True)

    return 0


def _parse_analyze_bg(argv: List[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="pysbagen analyze-bg",
        description="Analyse a background audio file and propose balanced amplitudes.",
    )
    p.add_argument("background", help="Background audio file (OGG/WAV/MP3)")
    p.add_argument("--carriers", default=None, metavar="HZ,...",
                   help="Comma-separated carrier frequencies, e.g. 100,200,400")
    p.add_argument("--binaural-margin", type=float, default=12.0, metavar="DB",
                   help="dB above noise floor for binaural audibility (default: 12). "
                        "Increase if binaurals get lost in the background.")
    p.add_argument("--binaural-ceiling", type=float, default=20.0, metavar="DB",
                   help="Max dB below the mix for binaural voices (default: 20). "
                        "Lower values → louder, more assertive tones. "
                        "Higher values → quieter, more subtle entrainment.")
    p.add_argument(
        "--profile", default=None,
        choices=["astral", "gamma_sync", "schumann", "healing", "focus", "deep"],
        help="Psychoacoustic weighting profile (optional). Modulates per-carrier "
             "binaural amplitude based on frequency-dependent intent.",
    )
    p.add_argument(
        "--gear", default="hifi",
        choices=["airpods", "earbuds", "cheap", "studio", "open_back", "hifi"],
        help="Listening hardware profile for frequency-response correction (default: hifi).",
    )
    p.add_argument("--sbg", default=None, metavar="FILE",
                   help="Optional .sbg file to update with suggested amplitudes")
    p.add_argument("--apply", action="store_true",
                   help="Apply suggested amplitudes to --sbg (requires --sbg)")
    p.add_argument("-o", "--output", default=None,
                   help="Output .sbg path when using --apply (default: overwrite --sbg)")
    return p.parse_args(argv)


# ---------------------------------------------------------------------------
# apply-bg-levels subcommand
# ---------------------------------------------------------------------------

def _cmd_apply_bg_levels(args: argparse.Namespace) -> int:
    from pysbagen.analysis.background import (
        analyze_background, apply_to_sbg, extract_carriers_from_sbg,
    )

    carriers = []
    if args.carriers:
        try:
            carriers = [float(c) for c in args.carriers.split(",")]
        except ValueError:
            print("Error: --carriers must be a comma-separated list of numbers, e.g. 100,200",
                  file=sys.stderr)
            return 1
    else:
        carriers = extract_carriers_from_sbg(args.sbg)

    optimizer = None
    if args.profile:
        from pysbagen.analysis.psychoacoustic import PsychoacousticOptimizer
        optimizer = PsychoacousticOptimizer(profile=args.profile, gear=args.gear)

    try:
        proposal = analyze_background(
            args.background,
            carriers=carriers,
            binaural_margin_db=args.binaural_margin,
            binaural_ceiling_db=args.binaural_ceiling,
            optimizer=optimizer,
        )
        print(str(proposal))
        print()
        apply_to_sbg(args.sbg, proposal, output_path=args.output, verbose=True)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


def _parse_apply_bg_levels(argv: List[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="pysbagen apply-bg-levels",
        description="Analyse background audio and apply balanced amplitudes to a .sbg file.",
    )
    p.add_argument("background", help="Background audio file (OGG/WAV/MP3)")
    p.add_argument("sbg", help=".sbg file to update")
    p.add_argument("-o", "--output", default=None,
                   help="Output .sbg path (default: overwrite input .sbg)")
    p.add_argument("--carriers", default=None, metavar="HZ,...",
                   help="Comma-separated binaural carrier frequencies, e.g. 100,200,400")
    p.add_argument("--binaural-margin", type=float, default=12.0, metavar="DB",
                   help="dB above noise floor for binaural audibility (default: 12). "
                        "Increase if binaurals get lost in the background.")
    p.add_argument("--binaural-ceiling", type=float, default=20.0, metavar="DB",
                   help="Max dB below the mix for binaural voices (default: 20). "
                        "Lower values → louder, more assertive tones. "
                        "Higher values → quieter, more subtle entrainment.")
    p.add_argument(
        "--profile", default=None,
        choices=["astral", "gamma_sync", "schumann", "healing", "focus", "deep"],
        help="Psychoacoustic weighting profile (optional). Modulates per-carrier "
             "binaural amplitude based on frequency-dependent intent.",
    )
    p.add_argument(
        "--gear", default="hifi",
        choices=["airpods", "earbuds", "cheap", "studio", "open_back", "hifi"],
        help="Listening hardware profile for frequency-response correction (default: hifi).",
    )
    return p.parse_args(argv)


# ---------------------------------------------------------------------------
# make-loopable subcommand
# ---------------------------------------------------------------------------

def _cmd_make_loopable(args: argparse.Namespace) -> int:
    from pysbagen.analysis.looper import make_loopable

    try:
        make_loopable(
            args.input,
            output_path=args.output,
            min_loop_s=args.min_loop,
            max_loop_s=args.max_loop,
            fade_s=args.fade,
            audio_type_hint=args.type,
            preview=args.preview,
            verbose=True,
        )
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


def parse_args(args: Optional[List[str]] = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="pysbagen",
        description="Sequenced Binaural Beat Generator",
    )

    parser.add_argument(
        "-Q", "--quiet", action="store_true", help="Quiet mode (suppress status output)"
    )
    parser.add_argument(
        "-r",
        "--rate",
        type=int,
        default=44100,
        help="Sample rate in Hz (default: 44100)",
    )
    parser.add_argument(
        "-D", "--display", action="store_true", help="Display sequence without playing"
    )
    parser.add_argument(
        "-q",
        "--quick",
        type=float,
        help="Quick mode: run at MULT speed",
    )
    parser.add_argument("-S", action="store_true", help="Start from beginning (ignore clock time)")
    parser.add_argument("-E", action="store_true", help="End at sequence end")
    parser.add_argument("-T", "--start", type=str, help="Start at clock time (hh:mm)")
    parser.add_argument("-L", "--length", type=str, help="Length in mm:ss or hh:mm:ss")
    parser.add_argument("-o", "--output", type=str, help="Output to file instead of audio device")
    parser.add_argument("-O", "--stdout", action="store_true", help="Output raw audio to stdout")
    parser.add_argument("-W", "--wav", action="store_true", help="Output WAV format")
    parser.add_argument("-m", "--mix", type=str, help="Mix with audio file (WAV, OGG, MP3)")
    parser.add_argument(
        "-p",
        nargs="+",
        help="Pre-programmed sequence (drop, slide, or brainwave state)",
    )
    parser.add_argument(
        "-i",
        nargs="+",
        help="Immediate mode: play tone specs directly",
    )
    parser.add_argument("sequence_file", nargs="?", help="Sequence file (.sbg) to play")

    # Spatial audio (HRTF-based 3D spatialization of background audio)
    parser.add_argument(
        "--spatial-azimuth", type=float, default=None, metavar="DEG",
        help="Horizontal angle of background in degrees (0=front, 90=right, 180=back, 270=left)",
    )
    parser.add_argument(
        "--spatial-elevation", type=float, default=None, metavar="DEG",
        help="Vertical angle of background in degrees (0=horizon, 90=above, -90=below)",
    )
    parser.add_argument(
        "--spatial-distance", type=float, default=1.0, metavar="M",
        help="Distance of background source in metres (affects gain, default: 1.0)",
    )
    parser.add_argument(
        "--spatial-trajectory", type=str, default=None, metavar="WAYPOINTS",
        help=(
            "Animated background trajectory. Format: "
            "\"<time_s>s:<azimuth>,<elevation>,<distance> ...\" "
            "e.g. \"0s:0,0,3 60s:90,0,2 120s:180,0,3\""
        ),
    )
    parser.add_argument(
        "--spatial-hrtf", type=str, default="kemar", metavar="DATASET",
        help="HRTF dataset name (default: kemar)",
    )

    return parser.parse_args(args)


def _parse_trajectory(spec: str):
    """Parse --spatial-trajectory string into a list of (time_s, az, el, dist) tuples."""
    waypoints = []
    for token in spec.strip().split():
        try:
            time_part, pos_part = token.split(":", 1)
            time_s = float(time_part.rstrip("s"))
            az, el, dist = (float(v) for v in pos_part.split(","))
            waypoints.append((time_s, az, el, dist))
        except (ValueError, TypeError) as exc:
            raise ValueError(
                f"Invalid trajectory token '{token}'. "
                "Expected format: <time_s>s:<azimuth>,<elevation>,<distance>"
            ) from exc
    return waypoints


def _build_soundscape_config(args: argparse.Namespace):
    """Build a SoundscapeConfig from parsed CLI arguments, or return None."""
    from pysbagen.spatial.config import SoundscapeConfig

    has_position = args.spatial_azimuth is not None or args.spatial_elevation is not None
    has_trajectory = bool(args.spatial_trajectory)

    if not has_position and not has_trajectory:
        return None

    if has_trajectory:
        try:
            trajectory = _parse_trajectory(args.spatial_trajectory)
        except ValueError as exc:
            raise SystemExit(f"Error parsing --spatial-trajectory: {exc}")
        return SoundscapeConfig(trajectory=trajectory, hrtf=args.spatial_hrtf)

    return SoundscapeConfig(
        azimuth=args.spatial_azimuth if args.spatial_azimuth is not None else 0.0,
        elevation=args.spatial_elevation if args.spatial_elevation is not None else 0.0,
        distance=args.spatial_distance,
        hrtf=args.spatial_hrtf,
    )


def parse_time(time_str: str) -> int:
    """Parse time string to milliseconds."""
    parts = time_str.split(":")
    if len(parts) == 2:
        m, s = int(parts[0]), int(parts[1])
        if m >= 60:
            h = m // 60
            m = m % 60
        else:
            h = 0
    elif len(parts) == 3:
        h, m, s = int(parts[0]), int(parts[1]), int(parts[2])
    else:
        raise ValueError(f"Invalid time format: {time_str}")

    return (h * 3600 + m * 60 + s) * 1000


def _parse_make_loopable(argv: List[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="pysbagen make-loopable",
        description="Find loop points in an audio file and embed a SBAGEN_LOOPER tag.",
    )
    p.add_argument("input", help="Input audio file (OGG/WAV/MP3)")
    p.add_argument("-o", "--output", default=None,
                   help="Output OGG file (default: input with '-loop' suffix)")
    p.add_argument("--min-loop", type=float, default=10.0, metavar="S",
                   help="Minimum loop duration in seconds (default: 10)")
    p.add_argument("--max-loop", type=float, default=120.0, metavar="S",
                   help="Maximum loop duration in seconds (default: 120)")
    p.add_argument("--fade", type=float, default=2.0, metavar="S",
                   help="Crossfade duration in seconds (default: 2)")
    p.add_argument("--type", default=None,
                   choices=["nature_noise", "broadband_noise",
                            "music_rhythmic", "music_tonal", "ambient"],
                   help="Force audio type classification (auto-detected by default)")
    p.add_argument("--preview", action="store_true",
                   help="Export a WAV preview of the loop seam")
    return p.parse_args(argv)


def main(args: Optional[List[str]] = None) -> int:
    """Main entry point for PySBaGen."""
    argv = list(args) if args is not None else sys.argv[1:]

    # Dispatch subcommands before the main argument parser
    if argv and argv[0] == "analyze-bg":
        return _cmd_analyze_bg(_parse_analyze_bg(argv[1:]))
    if argv and argv[0] == "apply-bg-levels":
        return _cmd_apply_bg_levels(_parse_apply_bg_levels(argv[1:]))
    if argv and argv[0] == "make-loopable":
        return _cmd_make_loopable(_parse_make_loopable(argv[1:]))

    parsed_args = parse_args(args)

    sequence: Optional[Sequence] = None

    if parsed_args.p:
        specs = parsed_args.p
        seq_type = specs[0].lower()

        if seq_type == "drop":
            if len(specs) < 2:
                print("Error: -p drop requires a drop specification")
                return 1
            config = parse_drop_spec(specs[1])
            periods = PredefinedGenerator.generate_drop(config)
            sequence = Sequence(periods=periods)

        elif seq_type == "slide":
            if len(specs) < 2:
                print("Error: -p slide requires a slide specification")
                return 1
            config = parse_slide_spec(specs[1])
            periods = PredefinedGenerator.generate_slide(config)
            sequence = Sequence(periods=periods)

        elif seq_type in BRAINWAVE_STATES:
            state = BRAINWAVE_STATES[seq_type]

            beat_hz = state["beat"]
            voices = [
                Voice.binaural(200, beat_hz, 100),
                Voice.off(),
                Voice.off(),
                Voice.off(),
            ]
            while len(voices) < 16:
                voices.append(Voice.off())

            period = Period(
                start_time=0,
                end_time=86400000,
                v0=voices,
                v1=voices,
            )
            sequence = Sequence(periods=[period])

        else:
            brainwave_types = ", ".join(BRAINWAVE_STATES.keys())
            print(f"Error: Unknown sequence type '{seq_type}'")
            print(f"Available types: drop, slide, {brainwave_types}")
            return 1

    elif parsed_args.i:
        sequence = Sequence.from_immediate(parsed_args.i)

    elif parsed_args.sequence_file:
        parser = SBGParser()
        sequence = parser.parse_file(parsed_args.sequence_file)
        file_opts = sequence.file_options

        if file_opts.get("mix_bg") and not parsed_args.mix:
            parsed_args.mix = file_opts["mix_bg"]
        if file_opts.get("output") and not parsed_args.output:
            parsed_args.output = file_opts["output"]
            parsed_args.wav = True
        if file_opts.get("length") and not parsed_args.length:
            parsed_args.length = file_opts["length"]
        if file_opts.get("rate") and parsed_args.rate == 44100:
            parsed_args.rate = file_opts["rate"]
        if file_opts.get("quiet"):
            parsed_args.quiet = True
        if file_opts.get("wav"):
            parsed_args.wav = True

    else:
        print("Error: No sequence specified. Use -i, -p, or provide a sequence file.")
        return 1

    if sequence is None:
        print("Error: Failed to create sequence")
        return 1

    if parsed_args.display:
        print("Sequence:")
        for i, period in enumerate(sequence.periods):
            print(f"  Period {i}: {period.start_time}ms - {period.end_time}ms")
        return 0

    if parsed_args.output:
        if parsed_args.wav:
            output: "AudioOutput" = WavOutput(parsed_args.output, parsed_args.rate)
        else:
            output = FileOutput(parsed_args.output, parsed_args.rate)
    elif parsed_args.stdout:
        output = StdoutOutput(parsed_args.rate)
    else:
        try:
            from pysbagen.output.base import AudioDevice

            output = AudioDevice(parsed_args.rate)
        except ImportError:
            print("Error: sounddevice not installed. Use -o for file output.")
            return 1

    if parsed_args.quick:
        # Fast-forward mode: elapsed-time clock starting at 0
        clock = PlaybackClock(parsed_args.quick)
    elif parsed_args.S:
        # -S: start from beginning, real-time (elapsed clock starting at 0)
        clock = PlaybackClock(1.0)
    else:
        # Default: sync to system wall clock
        clock = SystemClock()

    mix_input = None
    if parsed_args.mix:
        from pysbagen.decoders.ogg import OggDecoder
        from pysbagen.decoders.wav import WavDecoder

        ext = parsed_args.mix.lower().split(".")[-1]
        if ext == "ogg":
            mix_input = OggDecoder(parsed_args.mix, parsed_args.rate)
        else:
            mix_input = WavDecoder(parsed_args.mix, parsed_args.rate)

        try:
            soundscape = _build_soundscape_config(parsed_args)
        except Exception as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

        if soundscape is not None:
            try:
                from pysbagen.spatial.hrtf import HRTFDatabase
                from pysbagen.spatial.decoder import SpatialDecoder
            except ImportError:
                print(
                    "Error: Spatial audio requires 'sofar' and 'scipy'. "
                    "Install with: pip install pysbagen[audio]",
                    file=sys.stderr,
                )
                return 1
            hrtf_db = HRTFDatabase(soundscape.hrtf)
            mix_input = SpatialDecoder(mix_input, soundscape, parsed_args.rate, hrtf_db)

    timeline = Timeline(sequence, clock, mix_input)

    duration_ms = None
    if parsed_args.length:
        try:
            duration_ms = parse_time(parsed_args.length)
        except ValueError as e:
            print(f"Error parsing -L: {e}")
            return 1

    verbose = not parsed_args.quiet
    timeline.play(output, duration_ms, verbose=verbose)

    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
