# Python API Reference

Everything you can do from Python. This page covers the full API — from high-level convenience functions down to the core classes

---

## Quick Overview

```
pysbagen/
├── __init__.py          # play(), render(), to_array(), play_spec()
├── player.py           # Player class
├── spatial/
│   ├── config.py           # SoundscapeConfig
│   ├── hrtf.py             # HRTFDatabase
│   └── decoder.py          # SpatialDecoder
└── analysis/
    ├── audio_type.py       # classify_file(), AudioProfile
    ├── background.py       # analyze_background(), apply_to_sbg(), patch_sbg_content()
    ├── psychoacoustic.py   # PsychoacousticOptimizer
    └── looper.py           # find_loop_points(), make_loopable()
```

---

## Top-level Functions

The easy entry points. Import these directly from `pysbagen`:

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
    soundscape: Optional[SoundscapeConfig] = None,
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
| `soundscape` | `SoundscapeConfig \| None` | 3D spatialization for the background audio (see [SoundscapeConfig](#soundscapeconfig)) |
| `verbose` | `bool` | Print status messages during playback |

Requires `pysbagen[audio]` (sounddevice).

**Example:**

```python
import pysbagen
from pysbagen import SoundscapeConfig

# Play for 30 minutes with background audio
pysbagen.play("session.sbg", mix="rain.ogg", duration_s=1800)

# Background rain from the right, 2 metres away
sc = SoundscapeConfig(azimuth=90, elevation=0, distance=2.0)
pysbagen.play("session.sbg", mix="rain.ogg", soundscape=sc, duration_s=1800)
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
    soundscape: Optional[SoundscapeConfig] = None,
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
| `soundscape` | `SoundscapeConfig \| None` | 3D spatialization for the background audio |
| `verbose` | `bool` | Print status messages |

**Example:**

```python
import pysbagen
from pysbagen import SoundscapeConfig

# Render 1 hour to WAV
pysbagen.render("session.sbg", "output.wav", duration_s=3600)

# Quick render at 100× speed for testing
pysbagen.render("session.sbg", "preview.wav", duration_s=3600, quick=100)

# Render with background from above, slowly descending to horizon
sc = SoundscapeConfig(trajectory=[
    (0,    0, 60, 2.0),   # start: overhead
    (3600, 0,  0, 2.0),   # end:   horizon (1 hour)
])
pysbagen.render("session.sbg", "immersive.wav", mix="rain.ogg", soundscape=sc, duration_s=3600)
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
    soundscape: Optional[SoundscapeConfig] = None,
    verbose: bool = False,
) -> np.ndarray
```

**Returns:** `np.ndarray` of shape `(n_samples, 2)`, dtype `float32`. Values are normalised to the range `[-1.0, 1.0]`.

With `rate=44100` and `duration_s=60`, the returned array has shape `(2646000, 2)`.

**Example:**

```python
import pysbagen
import matplotlib.pyplot as plt
from pysbagen import SoundscapeConfig

audio = pysbagen.to_array("session.sbg", duration_s=60, quick=100)
print(audio.shape)   # (2646000, 2)
print(audio.dtype)   # float32

# Spectrogram of left channel
plt.specgram(audio[:, 0], Fs=44100, NFFT=4096)
plt.title("Left channel spectrogram")
plt.show()

# With orbiting background
sc = SoundscapeConfig(trajectory=[
    (0,   0,   0, 2.0),
    (15,  90,  0, 2.0),
    (30,  180, 0, 2.0),
    (45,  270, 0, 2.0),
    (60,  0,   0, 2.0),
])
audio_spatial = pysbagen.to_array("session.sbg", mix="rain.ogg", soundscape=sc, duration_s=60, quick=100)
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
    quick: float = 1,
    soundscape: Optional[SoundscapeConfig] = None,
)
```

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `sbg_file` | `str` | Path to `.sbg` file |
| `rate` | `int` | Sample rate in Hz |
| `mix` | `str \| None` | Path to background audio file |
| `quick` | `float` | Speed multiplier |
| `soundscape` | `SoundscapeConfig \| None` | 3D spatialization for the background audio. `None` (default) leaves the existing pipeline unchanged — no overhead. |

**Example:**

```python
from pysbagen import Player, SoundscapeConfig

player = Player("session.sbg", mix="rain.ogg", quick=100)

