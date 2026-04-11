# API Reference

Complete Python API documentation for PySBaGen.

---

## Package Structure

```
pysbagen/
├── pysbagen/
│   ├── __init__.py          # Top-level functions: play, render, to_array, play_spec
│   ├── player.py            # Player class, ArrayOutput class
│   ├── analysis/
│   │   ├── audio_type.py    # classify_file, classify_audio, AudioProfile, AudioType
│   │   ├── background.py    # analyze_background, apply_to_sbg, AmplitudeProposal
│   │   └── looper.py        # find_loop_points, make_loopable, LoopCandidate
│   ├── cli/                 # Command-line interface
│   ├── core/                # Core audio generation
│   ├── decoders/            # Audio file decoders
│   ├── output/              # Audio output classes
│   └── parsing/             # Sequence file parsing
```

---

## Top-level Functions (`pysbagen.*`)

These convenience functions are importable directly from the `pysbagen` package.

---

### `play()`

Play a `.sbg` file to an audio output device.

```python
pysbagen.play(
    sbg_file: str,
    *,
    rate: int = 44100,
    mix: Optional[str] = None,
    duration_s: Optional[float] = None,
    duration_ms: Optional[int] = None,
    quick: float = 1,
    verbose: bool = False,
) -> None
```

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `sbg_file` | `str` | Path to the `.sbg` sequence file |
| `rate` | `int` | Sample rate in Hz (default: 44100) |
| `mix` | `str \| None` | Path to background audio file (OGG/WAV/MP3) |
| `duration_s` | `float \| None` | Playback duration in seconds |
| `duration_ms` | `int \| None` | Playback duration in milliseconds |
| `quick` | `float` | Speed multiplier (1 = real-time, 100 = 100× faster) |
| `verbose` | `bool` | Print status messages during playback |

Requires `pysbagen[audio]` (sounddevice).

**Example:**

```python
import pysbagen

# Play for 30 minutes with background audio
pysbagen.play("session.sbg", mix="rain.ogg", duration_s=1800)
```

---

### `render()`

Render a `.sbg` file to a WAV file on disk.

```python
pysbagen.render(
    sbg_file: str,
    output_path: str,
    *,
    rate: int = 44100,
    mix: Optional[str] = None,
    duration_s: Optional[float] = None,
    duration_ms: Optional[int] = None,
    quick: float = 1,
    verbose: bool = False,
) -> None
```

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `sbg_file` | `str` | Path to the `.sbg` sequence file |
| `output_path` | `str` | Path to write the output WAV file |
| `rate` | `int` | Sample rate in Hz (default: 44100) |
| `mix` | `str \| None` | Path to background audio file |
| `duration_s` | `float \| None` | Render duration in seconds |
| `duration_ms` | `int \| None` | Render duration in milliseconds |
| `quick` | `float` | Speed multiplier |
| `verbose` | `bool` | Print status messages |

**Example:**

```python
import pysbagen

# Render 1 hour to WAV
pysbagen.render("session.sbg", "output.wav", duration_s=3600)

# Quick render at 100× speed for testing
pysbagen.render("session.sbg", "preview.wav", duration_s=3600, quick=100)
```

---

### `to_array()`

Render a `.sbg` file into a NumPy array. This is what you want for notebooks, analysis, or any further processing.

```python
pysbagen.to_array(
    sbg_file: str,
    *,
    rate: int = 44100,
    mix: Optional[str] = None,
    duration_s: Optional[float] = None,
    duration_ms: Optional[int] = None,
    quick: float = 1,
    verbose: bool = False,
) -> np.ndarray
```

**Returns:** `np.ndarray` of shape `(n_samples, 2)`, dtype `float32`. Values are normalised to the range `[-1.0, 1.0]`.

With `rate=44100` and `duration_s=60`, the returned array has shape `(2646000, 2)`.

**Example:**

```python
import pysbagen
import matplotlib.pyplot as plt

audio = pysbagen.to_array("session.sbg", duration_s=60, quick=100)
print(audio.shape)   # (2646000, 2)
print(audio.dtype)   # float32

# Spectrogram of left channel
plt.specgram(audio[:, 0], Fs=44100, NFFT=4096)
plt.title("Left channel spectrogram")
plt.show()
```

---

### `play_spec()`

Play a raw tone-spec string directly, without a `.sbg` file.

```python
pysbagen.play_spec(
    spec: str,
    *,
    rate: int = 44100,
    mix: Optional[str] = None,
    duration_s: Optional[float] = None,
    duration_ms: Optional[int] = None,
    quick: float = 1,
    verbose: bool = False,
) -> None
```

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `spec` | `str` | Tone spec string (same syntax as `.sbg` tone-set definitions) |

**Example:**

```python
import pysbagen

# Play binaural + pink noise for 30 seconds
pysbagen.play_spec("100+7/60 pink/5", duration_s=30)
```

