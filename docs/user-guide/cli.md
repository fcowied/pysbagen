# CLI Reference

Everything you can do with PySBaGen from the command line, in one place.

---

## Usage

```bash
pysbagen [options] [sequence_file ...]
```

You can pass more than one `.sbg` file — they're merged into a single sequence. Useful for keeping shared tone-set definitions in a separate file:

```bash
pysbagen -S tone-sets.sbg my-session.sbg
```

---

## All Options

| Flag | Description |
|------|-------------|
| `-Q` | Quiet mode — suppress informational output |
| `-S` | Enable audio output / start from sequence beginning |
| `-E` | End playback when the sequence ends |
| `-T hh:mm` | Override the start time |
| `-L mm:ss` or `-L hh:mm:ss` | Limit playback to specified duration |
| `-r RATE` | Sample rate in Hz (default: 44100) |
| `-o FILE` | Write output to `FILE` |
| `-O` | Output raw audio to stdout |
| `-W` | Write WAV header |
| `-m FILE` | Mix background audio from `FILE` |
| `-q MULT` | Quick mode — run at `MULT`× speed |
| `-D` | Display sequence without playing |
| `-i SPECS` | Immediate mode — play tone spec directly |
| `-p SEQUENCE` | Play a predefined sequence |

---

## Option Details

### `-Q` — Quiet mode

Suppresses all status messages and warnings during playback or rendering.

```bash
pysbagen -S -Q -W -L 1:00:00 -o session.wav my-session.sbg
```

### `-S` — Start from beginning

This tells PySBaGen to begin from the start of the sequence rather than syncing to the current system clock. You'll need this flag in most contexts when using sequence files.

```bash
pysbagen -S my-session.sbg
```

### `-E` — End at sequence end

Stop playback when the last scheduled event in the sequence is reached, rather than at a fixed duration set by `-L`.

```bash
pysbagen -S -E my-session.sbg
```

### `-T hh:mm` — Override start time

Pretend playback is starting at the given clock time. The trick is that it lets you test scheduled sequences without waiting for the actual time to roll around.

```bash
# Test a session scheduled for 22:00
pysbagen -T 22:00 my-night-session.sbg
```

### `-L mm:ss` or `-L hh:mm:ss` — Limit duration

Stop playback after the specified duration has elapsed.

```bash
pysbagen -p alpha -L 0:30          # 30 seconds
pysbagen -p theta -L 30:00         # 30 minutes
pysbagen -p delta -L 8:00:00       # 8 hours
```

### `-r RATE` — Sample rate

Override the default 44100 Hz sample rate.

```bash
pysbagen -r 48000 -S -W -o session.wav my-session.sbg
```

| Rate | Use case |
|------|----------|
| 44100 | Default, CD quality |
| 48000 | Broadcast / video compatibility |
| 96000 | High-resolution archival |

### `-o FILE` — Output file

Write audio output to the specified file path. Use with `-W` for WAV format.

```bash
pysbagen -S -W -L 1:00:00 -o session.wav my-session.sbg
```

### `-O` — Output to stdout

Write raw audio (or WAV with `-W`) to standard output for piping.

```bash
pysbagen -S -O -W -L 0:30 my-session.sbg | ffmpeg -i pipe:0 session.mp3
```

### `-W` — WAV output

Write a proper WAV file header before the audio data. Use with `-o` or `-O`.

```bash
pysbagen -p alpha -L 0:30 -W -o alpha.wav
```

### `-m FILE` — Mix background audio

Mix background audio from FILE (OGG, WAV, or MP3) into the output. If the file contains a `SBAGEN_LOOPER` OGG tag, it'll loop seamlessly.

```bash
pysbagen -S -m rain.ogg -W -L 1:00:00 -o meditation.wav my-session.sbg
```

Supported formats: OGG (Vorbis), WAV (PCM), MP3. Requires `pysbagen[audio]`.

### `-q MULT` — Quick mode

Compress time by a factor of MULT. It's great for quickly rendering a long session to a short preview file, or for checking that sequence transitions work the way you expect.

```bash
# Preview a 1-hour session in ~36 seconds
pysbagen -S -q 100 -W -L 1:00:00 -o preview.wav my-session.sbg
```