# With fixed spatial position
sc = SoundscapeConfig(azimuth=270, elevation=0, distance=2.0)  # rain from the left
player = Player("session.sbg", mix="rain.ogg", soundscape=sc)
player.render("output.wav", duration_s=3600)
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

### `Player.from_sequence()` — classmethod

Construct a `Player` directly from an existing `Sequence` object.

```python
@classmethod
Player.from_sequence(
    sequence: Sequence,
    *,
    rate: int = 44100,
    mix: Optional[str] = None,
    quick: Optional[float] = None,
) -> Player
```

**Example:**

```python
from pysbagen import Player, Sequence
from pysbagen.core.period import Period
from pysbagen.core.voice_spec import Voice

sequence = Sequence(
    periods=[
        Period(start_time=0, end_time=60000, v0=[Voice.off()], v1=[Voice.off()]),
    ],
)
player = Player.from_sequence(sequence)
player.render("output.wav", duration_s=60)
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

---

## `SoundscapeConfig`

Configures HRTF-based 3D spatialization for the background audio (`mix`). The binaural beats are never affected — only the background file is processed.

```python
from pysbagen import SoundscapeConfig
```

Implemented in `pysbagen/spatial/config.py`. Requires `pip install pysbagen[audio]` (`sofar`, `scipy`). On first use the MIT KEMAR HRTF dataset (~10 MB) is downloaded to `~/.cache/pysbagen/hrtf/kemar.sofa`.

### Constructor

```python
SoundscapeConfig(
    azimuth: float = 0.0,
    elevation: float = 0.0,
    distance: float = 1.0,
    trajectory: list[tuple[float, float, float, float]] | None = None,
    hrtf: str = "kemar",
)
```

**Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `azimuth` | `float` | `0.0` | Horizontal angle in degrees. 0=front, 90=right, 180=back, 270=left. Must be in `[0, 360)`. |
| `elevation` | `float` | `0.0` | Vertical angle in degrees. 0=horizon, 90=directly above, −90=below. Must be in `[−90, 90]`. |
| `distance` | `float` | `1.0` | Source distance in metres. Gain scales as 1/r. Must be > 0. |
| `trajectory` | `list[tuple] \| None` | `None` | Animated path: list of `(time_s, azimuth, elevation, distance)` waypoints. When set, overrides `azimuth`, `elevation`, `distance`. Minimum 2 waypoints; sorted by time automatically. |
| `hrtf` | `str` | `"kemar"` | HRTF dataset. Only `"kemar"` (MIT KEMAR) is supported. |

`SoundscapeConfig` validates all parameters at construction time and raises `ValueError` for out-of-range values.

### Coordinate system

```
               elevation +90° (above)
                      |
                      |
    270° (left) ------+------ 90° (right)   ← azimuth
                      |
                      |
               elevation -90° (below)