---

## `Player` Class

The `Player` class gives you a lower-level interface for rendering sessions with explicit configuration.

```python
from pysbagen import Player
```

### Constructor

```python
Player(
    sbg_file: str,
    *,
    rate: int = 44100,
    mix: Optional[str] = None,
    duration_s: Optional[float] = None,
    duration_ms: Optional[int] = None,
    quick: float = 1,
    verbose: bool = False,
)
```

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `sbg_file` | `str` | Path to `.sbg` file |
| `rate` | `int` | Sample rate in Hz |
| `mix` | `str \| None` | Path to background audio file |
| `duration_s` | `float \| None` | Duration in seconds |
| `duration_ms` | `int \| None` | Duration in milliseconds |
| `quick` | `float` | Speed multiplier |
| `verbose` | `bool` | Print status |

**Example:**

```python
from pysbagen import Player

player = Player("session.sbg", mix="rain.ogg", quick=100)
```

---

### `Player.from_string()` — classmethod

Construct a `Player` directly from SBG text content, without a file on disk.

```python
@classmethod
Player.from_string(
    sbg_text: str,
    *,
    rate: int = 44100,
    mix: Optional[str] = None,
    duration_s: Optional[float] = None,
    duration_ms: Optional[int] = None,
    quick: float = 1,
    verbose: bool = False,
) -> Player
```

**Example:**

```python
from pysbagen import Player

player = Player.from_string("""
session: pink/40 100+7/60
0:00 session
30:00 session
""")
player.render("output.wav", duration_s=1800)
```

---

### `Player.render()`

Render the session to a WAV file.

```python
player.render(output_path: str, *, duration_s: Optional[float] = None) -> None
```

**Example:**

```python
player = Player("session.sbg")
player.render("output.wav", duration_s=3600)
```

---

### `Player.to_array()`

Render the session into a NumPy array.

```python
player.to_array(*, duration_s: Optional[float] = None) -> np.ndarray
```

Returns `np.ndarray` of shape `(n_samples, 2)`, dtype `float32`.

**Example:**

```python
player = Player("session.sbg", quick=100)
audio = player.to_array(duration_s=60)
print(audio.shape)   # (2646000, 2)
```

---

### `Player.play()`

Play the session to the audio device.

```python
player.play(*, duration_s: Optional[float] = None) -> None
```

Requires `pysbagen[audio]`.

**Example:**

```python
player = Player("session.sbg", mix="rain.ogg")
player.play(duration_s=1800)
```

---

## `ArrayOutput` Class

A low-level output class that accumulates rendered audio into a NumPy array. It's useful for embedding PySBaGen into custom rendering pipelines.

```python
from pysbagen.output import ArrayOutput
```

### Constructor

```python
ArrayOutput(sample_rate: int = 44100, channels: int = 2)
```

### Methods

```python
output.write(samples: np.ndarray) -> None
```

Append a block of audio samples. `samples` must have shape `(n, channels)`.

```python
output.result() -> np.ndarray
```

Return all accumulated samples as a single array of shape `(total_samples, channels)`, dtype `float32`.

**Example:**

```python
from pysbagen.output import ArrayOutput
from pysbagen import Timeline
from pysbagen.clock import FixedClock

output = ArrayOutput(sample_rate=44100)
# ... set up sequence and timeline ...
timeline.play(output, duration_ms=60000)
audio = output.result()
print(audio.shape)   # (2646000, 2)
```

---

## `analyze_background()`

Analyse a background audio file and return a proposal for balanced amplitude values to use in a `.sbg` file.

```python
pysbagen.analyze_background(
    background_path: str,
    *,
    carriers: Optional[List[float]] = None,
) -> AmplitudeProposal
```

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `background_path` | `str` | Path to background OGG/WAV/MP3 file |
| `carriers` | `list[float] \| None` | Carrier frequencies (Hz) to include in binaural amplitude suggestion |

**Returns:** `AmplitudeProposal`

**Example:**

```python
import pysbagen

proposal = pysbagen.analyze_background("rain.ogg", carriers=[100.0, 200.0])
print(proposal.mix)        # 120.0
print(proposal.pink)       # 6.0
print(proposal.binaural)   # 2.4
print(proposal)
# mix/120.0
# pink/6.0
# binaural/2.4
```

---

## `AmplitudeProposal`

Returned by `analyze_background()`. It holds the proposed amplitude values along with the measurements they're based on.

### Fields

| Field | Type | Description |
|-------|------|-------------|
| `mix` | `float` | Proposed `mix/N` amplitude value |
| `pink` | `float` | Proposed `pink/N` amplitude value |
| `binaural` | `float` | Proposed amplitude for each binaural voice |
| `audio_type` | `AudioType` | Detected audio type of the background |
| `rms_dbfs` | `float` | RMS level of the background in dBFS |
| `peak_dbfs` | `float` | Peak level of the background in dBFS |
| `spectral_centroid_hz` | `float` | Spectral centroid of the background in Hz |
| `explanation` | `str` | Human-readable explanation of the proposal |
| `warnings` | `list[str]` | Any warnings generated during analysis |