### `-D` — Display mode

Print information about the sequence (periods, voices, times) without producing any audio output.

```bash
pysbagen -D my-session.sbg
pysbagen -p drop efm -D
```

### `-i SPECS` — Immediate mode

Play the given tone spec(s) immediately, without a `.sbg` file. You can include multiple specs within the quoted string, separated by spaces.

```bash
# Binaural beat only
pysbagen -i "100+7/60"

# Binaural + pink noise
pysbagen -i "100+7/40 pink/20"

# With duration
pysbagen -S -i "100+7/60 pink/5" -L 0:30
```

### `-p SEQUENCE` — Predefined sequence

Play one of the built-in sequences. See [Predefined Sequences](#predefined-sequences) below.

```bash
pysbagen -p alpha -L 0:30
pysbagen -p drop efm+^ -L 0:45
pysbagen -p slide t20 100+10/60
```

---

## Subcommands

### `make-loopable`

Here's the idea: this subcommand analyses a background audio file to find its best loop point, then writes a new OGG file with a `SBAGEN_LOOPER` tag embedded in the metadata. When you use that tagged file with `-m`, PySBaGen loops it seamlessly using the specified cross-fade.

```
pysbagen make-loopable <input> [options]
```

| Option | Default | Description |
|--------|---------|-------------|
| `--min-loop S` | 20 | Minimum acceptable loop duration in seconds |
| `--max-loop S` | 90 | Maximum acceptable loop duration in seconds |
| `--fade S` | 2.0 | Cross-fade duration in seconds at the loop boundary |
| `--type TYPE` | auto-detected | Override the audio type classification |
| `-o OUTPUT` | `<input>-loop.ogg` | Output file path |
| `--preview` | — | Print candidates and tag; do not write any file |

**Audio type values for `--type`:**

| Type | Description |
|------|-------------|
| `nature_noise` | Natural sounds (rain, wind, river, forest) |
| `broadband_noise` | White/brown noise, fan sounds |
| `music_rhythmic` | Music with a discernible beat |
| `music_tonal` | Tonal music, drones |
| `ambient` | Ambient soundscapes, generative audio |

**Full example:**

```bash
pysbagen make-loopable background.ogg --min-loop 20 --max-loop 90 --fade 2 -o background-loop.ogg
```

Output:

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

Use `--preview` to inspect candidates without writing any file:

```bash
pysbagen make-loopable background.ogg --preview
```

---

### `analyze-bg`

This subcommand analyses a background audio file and proposes amplitude values for `mix/N`, `pink/N`, and binaural voices so the mix is perceptually balanced. The proposal targets -12 dBFS for the background, puts pink noise ~26 dB below that, and places binaural beats ~34 dB below the background.

```
pysbagen analyze-bg <background> [options]
```

| Option | Description |
|--------|-------------|
| `--carriers HZ,...` | Comma-separated carrier frequencies for binaural amplitude suggestion |
| `--sbg FILE` | A `.sbg` file to display alongside the proposal |
| `--apply` | Patch the `--sbg` file in place with the proposed amplitudes |
| `-o OUTPUT` | Output path for the patched `.sbg` file (implies `--apply`) |

**Full example:**

```bash
pysbagen analyze-bg rain.ogg --carriers 100,200
```

Output:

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

**Patching a .sbg file directly:**

```bash
pysbagen analyze-bg rain.ogg --sbg session.sbg --apply -o session-adjusted.sbg
```

---

### `apply-bg-levels`

This patches an existing `.sbg` file by replacing all `mix/N`, `pink/N`, and binaural amplitude values (`carrier±beat/N`, `spin:.../N`) with levels derived from the given background file. It's equivalent to running `analyze-bg --apply` in one step.

```
pysbagen apply-bg-levels <background> <sbg-file> [options]
```

| Option | Description |
|--------|-------------|
| `-o OUTPUT` | Output path (default: overwrites the input `.sbg`) |
| `--carriers HZ,...` | Carrier frequencies to use for binaural amplitude estimation |

**Example:**

Original `session.sbg`:

```
relax: mix/100 100+10/60 pink/30
```

After running:

```bash
pysbagen apply-bg-levels rain.ogg session.sbg -o session-adjusted.sbg --carriers 100
```

Patched `session-adjusted.sbg`:

```
relax: mix/120.0 100+10/2.4 pink/6.0
```

---

## Predefined Sequences

### Brainwave Presets

All presets use 100 Hz as carrier frequency. Play with `-p <name>`.

| Name | Beat (Hz) | State |
|------|-----------|-------|
| `delta` | 2 | Deep sleep |
| `theta` | 6 | Drowsy / meditation |
| `alpha` | 10 | Relaxed / eyes closed |
| `salpha` | 8 | Slow alpha |
| `beta` | 20 | Alert / focused |
| `sbeta` | 15 | Slow beta |
| `gamma` | 40 | High focus |
| `epsilon` | 0.5 | Very deep |
| `lambda` | 100 | Very high |
| `midline` | 12 | Midline |

```bash
pysbagen -p alpha -L 0:30
pysbagen -p theta -S -W -L 1:00:00 -o theta-session.wav
```

### Drop Sequences

The drop preset guides you from an alert state down to a deeper brainwave frequency over a configurable time period.

**Format:**

```
pysbagen -p drop LLx[m][s][+][^][/amp]
```

Or with explicit timing:

```
pysbagen -p drop t<drop_min>,<hold_min>,<wake_min> LLx[...]
```

**Depth letters and target frequencies:**

| Letter | Hz | State |
|--------|-----|-------|
| `a` | 20 | Low beta |
| `b` | 15 | Sigma |
| `c` | 12 | Midline |
| `d` | 10 | Slow alpha |
| `e` | 8 | Slow alpha / theta boundary |
| `f` | 6 | Theta |
| `g` | 5 | Deep theta |
| `h` | 4 | Theta/delta boundary |
| `i` | 3 | Low theta |
| `j` | 2 | Delta |
| `k` | 1 | Deep delta |
| `l` | 0.5 | Epsilon |

**Modifier flags:**

| Flag | Effect |
|------|--------|
| `m` | Add pink noise |
| `s` | Add slow shimmer effect |
| `+` | Use `NOW` as start time (relative) |
| `^` | Append a wakeup sequence at the end |
| `/amp` | Set amplitude (default: 60) |

**Examples:**

```bash
# Drop to theta with noise and wakeup, starting now
pysbagen -p drop efm+^ -L 0:45

# 8-hour sleep session dropping to delta with slide
pysbagen -p drop djs+ -W -L 8:00:00 -o sleep.wav

# Custom timing: 20 min drop, 60 min hold, 5 min wakeup
pysbagen -p drop t20,60,5 fgm^
```

### Slide Sequence

Smoothly sweeps a binaural beat from one state to another over a given duration.

**Format:**

```
pysbagen -p slide [t<duration_min>] carrier±beat/amp
```

**Examples:**

```bash
# Slide over default duration at 100 Hz carrier, 10 Hz beat
pysbagen -p slide 100+10/60

# 20-minute slide
pysbagen -p slide t20 100+10/60 -W -o slide.wav
```

---

## OGG Looper Tag Format

When you pass `-m FILE` and `FILE` is an OGG with a `SBAGEN_LOOPER` comment tag, PySBaGen reads the tag and loops the audio seamlessly using a cross-fade.

**Tag format:**

```
SBAGEN_LOOPER=d{start_s} s{duration_s} f{fade_s}
```

| Token | Meaning |
|-------|---------|
| `d{start_s}` | Start position of the loop segment in seconds from the beginning of the file |
| `s{duration_s}` | Duration of the loop segment in seconds |
| `f{fade_s}` | Cross-fade duration in seconds applied at the loop boundary |

**Example:**

```
SBAGEN_LOOPER=d28.851 s49.200 f2.000
```

This means: begin looping at 28.851 s into the file, the loop spans 49.2 s, and a 2-second cross-fade is applied each time the loop wraps.

Use `pysbagen make-loopable` to find and write these tags automatically. You can also write them manually with a Vorbis comment tool:

```bash
vorbiscomment -a -t "SBAGEN_LOOPER=d28.851 s49.200 f2.000" input.ogg output.ogg
```