azimuth 0° = directly in front of the listener
distance in metres; gain = 1 / max(distance, 0.1)
```

---

### Fixed position profiles

These are ready-to-use starting points. Adjust to taste.

#### Reference (flat stereo)

No perceptible spatial processing. Equivalent to not using soundscaping at all:

```python
sc = SoundscapeConfig(azimuth=0, elevation=0, distance=1.0)
```

---

#### Right of field

Background comes from 90° right, 1.5 m away. Wide and natural; the binaural beats remain centred:

```python
sc = SoundscapeConfig(azimuth=90, elevation=0, distance=1.5)
```

---

#### Dome — precipitation from above

Background elevated at 60°, 2 m away. Rain or waterfall feels like it's falling from overhead — immersive without being disorienting:

```python
sc = SoundscapeConfig(azimuth=0, elevation=60, distance=2.0)
```

---

#### Distant behind

Background at 180° and 4 m away, slightly below horizon (−5°). The sound recedes behind you — very open, expansive. Works well for forest or ocean ambient:

```python
sc = SoundscapeConfig(azimuth=180, elevation=-5, distance=4.0)
```

---

#### Intimate overhead — cocoon / sleep

Background very close (0.8 m) and high (80°). The sound envelops the top of your head — tight, womb-like. Suited for sleep induction or deep delta sessions:

```python
sc = SoundscapeConfig(azimuth=0, elevation=80, distance=0.8)
```

---

### Trajectory profiles

Each waypoint is `(time_s, azimuth, elevation, distance)`. Position is linearly interpolated between adjacent waypoints.

#### Slow orbit

Background completes a full 360° revolution over 10 minutes. Very meditative; the movement is slow enough to be subliminal on shorter loops:

```python
sc = SoundscapeConfig(trajectory=[
    (0,   0,   0, 2.0),   # front
    (150, 90,  0, 2.0),   # right
    (300, 180, 0, 2.0),   # behind
    (450, 270, 0, 2.0),   # left
    (600, 0,   0, 2.0),   # front again
])
```

---

#### Pendulum

Background swings between left and right every 4 minutes. Hypnotic, rhythmic:

```python
sc = SoundscapeConfig(trajectory=[
    (0,   270, 0, 2.0),   # start: left
    (120, 0,   0, 2.0),   # centre
    (240, 90,  0, 2.0),   # right
    (360, 0,   0, 2.0),   # centre
    (480, 270, 0, 2.0),   # left again
])
```

---

#### Receding into the distance

Background starts close (1 m) and slowly drifts to 6 m over 5 minutes. Creates a sense of the world fading away — ideal for sleep transitions or the final phase of a drop:

```python
sc = SoundscapeConfig(trajectory=[
    (0,   0, 0, 1.0),
    (300, 0, 0, 6.0),
])
```

---

#### Descending from above

Background starts overhead (60°) and settles to the horizon (0°) over 10 minutes. Pairs well with sessions that begin with an expansive opening and then deepen:

```python
sc = SoundscapeConfig(trajectory=[
    (0,   0, 60, 2.0),   # overhead
    (600, 0,  0, 2.0),   # horizon
])
```

---

#### Wandering

Organic, irregular path through the sound field. Mimics being in a natural environment where no direction is privileged:

```python
sc = SoundscapeConfig(trajectory=[
    (0,   0,   0,   2.0),
    (90,  45,  20,  1.5),
    (180, 180, 10,  3.0),
    (270, 270, -10, 2.0),
    (360, 0,   0,   2.0),
])
```

---

### Full Python examples

```python
import pysbagen
from pysbagen import SoundscapeConfig, Player

# --- Fixed position ---
sc = SoundscapeConfig(azimuth=90, elevation=15, distance=2.0)
pysbagen.render("session.sbg", "right.wav", mix="rain.ogg", soundscape=sc, duration_s=3600)

# --- Trajectory ---
sc = SoundscapeConfig(trajectory=[
    (0,    0,   0, 2.0),
    (1800, 180, 0, 2.0),
    (3600, 0,   0, 2.0),
])
pysbagen.render("session.sbg", "sweep.wav", mix="rain.ogg", soundscape=sc, duration_s=3600)

# --- Via Player ---
player = Player("session.sbg", mix="rain.ogg", soundscape=SoundscapeConfig(azimuth=270))
player.render("left.wav", duration_s=1800)

# --- Inspect the audio ---
audio = pysbagen.to_array(
    "session.sbg",
    mix="rain.ogg",
    soundscape=SoundscapeConfig(azimuth=90),
    duration_s=10,
    quick=100,
)
print(audio.shape)  # (441000, 2)
```

---

## `analyze_background()`

Analyse a background audio file and return a proposal for balanced amplitude values to use in a `.sbg` file.

```python
pysbagen.analyze_background(
    path: str,
    carriers: Optional[List[float]] = None,
    target_rms_dbfs: float = -12.0,
    max_duration_s: float = 120.0,
    binaural_margin_db: float = 12.0,
    binaural_ceiling_db: float = 20.0,
    optimizer: Optional[PsychoacousticOptimizer] = None,
) -> AmplitudeProposal
```

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `path` | `str` | Path to background OGG/WAV/MP3 file |
| `carriers` | `list[float] \| None` | Carrier frequencies (Hz) to include in binaural amplitude suggestion |
| `target_rms_dbfs` | `float` | Target RMS for the mix in the final output (default: -12.0) |
| `max_duration_s` | `float` | Only analyse the first N seconds (default: 120) |
| `binaural_margin_db` | `float` | dB above noise floor for binaural audibility (default: 12.0) |
| `binaural_ceiling_db` | `float` | Maximum dB below the mix for binaural voices (default: 20.0). Lower values allow louder binaurals (closer to the mix); higher values keep them quieter (farther below the mix). |
| `optimizer` | `PsychoacousticOptimizer \| None` | Optional psychoacoustic weighting. When provided, each carrier's binaural amplitude is multiplied by `optimizer.weight(carrier_hz)`, subject to `binaural_ceiling_db`. |

`binaural_margin_db` and `binaural_ceiling_db` define the perceptual window for binaural amplitude. The margin is the floor — below it, the tone is masked and entrainment fails. The ceiling is the upper bound — a lower `binaural_ceiling_db` value allows the binaural to be closer to the mix level (louder); a higher value keeps it farther below (quieter). If the background noise at a carrier band is so dense that even the minimum audible binaural exceeds the ceiling, a warning is emitted and the ceiling value is used anyway. The optimizer applies its weight within this window; it cannot push a carrier above the ceiling.

**Returns:** `AmplitudeProposal`

**Basic example:**

```python
import pysbagen