### Methods

```python
proposal.sbg_lines() -> list[str]
```

Return a list of strings suitable for pasting into a `.sbg` tone-set definition:

```python
lines = proposal.sbg_lines()
# ['mix/120.0', 'pink/6.0']
```

```python
str(proposal)
```

Return a human-readable summary including measurements and reasoning.

---

## `apply_to_sbg()`

Patch a `.sbg` file by replacing `mix/N`, `pink/N`, and binaural amplitude values with those from an `AmplitudeProposal`.

```python
pysbagen.apply_to_sbg(
    sbg_path: str,
    proposal: AmplitudeProposal,
    output_path: str,
) -> str
```

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `sbg_path` | `str` | Path to the source `.sbg` file |
| `proposal` | `AmplitudeProposal` | Proposal from `analyze_background()` |
| `output_path` | `str` | Path to write the patched `.sbg` file |

**Returns:** The `output_path` string.

**What it patches:**

- `mix/N` — replaces `N` with `proposal.mix`
- `pink/N` — replaces `N` with `proposal.pink`
- `carrier±beat/N` — replaces `N` with `proposal.binaural`
- `spin:.../N` — replaces `N` with `proposal.binaural`

**Example:**

```python
import pysbagen

proposal = pysbagen.analyze_background("rain.ogg", carriers=[100.0])
pysbagen.apply_to_sbg("session.sbg", proposal, "session-adjusted.sbg")
```

---

## `classify_file()` / `classify_audio()`

Classify an audio file or raw audio array and return an `AudioProfile`.

```python
from pysbagen.analysis.audio_type import classify_file, classify_audio
```

```python
classify_file(path: str) -> AudioProfile
```

```python
classify_audio(
    audio: np.ndarray,
    sample_rate: int,
) -> AudioProfile
```

**Example:**

```python
from pysbagen.analysis.audio_type import classify_file

profile = classify_file("background.ogg")
print(profile.audio_type)             # AudioType.NATURE_NOISE
print(profile.rms_dbfs)               # -33.0
print(profile.peak_dbfs)              # -8.1
print(profile.spectral_centroid_hz)   # 420.0
```

---

## `AudioProfile`

Returned by `classify_file()` and `classify_audio()`.

### Fields

| Field | Type | Description |
|-------|------|-------------|
| `audio_type` | `AudioType` | Detected audio type |
| `rms_dbfs` | `float` | RMS level in dBFS |
| `peak_dbfs` | `float` | Peak level in dBFS |
| `spectral_centroid_hz` | `float` | Spectral centroid in Hz |
| `sample_rate` | `int` | Sample rate of the analysed audio |
| `duration_s` | `float` | Duration of the analysed audio in seconds |
| `natural_period_s` | `float \| None` | Detected natural period (e.g. rain drops), if applicable |

---

## `AudioType`

Enum with detected audio type values.

```python
from pysbagen.analysis.audio_type import AudioType
```

| Value | Description |
|-------|-------------|
| `AudioType.NATURE_NOISE` | Natural environmental sounds (rain, wind, river, forest) |
| `AudioType.BROADBAND_NOISE` | Flat or nearly-flat spectrum noise (white noise, fan) |
| `AudioType.MUSIC_RHYTHMIC` | Music with a clear rhythmic pulse |
| `AudioType.MUSIC_TONAL` | Tonal music, drones, sustained harmonic content |
| `AudioType.AMBIENT` | Ambient soundscapes and generative audio |
| `AudioType.UNKNOWN` | Could not be classified with confidence |

---

## `find_loop_points()` / `make_loopable()`

Find optimal loop points in a background audio file, or write a tagged OGG.

```python
from pysbagen.analysis.looper import find_loop_points, make_loopable
```

### `find_loop_points()`

```python
find_loop_points(
    path: str,
    *,
    min_loop_s: float = 20.0,
    max_loop_s: float = 90.0,
    audio_type: Optional[AudioType] = None,
) -> list[LoopCandidate]
```

Returns a list of `LoopCandidate` objects sorted by ascending score (lower score = better loop).

**Example:**

```python
from pysbagen.analysis.looper import find_loop_points

candidates = find_loop_points("background.ogg", min_loop_s=20, max_loop_s=90)
for c in candidates[:3]:
    print(f"start={c.start_s:.1f}s  dur={c.duration_s:.1f}s  score={c.score:.3f}")
    print(f"  tag: SBAGEN_LOOPER={c.tag(fade_s=2.0)}")
```

### `make_loopable()`

