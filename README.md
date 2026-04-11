# PySBaGen

A Python port of [SBaGen](http://uazu.net/sbagen/) — the Sequenced Binaural Beat Generator. PySBaGen generates binaural beats, pink noise, and mixed audio sessions from `.sbg` sequence files or Python code. It's fully compatible with the original C program's algorithms and file format.

---

## Table of Contents

- [Features](#features)
- [Installation](#installation)
- [Quick Start — CLI](#quick-start--cli)
- [Quick Start — Python API](#quick-start--python-api)
- [SBG File Format](#sbg-file-format)
- [CLI Reference](#cli-reference)
- [Predefined Sequences](#predefined-sequences)
- [Audio Analysis Tools](#audio-analysis-tools--python-api)
- [Make-Loopable Tool](#make-loopable-tool)
- [Technical Notes](#technical-notes)

---

## Features

- **Binaural beat generation** — exact port of the C algorithm; carrier + beat frequencies, full amplitude control
- **Pink noise** — exact port of C's `noise2()`, 9-band algorithm with interpolation, spectral slope ~-3 dB/oct, int32 wrap-around for bit-perfect reproduction
- **Bell, SPIN, MIX voices** — all original voice types supported
- **Predefined sequences** — brainwave presets (delta through gamma), drop, and slide sequences
- **Background audio mixing** — mix OGG/WAV/MP3 files into your session at a configurable amplitude
- **OGG looper** — seamless background loops via `SBAGEN_LOOPER` tag embedded in OGG comments
- **24-hour programmed sequences** — schedule tone transitions across a full day using absolute or relative time specs
- **Python API** — `Player`, `play()`, `render()`, `to_array()`, `play_spec()` for notebook and script use
- **Audio analysis** — `classify_file()`, `analyze_background()`, `apply_to_sbg()` for automatic amplitude balancing
- **Auto loop-point detection** — `make_loopable()` / `make-loopable` CLI finds optimal loop points in background audio

---

## Installation

```bash
git clone https://github.com/fcowied/pysbagen.git
cd pysbagen

# Base install — generation, rendering, CLI
pip install .

# Full install — adds soundfile, scipy, sounddevice, librosa
pip install ".[audio]"
```

You'll need the `[audio]` extra for:

- Playing audio to a device (`play()`, `-S` flag without `-W`)
- Reading OGG/MP3 background files (`-m`)
- Audio analysis tools (`analyze-bg`, `make-loopable`)

---

## Quick Start — CLI

```bash
# Immediate mode: play a tone spec without a .sbg file
pysbagen -i "100+7/60 pink/5"

# Play a built-in preset for 30 minutes
pysbagen -p alpha -L 0:30

# Render a session to WAV (1 hour)
pysbagen -S -W -L 1:00:00 -o session.wav my-session.sbg

# Mix with background audio
pysbagen -S -m rain.ogg -W -L 0:30 -o meditation.wav my-session.sbg

# Quick preview at 100x speed (1 hour compressed to ~36 seconds)
pysbagen -S -q 100 -W -L 1:00:00 -o test.wav my-session.sbg
```

---

## Quick Start — Python API

```python
import pysbagen

# Render .sbg to WAV
pysbagen.render("session.sbg", "output.wav", duration_s=3600, quick=1)

# Render to numpy array (e.g. for Jupyter notebooks)
audio = pysbagen.to_array("session.sbg", duration_s=60, quick=100)
# audio.shape == (2646000, 2), dtype float32

# Play to audio device
pysbagen.play("session.sbg", mix="rain.ogg")

# No .sbg file needed — inline spec
pysbagen.play_spec("100+7/60 pink/5", duration_s=30)

# Player class for fine-grained control
player = pysbagen.Player("session.sbg", mix="rain.ogg", quick=100)
audio = player.to_array(duration_s=60)

# Build a session from a multi-line string
player = pysbagen.Player.from_string("""
test: pink/40 100+7/60
0:00 test
30:00 test
""")
player.render("output.wav", duration_s=1800)
```

---

## SBG File Format

SBaGen sequence files are plain-text files with the `.sbg` extension. They have three kinds of lines: comments, tone-set definitions, and time-sequence lines.

### 1. Comments

```
# This is a comment — ignored entirely
## This is a sequence comment — may be displayed to the user
```

Lines starting with `#` are ignored. Lines starting with `##` are user-visible comments (displayed in some contexts).

### 2. Command-line Options in Sequence Files

You can embed command-line options directly in a `.sbg` file. That way, running `pysbagen file.sbg` picks them up automatically:

```
-S              # required to enable audio output in sequence mode
-E              # end playback when sequence ends
-Q              # quiet mode
-L 1:00:00      # limit playback to 1 hour
-T 08:00        # override start time to 08:00
-m rain.ogg     # mix in background audio
```

Put these at the top of the file, before any tone-set definitions or time-sequence lines.

### 3. Tone-Set Definition Lines

A tone-set assigns a name to one or more simultaneous voices:

```
name: <tone-spec> [<tone-spec> ...]
```

**Tone spec types:**

| Spec | Description |
|------|-------------|
| `-` | Silence (off) |
| `pink/amp` | Pink noise at amplitude `amp` |
| `mix/amp` | Background audio mix at amplitude `amp` |
| `carrier±beat/amp` | Binaural beat: carrier Hz ± beat/2 Hz per channel |
| `carrier/amp` | Binaural tone at carrier Hz (no beat) |
| `bell+freq/amp` | Bell tone — short attack, long decay |
| `spin:width+freq/amp` | Spinning tone — stereo rotation at `freq` Hz, `width` controls spread |

**Amplitude rules:**

- Amplitudes are integers 0–100 (percentage of full scale)
- The total amplitude across all tone specs in a set shouldn't exceed 100
- Up to 16 simultaneous channels are supported

**Examples:**

```
# Simple binaural beat at 100 Hz carrier, 7 Hz beat, 60% amplitude
alpha: 100+7/60

# Binaural + pink noise
alpha_with_noise: 100+7/40 pink/20

# Multiple binaurals + pink
complex: 100+7/30 200+4/20 pink/15

# Silence
off: -

# Background mix + binaural
session: mix/80 100+7/20
```

### 4. Time-Sequence Lines

Time-sequence lines schedule tone-set transitions:

```
<time-spec> [fade-mode] <tone-set-name> [->]
```

**Time spec formats:**

| Format | Description |
|--------|-------------|
| `hh:mm` | Absolute time of day |
| `hh:mm:ss` | Absolute time of day (with seconds) |
| `NOW` | Current time when playback starts |
| `NOW+hh:mm` | Current time plus offset |
| `+hh:mm` | Relative offset from previous event |
| `+hh:mm:ss` | Relative offset with seconds |

**Fade modes** (placed between time spec and tone-set name):

| Mode | Description |
|------|-------------|
| `--` | Smooth fade (default) — linear interpolation between the two tone-sets |
| `<>` | Hard break — instant switch at the specified time |
| `==` | Cross/slide — cross-fade from the previous tone-set |

**The `->` continuation marker:**

Appending `->` to a line means the previous tone-set slides over the full period leading up to this time, reaching the new tone-set only at the stated time:

```
0:00 alpha
1:00 -> theta
```

This slides from `alpha` to `theta` over the full 60-minute period.

**Examples:**

```
# Simple two-step session
0:00 alpha
0:30 off

# With relative times
0:00 relax
+0:15 deep
+0:30 off

# With fade modes
0:00 <> bells       # hard cut to bells
0:01 -- alpha       # smooth fade to alpha
0:30 == theta       # cross-fade to theta

# Absolute times (scheduled session)
08:00 wake
08:10 alert
22:00 sleep
```

### 5. Block Definitions

You can define a named block of time-sequence lines for reuse:

```
block-name: {
    0:00 alpha
    +0:15 theta
    +0:30 off
}
```

Then invoke it from a time-sequence line:

```
0:00 block-name
```

Blocks expand in-place at the time they're invoked and can contain any valid time-sequence lines.

### 6. Multiple Sequence Files

You can pass more than one `.sbg` file on the command line — they're merged into a single sequence:

```bash
pysbagen -S tone-sets.sbg my-session.sbg
```

This is handy for keeping shared tone-set and block definitions in a separate file and reusing them across multiple sessions. Just note that two fully independent sessions stacked together generally won't work as expected unless they were designed to complement each other.

### 7. Full Working Example

```
## My Meditation Session
-S
-L 1:00:00

# Tone sets
bells:   100+7/5
relax:   100+10/40 pink/20
alpha:   100+10/40 pink/15
theta:   100+6/40  pink/15
deep:    100+4/40  pink/15
out:     -

# Session timeline
NOW        <> bells
NOW+0:00   -- relax
NOW+0:10   -- alpha
NOW+0:20   -- theta
NOW+0:40   -- deep
NOW+0:55   -- alpha
NOW+1:00   <> out
```

---

## CLI Reference

### Usage

```
pysbagen [options] [sequence_file]
```

### Options

| Flag | Description |
|------|-------------|
| `-Q` | Quiet mode — suppress informational output |
| `-S` | Enable audio output / start from sequence beginning (required in most modes) |
| `-E` | End playback when the sequence ends (not at a fixed `-L` limit) |
| `-T hh:mm` | Override the start time (default: current clock time) |
| `-L mm:ss` or `-L hh:mm:ss` | Limit playback to specified duration |
| `-r RATE` | Sample rate in Hz (default: 44100) |
| `-o FILE` | Write output to `FILE` instead of stdout |
| `-O` | Output raw audio to stdout (for piping) |
| `-W` | Write WAV header — enables WAV file output (use with `-o` or `-O`) |
| `-m FILE` | Mix background audio from `FILE` (OGG/WAV/MP3) |
| `-q MULT` | Quick mode — run at `MULT`× normal speed (useful for testing) |
| `-D` | Debug/display mode — print sequence information without playing |
| `-i SPECS` | Immediate mode — play the given tone spec string without a `.sbg` file |
| `-p SEQUENCE` | Play a predefined sequence by name |

### Subcommands

#### `make-loopable`

Finds optimal loop points in a background audio file and writes a new OGG with the `SBAGEN_LOOPER` tag embedded.

```
pysbagen make-loopable <input> [options]
```

| Option | Description |
|--------|-------------|
| `--min-loop S` | Minimum loop duration in seconds (default: 20) |
| `--max-loop S` | Maximum loop duration in seconds (default: 90) |
| `--fade S` | Cross-fade duration at loop point in seconds (default: 2.0) |
| `--type TYPE` | Override detected audio type (see types below) |
| `-o OUTPUT` | Output file path (default: `<input>-loop.ogg`) |
| `--preview` | Print top candidates and tag but do not write output file |

Audio types: `nature_noise`, `broadband_noise`, `music_rhythmic`, `music_tonal`, `ambient`

Example output:

```
Analysing background.ogg (577s, 48000Hz)...
Type detected: nature_noise (natural period ~4.2s)

Top 3 candidates:
  1. start=28.9s  duration=49.2s  score=0.051 ← RECOMMENDED
  2. start=57.7s  duration=83.7s  score=0.065
  3. start=28.9s  duration=83.4s  score=0.066

Tag: SBAGEN_LOOPER=d28.851 s49.200 f2.000
Exporting background-loop.ogg...
```

#### `analyze-bg`

Analyses a background audio file and proposes amplitude levels for use in a `.sbg` file.

```
pysbagen analyze-bg <background> [options]
```

| Option | Description |
|--------|-------------|
| `--carriers HZ,...` | Comma-separated carrier frequencies to include in proposal (e.g. `100,200`) |
| `--sbg FILE` | Reference `.sbg` file to patch |
| `--apply` | Apply the proposal to the `.sbg` file in place |
| `-o OUTPUT` | Output path for patched `.sbg` file |

Example output:

```
Background: rain.ogg
  Type:    nature_noise
  RMS:     -28.4 dBFS
  Peak:    -8.1 dBFS
  Centroid:320 Hz

Proposed amplitudes:
  mix/120.0
  pink/6.0
  binaural/2.4   (apply to each binaural voice, e.g. 100+4/2.4)

Background: nature_noise  RMS=-28.4 dBFS  centroid=320 Hz
  mix/120.0: background at -12.0 dBFS target
  pink/6.0: spectral complement (-26 dB below mix)
  binaural/2.4: entrainment (-34 dB below mix)
```

#### `apply-bg-levels`

Patches an existing `.sbg` file with amplitude levels derived from a background audio file.

```
pysbagen apply-bg-levels <background> <sbg-file> [options]
```

| Option | Description |
|--------|-------------|
| `-o OUTPUT` | Output path (default: overwrites input `.sbg`) |
| `--carriers HZ,...` | Carrier frequencies to use for binaural amplitude estimation |

---

## Predefined Sequences (`-p`)

### Brainwave Presets

| Name | Carrier (Hz) | Beat (Hz) | State |
|------|-------------|-----------|-------|
| `delta` | 100 | 2 | Deep sleep |
| `theta` | 100 | 6 | Drowsy / meditation |
| `alpha` | 100 | 10 | Relaxed / eyes closed |
| `salpha` | 100 | 8 | Slow alpha |
| `beta` | 100 | 20 | Alert / focused |
| `sbeta` | 100 | 15 | Slow beta |
| `gamma` | 100 | 40 | High focus |
| `epsilon` | 100 | 0.5 | Very deep |
| `lambda` | 100 | 100 | Very high |
| `midline` | 100 | 12 | Midline |

### Drop Sequence

The `drop` preset gradually reduces the beat frequency over time to guide you into a deeper state.

```
pysbagen -p drop LLx[m][s][+][^][/amp]
```

**Drop depth letters (LL):**

| Letter | Target frequency (Hz) |
|--------|----------------------|
| `a` | 20 |
| `b` | 15 |
| `c` | 12 |
| `d` | 10 |
| `e` | 8 |
| `f` | 6 |
| `g` | 5 |
| `h` | 4 |
| `i` | 3 |
| `j` | 2 |
| `k` | 1 |
| `l` | 0.5 |

**Modifiers:**

| Modifier | Description |
|----------|-------------|
| `m` | Add pink noise mix |
| `s` | Add slow shimmer |
| `+` | Start from current time (`NOW`) rather than a fixed clock time |
| `^` | Add wakeup sequence at end |
| `/amp` | Override amplitude (default: 60) |

**Custom timing with `t<drop>,<hold>,<wake>` format:**

```bash
pysbagen -p drop t30,60,5 ef
```

This sets the drop phase to 30 minutes, hold phase to 60 minutes, and wakeup to 5 minutes.

**Examples:**

```bash
# Drop to theta (f = 6 Hz), with noise, starting now, with wakeup
pysbagen -p drop efm+^ -L 0:45

# Drop to delta (j = 2 Hz), slide mode, continuous (no hold/wake)
pysbagen -p drop djs+ -L 8:00:00 -W -o sleep.wav
```

### Slide Sequence

Sweeps from one beat frequency to another smoothly:

```
pysbagen -p slide [t<duration_min>] carrier±beat/amp
```

Example:

```bash
pysbagen -p slide t20 100+10/60
```

---

## Audio Analysis Tools — Python API

### Classify a Background File

```python
from pysbagen.analysis.audio_type import classify_file

profile = classify_file("background.ogg")
print(profile.audio_type)             # AudioType.NATURE_NOISE
print(profile.rms_dbfs)               # -33.0
print(profile.spectral_centroid_hz)   # 420.0
```

### Propose Balanced Amplitudes

```python
import pysbagen

proposal = pysbagen.analyze_background("rain.ogg", carriers=[100.0, 200.0])
print(proposal)
# mix/120.0
# pink/6.0
# binaural/2.4   (apply to each binaural voice, e.g. 100+4/2.4)
```

### Apply to a .sbg File

```python
import pysbagen

proposal = pysbagen.analyze_background("rain.ogg", carriers=[100.0])
pysbagen.apply_to_sbg("session.sbg", proposal, "session-adjusted.sbg")
```

Or in one step from the CLI:

```bash
pysbagen apply-bg-levels rain.ogg session.sbg -o session-adjusted.sbg --carriers 100,200
```

---

## Make-Loopable Tool

### Python API

```python
from pysbagen.analysis.looper import find_loop_points, make_loopable

# Analyse only — returns sorted list of LoopCandidate objects
candidates = find_loop_points("background.ogg", min_loop_s=20, max_loop_s=90)
for c in candidates[:3]:
    print(f"start={c.start_s:.1f}s  dur={c.duration_s:.1f}s  score={c.score:.3f}")
    print(f"  tag: SBAGEN_LOOPER={c.tag(2.0)}")

# Analyse + write tagged OGG
make_loopable("background.ogg", "background-loop.ogg", min_loop_s=20, fade_s=2)
```

### CLI

```bash
pysbagen make-loopable background.ogg \
    --min-loop 20 --max-loop 90 --fade 2 \
    -o background-loop.ogg \
    --preview
```

---

## Technical Notes

### Pink Noise Algorithm

PySBaGen's pink noise is an exact port of the C `noise2()` function:

- 9 independent random bands, each contributing to a different frequency range
- Adjacent band values are linearly interpolated to reduce spectral artefacts
- Counter wraps using int32 overflow semantics (Python emulates this explicitly)
- Resulting spectral slope: approximately -3 dB/octave (true pink noise)

### Amplitude Scale

- `.sbg` files use 0–100 as percentage of full scale
- Internally, amplitudes are mapped to 0–4096
- The sum of all amplitudes in a single tone-set should not exceed 100 to avoid clipping
- The `mix/` amplitude is relative to the background file's own level; values above 100 are permitted to boost a quiet background

### SBAGEN_LOOPER Tag Format

Tags are stored as OGG Vorbis comment metadata under the key `SBAGEN_LOOPER`:

```
SBAGEN_LOOPER=d{start_s} s{duration_s} f{fade_s}
```

- `d` — start of the loop segment in seconds from the beginning of the file
- `s` — duration of the loop segment in seconds
- `f` — cross-fade duration in seconds applied at the loop boundary

Example:

```
SBAGEN_LOOPER=d28.851 s49.200 f2.000
```

### Sample Rate

The default sample rate is 44100 Hz, which is sufficient for all carrier frequencies up to 22 kHz. Use `-r RATE` to override (e.g. `-r 48000` for broadcast compatibility).

---

## License

GNU General Public License v2

Based on SBaGen by Jim Peters &lt;jim@uazu.net&gt;