proposal = pysbagen.analyze_background("rain.ogg", carriers=[100.0, 200.0])
print(proposal.mix)        # 120.0
print(proposal.pink)       # 6.0
print(proposal.binaural)   # 2.4
```

**With a psychoacoustic optimizer:**

```python
import pysbagen
from pysbagen.analysis.psychoacoustic import PsychoacousticOptimizer

opt = PsychoacousticOptimizer(profile="healing", gear="airpods")
proposal = pysbagen.analyze_background(
    "rain.ogg",
    carriers=[100.0, 200.0],
    optimizer=opt,
)
print(proposal.binaural)              # 4.1  (representative max)
print(proposal.binaural_per_carrier)  # {100.0: 4.1, 200.0: 1.8}

# Each binaural voice gets its own carrier-specific amplitude
pysbagen.apply_to_sbg("session.sbg", proposal, "session-adjusted.sbg")
```

---

## `AmplitudeProposal`

Returned by `analyze_background()`. It holds the proposed amplitude values along with the measurements they're based on.

### Fields

| Field | Type | Description |
|-------|------|-------------|
| `mix` | `float` | Proposed `mix/N` amplitude value |
| `pink` | `float` | Proposed `pink/N` amplitude value |
| `binaural` | `float` | Representative binaural amplitude (the maximum of `binaural_per_carrier` when non-empty, otherwise the scalar fallback) |
| `audio_type` | `AudioType` | Detected audio type of the background |
| `rms_dbfs` | `float` | RMS level of the background in dBFS |
| `peak_dbfs` | `float` | Peak level of the background in dBFS |
| `spectral_centroid_hz` | `float` | Spectral centroid of the background in Hz |
| `explanation` | `str` | Human-readable explanation of the proposal |
| `warnings` | `list[str]` | Any warnings generated during analysis |
| `binaural_per_carrier` | `dict[float, float]` | Per-carrier binaural amplitude `{carrier_hz: amp}`. Empty when no carriers were specified or no optimizer was used. When non-empty, `apply_to_sbg()` uses these values instead of the scalar `binaural`. |

`binaural` is always the representative scalar (the maximum of `binaural_per_carrier` when the dict is non-empty), kept for backward-compatible display and for files where not every binaural voice corresponds to a carrier in the analysis.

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

## `PsychoacousticOptimizer`

```python
from pysbagen.analysis.psychoacoustic import PsychoacousticOptimizer
```

The optimizer applies two independent weighting curves to a carrier frequency. S(f) encodes intent: a `healing` profile peaks at 60, 120, and 240 Hz because those intervals map to Pythagorean harmonic ratios, so a 200 Hz carrier gets less emphasis than a 100 Hz one. T(f) corrects for the known frequency response of your listening hardware — AirPods boost the sub-lows and dip around 3 kHz, so the optimizer does the opposite.

The combined weight is `S(f) * T(f)`, clamped to `[0.1, 3.0]`.

### Constructor

```python
PsychoacousticOptimizer(profile: str = "deep", gear: str = "hifi")
```

| Parameter | Type | Description |
|-----------|------|-------------|
| `profile` | `str` | Intent-based psychoacoustic profile |
| `gear` | `str` | Listening hardware for frequency-response correction |

### Constants

```python
PsychoacousticOptimizer.PROFILES  # frozenset of valid profile names
PsychoacousticOptimizer.GEAR      # frozenset of valid gear names
```

**Profiles:**

| Profile | Intent | S(f) shape |
|---------|--------|------------|
| `astral` | Dissociative / OBE | Dual peak: 50 Hz (body) + 320 Hz (clarity) |
| `healing` | Pythagorean harmonic resonance | Peaks at 60 / 120 / 240 Hz |
| `gamma_sync` | Cognitive focus (gamma band) | Log-Gaussian center 440 Hz, low-cut < 100 Hz |
| `schumann` | Earth resonance harmonics | Peaks at 73.8 / 147.6 / 221.4 Hz |
| `focus` | Sustained attention | Log-Gaussian center 450 Hz, wide sigma |
| `deep` | Theta / delta meditation | Exponential decay: strong below 100 Hz |

**Gear:**

| Gear | Correction |
|------|-----------|
| `hifi` | No correction (flat reference) |
| `studio` | Slight warm shelf below 100 Hz |
| `open_back` | Same as studio |
| `airpods` | Sub-low boost + dip at 2.5–3.8 kHz presence peak |
| `earbuds` | Same as airpods |
| `cheap` | Strong bass boost + progressive high-frequency lift |

### Methods

```python
opt.weight(f_carrier: float) -> float
```

Combined weight `S(f) * T(f)`, clamped to `[0.1, 3.0]`.

```python
opt.s_factor(f: float) -> float   # intent weight only
opt.t_factor(f: float) -> float   # hardware correction only
```

### Example

```python
from pysbagen.analysis.psychoacoustic import PsychoacousticOptimizer
import pysbagen