```python
make_loopable(
    input_path: str,
    output_path: str,
    *,
    min_loop_s: float = 20.0,
    max_loop_s: float = 90.0,
    fade_s: float = 2.0,
    audio_type: Optional[AudioType] = None,
) -> LoopCandidate
```

Finds the best loop point and writes a new OGG file at `output_path` with the `SBAGEN_LOOPER` tag embedded. Returns the chosen `LoopCandidate`.

**Example:**

```python
from pysbagen.analysis.looper import make_loopable

candidate = make_loopable(
    "background.ogg",
    "background-loop.ogg",
    min_loop_s=20,
    fade_s=2.0,
)
print(f"Loop: start={candidate.start_s:.1f}s  dur={candidate.duration_s:.1f}s")
```

---

## `LoopCandidate`

Represents a candidate loop segment returned by `find_loop_points()`.

### Fields

| Field | Type | Description |
|-------|------|-------------|
| `start_s` | `float` | Start position in seconds from the beginning of the file |
| `duration_s` | `float` | Duration of the loop segment in seconds |
| `score` | `float` | Quality score — lower is better (measures spectral/temporal discontinuity) |
| `end_s` | `float` | `start_s + duration_s` (computed property) |

### Methods

```python
candidate.tag(fade_s: float = 2.0) -> str
```

Return the `SBAGEN_LOOPER` tag value string for this candidate:

```python
c.tag(2.0)
# 'd28.851 s49.200 f2.000'
```

---

## Core Classes

These classes underlie all audio generation. They're available for advanced use cases.

```python
from pysbagen import Voice, VoiceType, Period, FadeMode, Sequence, Timeline
```

### `VoiceType`

```python
class VoiceType(IntEnum):
    OFF = 0
    BINAURAL = 1
    PINK_NOISE = 2
    BELL = 3
    SPIN = 4
    MIX = 5
```

### `Voice`

Describes a single audio channel.

**Factory methods:**

```python
Voice.off() -> Voice
Voice.binaural(carrier: float, beat: float, amp_percent: float) -> Voice
Voice.pink_noise(amp_percent: float) -> Voice
Voice.bell(freq: float, amp_percent: float) -> Voice
Voice.spin(width_us: float, freq: float, amp_percent: float) -> Voice
Voice.mix(amp_percent: float) -> Voice
```

**Key properties:**

```python
voice.typ: VoiceType
voice.amp: float        # Internal amplitude (0–4096)
voice.carr: float       # Carrier frequency in Hz
voice.res: float        # Beat frequency (binaural) or spin frequency
```

**Methods:**

```python
voice.interpolate_to(other: Voice, t: float) -> Voice
voice.to_percent() -> float
voice.copy() -> Voice
```

---

### `FadeMode`

```python
class FadeMode(IntEnum):
    SMOOTH = 0    # Linear interpolation (default)
    HARDBR = 1    # Hard break — instant switch
    CROSS  = 2    # Cross-fade
```

---

### `Period`

A time interval with start/end voices that are interpolated between over time.

```python
Period(
    start_time: int,       # ms from midnight
    end_time: int,         # ms from midnight
    v0: list[Voice],       # Voices at start of period
    v1: list[Voice],       # Voices at end of period
    fade_in: int = FadeMode.SMOOTH,
    fade_out: int = FadeMode.SMOOTH,
    is_slide: bool = False,
)
```

**Methods:**

```python
period.duration_ms() -> int
period.get_voices_at(time_ms: int) -> list[Voice]
```

---

### `Sequence`

A collection of `Period` objects.

```python
Sequence(periods: list[Period] = [])
```

**Methods:**

```python
sequence.add_period(period: Period) -> None
sequence.get_period_at(time_ms: int) -> Optional[Period]
sequence.validate() -> bool
```

---

### `Timeline`

Manages playback state and drives audio generation.

```python
Timeline(
    sequence: Sequence,
    clock: Clock,
    mix_input: Optional[AudioDecoder] = None,
)
```

**Methods:**

```python
timeline.generate_chunk(num_samples: int, sample_rate: int) -> np.ndarray
    # Returns shape (num_samples, 2), dtype int16

timeline.play(
    output: AudioOutput,
    duration_ms: Optional[int] = None,
    chunk_size: int = 1024,
) -> None
```

**Example:**

```python
from pysbagen import Sequence, Timeline, Voice, Period
from pysbagen.clock import FixedClock
from pysbagen.output import WavOutput

voice = Voice.binaural(carrier=100, beat=7, amp_percent=60)
period = Period(start_time=0, end_time=3600000, v0=[voice], v1=[voice])
sequence = Sequence(periods=[period])
clock = FixedClock(0)
timeline = Timeline(sequence, clock)

output = WavOutput("session.wav", 44100)
timeline.play(output, duration_ms=3600000)
```