opt = PsychoacousticOptimizer(profile="healing", gear="airpods")
print(opt.weight(100.0))   # ~2.1  (strong healing peak near 120 Hz + AirPods sub-low boost)
print(opt.weight(200.0))   # ~0.8  (weaker healing weight + normal AirPods response)

proposal = pysbagen.analyze_background("rain.ogg", carriers=[100.0, 200.0], optimizer=opt)
print(proposal.binaural_per_carrier)  # {100.0: 4.1, 200.0: 1.8}
```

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
- `carrier±beat/N` — replaces `N` with the carrier-specific amplitude from `proposal.binaural_per_carrier`, or `proposal.binaural` as fallback
- `spin:.../N` — replaces `N` with the closest carrier amplitude from `proposal.binaural_per_carrier`, or `proposal.binaural` as fallback

Per-carrier amplitudes are applied automatically when the proposal contains them — no change to the call signature is needed:

```python
import pysbagen
from pysbagen.analysis.psychoacoustic import PsychoacousticOptimizer

# With optimizer: each voice gets its carrier-specific amplitude
opt = PsychoacousticOptimizer(profile="healing", gear="airpods")
proposal = pysbagen.analyze_background("rain.ogg", carriers=[100.0, 200.0], optimizer=opt)
pysbagen.apply_to_sbg("session.sbg", proposal, "session-adjusted.sbg")
# 100+10/N → 100+10/4.1
# 200+4/N  → 200+4/1.8

# Without optimizer: all voices get the same scalar amplitude (existing behaviour)
proposal = pysbagen.analyze_background("rain.ogg", carriers=[100.0, 200.0])
pysbagen.apply_to_sbg("session.sbg", proposal, "session-adjusted.sbg")
# 100+10/N → 100+10/2.4
# 200+4/N  → 200+4/2.4
```

---

## `patch_sbg_content()`

Apply an `AmplitudeProposal` to `.sbg` text content and return the patched string. Like `apply_to_sbg()` but operates entirely in memory — no file I/O.

```python
pysbagen.patch_sbg_content(
    text: str,
    proposal: AmplitudeProposal,
) -> str
```

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `text` | `str` | Raw `.sbg` file content as a string |
| `proposal` | `AmplitudeProposal` | Proposal from `analyze_background()` |

**Returns:** Patched `.sbg` content as a string.

Applies the same per-carrier logic as `apply_to_sbg()`: when `proposal.binaural_per_carrier` is non-empty, each binaural voice gets its carrier-specific amplitude.

**Example:**

```python
import pysbagen

content = open("session.sbg").read()
proposal = pysbagen.analyze_background("rain.ogg", carriers=[100.0, 200.0])
patched = pysbagen.patch_sbg_content(content, proposal)
# use patched directly — write it, pass it to SBGParser, or inspect it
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
