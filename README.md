# PySBaGen

PySBaGen is a Python port of [SBaGen](http://uazu.net/sbagen/), the Sequenced Binaural Beat Generator. If you've used the original C program, you'll find the same algorithm, the same file format, and the same idea — just running in Python. If you're new to SBaGen entirely, PySBaGen gives you brainwave entrainment sessions, pink noise, and the ability to layer your own ambient background audio, all controllable from the command line or through a clean Python API.

This isn't a rewrite with different ideas — it's a faithful port. The binaural beat math is the same, the pink noise generator uses Paul Kellett's nine-band algorithm (the same one SBaGen used), and .sbg sequence files work exactly as they did before. If you have an old SBaGen session file sitting around, PySBaGen will play it.

---

## Table of Contents

- [What PySBaGen Can Do](#what-pysbagen-can-do)
- [Installation](#installation)
- [Quick Start — CLI](#quick-start--cli)
- [Quick Start — Python API](#quick-start--python-api)
- [The .sbg File Format](#the-sbg-file-format)
- [CLI Reference](#cli-reference)
- [Predefined Sequences](#predefined-sequences)
- [Audio Analysis Tools — Python API](#audio-analysis-tools--python-api)
- [Making Audio Loopable](#making-audio-loopable)
- [Technical Notes](#technical-notes)

---

## What PySBaGen Can Do

PySBaGen brings the classic SBaGen experience to Python — if you've used the original C program, you'll feel right at home. If you haven't, here's what you're getting into.

At its core, PySBaGen generates **binaural beats**: two slightly different frequencies played to each ear, creating a gentle "beat" that your brain perceives as a third tone. This is the foundation of brainwave entrainment, and PySBaGen handles it the same way the original did — carrier frequencies, beat frequencies, and amplitude all work exactly as you'd expect.

Beyond beats, PySBaGen can also generate **pink noise** — that warm, ambient sound we associate with waterfalls, rainfall, or ocean waves. It's generated using a 9-band algorithm that produces a natural -3 dB/octave rolloff, giving it that organic, non-aggressive quality that makes it perfect for masking distractions without drawing attention to itself.

You can layer multiple sounds together. Mix a binaural beat with pink noise, add a bell tone for gentle alerts, or use a "spinning" tone that rotates around your head in stereo. The original SBaGen offered these voices — Bell, SPIN, and MIX — and PySBaGen supports them all.

For quick sessions, PySBaGen comes with **built-in brainwave presets**: delta for deep sleep, theta for meditation, alpha for relaxed focus, beta for alertness, gamma for high concentration, and everything in between. There's also a "drop" sequence that gradually lowers the beat frequency to guide you deeper, and a "slide" sequence for sweeping smoothly between frequencies.

If you have a background audio file — rain sounds, ambient music, whatever soothes you — PySBaGen can **mix it in** alongside your tones. Just load an OGG, WAV, or MP3 file and set its amplitude. When an audio file loops, PySBaGen checks for a special `SBAGEN_LOOPER` tag in the file's metadata (you can add this with the `make-loopable` tool) and uses that information to create a seamless, click-free loop.

PySBaGen can **run scheduled sessions** too — instead of starting NOW, you can schedule tone changes at specific times of day, or set up a full 24-hour sequence that runs from 8 AM to 10 PM. Use absolute times like `08:00` or relative offsets like `+0:15`.

On the Python side, PySBaGen gives you straightforward tools: `render()` to write WAV files, `play()` to stream to your audio device, `to_array()` if you want the raw samples (great for Jupyter notebooks), and a `Player` class for fine-grained control. There's also `play_spec()` for quick experiments without needing a .sbg file.

For audio production workflows, PySBaGen includes **analysis tools**: figure out what kind of audio you have (nature noise, music, ambient), calculate balanced amplitude levels for mixing tones with background audio, and find the best loop points in any recording. These tools are especially useful when you're preparing files for long sessions or building a library of background tracks.

When you're working with sessions that have a specific intent — deep meditation, focused work, or harmonic healing — the analysis tools can also apply a **psychoacoustic profile** to the binaural amplitude calculation. Instead of treating all carrier frequencies equally, a profile shapes the amplitude according to a frequency-response curve tuned to that intent: a `healing` profile peaks at 60, 120, and 240 Hz (Pythagorean harmonic ratios); a `deep` profile favors sub-100 Hz carriers for theta and delta sessions. If you know your listening hardware is colored — AirPods boost the sub-lows and dip around 3 kHz — there's a `--gear` flag that corrects for that too.

---

## Installation

If you've got Python and pip installed, getting PySBaGen running takes just a couple of commands:

```bash
git clone https://github.com/fcowied/pysbagen.git
cd pysbagen
pip install .
```

That's the base install — it gives you the core library, rendering, and the CLI. If you want to play audio directly to your speakers, read OGG or MP3 background files, or use the analysis tools, grab the audio extras:

```bash
pip install ".[audio]"
```

This pulls in soundfile (for audio I/O), scipy, sounddevice (for playback), and librosa (for analysis). Without it, PySBaGen still works — you just can't play to speakers or read compressed audio formats directly.

---

### Faster rendering

With a C compiler and Python development headers, `pip install .` builds an
optional native pink noise generator. The ordinary Python implementation
remains available when compilation is unavailable. Both paths maintain the
same generator state between blocks and individual samples.

When running directly from a checkout, build the extension for the current
Python interpreter and verify which implementation will run.

```sh
python setup.py build_ext --inplace
python -c "from pysbagen._core.pink_noise import _native_block; print('native' if _native_block else 'python')"
```

The extension uses only the Python C API. Rebuild it after changing
`pysbagen/_core/_noise.c` or switching Python versions.

## Quick Start — CLI

The quickest way to hear something is with **immediate mode** — just tell PySBaGen what to play, no file needed:

```bash
pysbagen -i "100+7/60 pink/5"
```

This plays a 100 Hz carrier with a 7 Hz beat at 60% amplitude, mixed with pink noise at 5%. Simple, no fuss.

If you just want to sample one of the brainwave presets:

```bash
pysbagen -p alpha -L 0:30
```

Plays alpha waves (100 Hz carrier, 10 Hz beat) for 30 minutes. That's it.

When you're ready to commit to a file, render to WAV:

```bash
pysbagen -S -W -L 1:00:00 -o session.wav my-session.sbg
```

The `-S` flag turns on audio output, `-W` adds a WAV header (you need this to write a file), `-L` limits the session to 1 hour, and `-o` names your output file.

Want to layer in some background ambience? Just add `-m`:

```bash
pysbagen -S -m rain.ogg -W -L 0:30 -o meditation.wav my-session.sbg
```

PySBaGen handles the loop automatically — it looks for the `SBAGEN_LOOPER` tag; if your rain file doesn't have one, it still loops, but might not be perfectly seamless.

Testing a long session? Speed it up with `-q`:

```bash
pysbagen -S -q 100 -W -L 1:00:00 -o test.wav my-session.sbg
```

This renders a 1-hour session at 100x speed — down to ~36 seconds. Great for checking that your sequence does what you expect before rendering at full speed.

---

## Quick Start — Python API

If you're working in a script or Jupyter notebook, PySBaGen's Python API makes life easy.

**Render to WAV:**

```python
import pysbagen
pysbagen.render("session.sbg", "output.wav", duration_s=3600, quick=1)
```

Renders your .sbg file to a 1-hour WAV file. Use `quick=1` to render at full speed, or a higher number to speed it up for testing.

**Get raw audio as a numpy array:**

```python
audio = pysbagen.to_array("session.sbg", duration_s=60, quick=100)
# audio.shape == (2646000, 2), dtype float32
```

This is handy in Jupyter — plot waveforms, compute RMS, inspect the frequency spectrum, whatever you need. The array is stereo (shape 2), float32, with sample values in the -1 to 1 range.

**Play directly to speakers:**

```python
pysbagen.play("session.sbg", mix="rain.ogg")
```

Streams your session to the default audio device. Requires the `[audio]` extras.

**No .sbg file? No problem — play inline:**

```python
pysbagen.play_spec("100+7/60 pink/5", duration_s=30)
```

Just pass a tone spec directly. Great for quick experiments or testing ideas without creating a file.

**The Player class** gives you fine-grained control:

```python
player = pysbagen.Player("session.sbg", mix="rain.ogg", quick=100)
audio = player.to_array(duration_s=60)
```

Configure your session in code, generate segments on demand, render multiple output formats from the same session.

**Build a session from a string:**

```python
player = pysbagen.Player.from_string("""
test: pink/40 100+7/60
0:00 test
30:00 test
""")
player.render("output.wav", duration_s=1800)
```

Define your tone sets and timeline in Python, no .sbg file needed.
**Build a session from an existing `Sequence` object:**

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
player.to_array(duration_s=60)
```
---

## The .sbg File Format

If you want to build custom sessions, .sbg files are where it all comes together. They're plain text — open one in any editor, and you'll see what's happening.

### How .sbg Files Work

A .sbg file has three parts:

1. **Global options** (optional) — flags like `-L 1:00:00` to set a session length
2. **Tone sets** — named combinations of tones, noise, or background
3. **Timeline** — when each tone set should play

That's it. Nothing fancy.

### Global Options

Put these at the top of your file, before any tone sets:

```
-S              # enable audio output (you'll usually want this)
-E              # stop when the timeline ends, not at a fixed time limit
-Q              # quiet mode — less chatter
-L 1:00:00      # limit to 1 hour
-T 08:00        # start at 8 AM instead of NOW
-m rain.ogg     # mix in background audio
```

You can also pass these on the command line. Putting them in the file just means you don't have to type them every time.

### Defining Tone Sets

A tone set is a name plus one or more sounds:

```
my-session: 100+7/40 pink/20
```

So "my-session" is a binaural beat (100 Hz carrier + 7 Hz beat at 40% amplitude) mixed with pink noise at 20%. Name it whatever you want.

The building blocks you can mix together:

| Building block | What it is |
|----------------|------------|
| `-` | Silence |
| `pink/30` | Pink noise at 30% |
| `mix/80` | Background audio (from `-m`) at 80% |
| `100+7/40` | Binaural beat: 100 Hz carrier, 7 Hz beat |
| `100/40` | Plain tone at 100 Hz (no beat) |
| `bell+440/30` | Bell tone at 440 Hz |
| `spin:0.5+3/30` | Spinning tone, 0.5 width, 3 Hz rotation |

**A few rules:**

- Amplitudes are 0–100 (percentage of full scale)
- Keep the total under 100 to avoid clipping
- You can layer up to 16 sounds in one set

**Examples:**

```
# Simple binaural
alpha: 100+7/60

# Binaural plus pink noise
deep: 100+6/40 pink/20

# Multiple binaurals with noise
complex: 100+7/30 200+4/20 pink/15

# Turn everything off
off: -
```

### The Timeline

Now tell PySBaGen when each tone set should play:

```
0:00    alpha
0:30    off
```

The format is `time [fade-mode] tone-set-name`. The time can be absolute (`08:00`), relative (`+0:15` means 15 minutes after the previous entry), or anchored to NOW (`NOW+0:30`).

**Fade modes** control how transitions happen:

| Mode | What happens |
|------|--------------|
| `--` (default) | Smooth crossfade between sets |
| `<>` | Hard cut — instant switch |
| `==` | Crossfade (similar to default, phrased differently) |
| `->` | Slide — the previous set gradually becomes the next one |

The `->` slide mode is especially nice for long transitions:

```
0:00 alpha
1:00 -> theta
```

This slides from alpha to theta over the full hour, so by 1:00 you've arrived at theta.

**A few timeline examples:**

```
# Simple
0:00 alpha
0:30 off

# Relative times
0:00 relax
+0:15 deep
+0:30 off

# Hard cuts and fades
0:00 <> bells          # hard cut to bells
0:01 -- alpha        # fade in alpha over a minute
0:30 == theta        # crossfade to theta

# Absolute times for a scheduled day
08:00 wake
08:10 alert
22:00 sleep
```

### Reusable Blocks

If you find yourself writing the same timeline pattern over and over, define a block:

```
morning-routine: {
    0:00 relax
    +0:15 alpha
    +0:30 theta
    +1:00 off
}
```

Then invoke it:

```
0:00 morning-routine
```

The block expands wherever you invoke it.

### Putting Multiple Files Together

You can pass more than one .sbg file on the command line:

```bash
pysbagen -S tone-sets.sbg my-session.sbg
```

Keep your tone set definitions in one file, your timeline in another. This is handy for building a library of sounds you reuse across different sessions.

### A Complete Example

```
## My Morning Meditation
-S
-L 1:00:00

# Tone sets
bells:   100+7/5
relax:   100+10/40 pink/20
alpha:  100+10/40 pink/15
theta:  100+6/40  pink/15
deep:   100+4/40  pink/15
out:    -

# Timeline
NOW        <> bells
NOW+0:00   -- relax
NOW+0:10   -- alpha
NOW+0:20   -- theta
NOW+0:40   -- deep
NOW+0:55   -- alpha
NOW+1:00   <> out
```

Reads like a story, isn't it? That's the idea.

---

## CLI Reference

PySBaGen's command line interface gives you direct access to everything the library can do.

**Basic usage:**

```
pysbagen [options] [sequence_file]
```

**Most-used options:**

| Flag | What it does |
|------|-------------|
| `-Q` | Quiet mode — suppress informational output |
| `-S` | Enable audio output (required unless you're just displaying sequence info) |
| `-E` | End playback when the sequence ends, not at a fixed time limit |
| `-T hh:mm` | Override the start time — defaults to current clock time |
| `-L mm:ss` or `-L hh:mm:ss` | Limit playback to a specific duration |
| `-r RATE` | Set sample rate (default: 44100 Hz) |
| `-o FILE` | Write output to a file instead of stdout |
| `-O` | Output raw audio to stdout (for piping to other tools) |
| `-W` | Write a WAV header — needed when outputting .wav files |
| `-m FILE` | Mix in a background audio file (OGG, WAV, or MP3) |
| `-q MULT` | Quick mode — render at MULT× speed (useful for previews) |
| `-D` | Debug mode — show sequence info without playing anything |
| `-i SPECS` | Immediate mode — play a tone spec directly, no .sbg file needed |
| `-p SEQUENCE` | Play a built-in preset (alpha, theta, drop, slide, etc.) |

**The `-S` flag** is the key one to remember. Without it, PySBaGen parses your .sbg file and shows you what it would play, but doesn't produce any audio. Add `-S` and you're in business.

### Subcommands

#### `make-loopable`

This tool finds the best loop points in a background audio file and writes a new OGG with the loop info embedded as a tag. When PySBaGen plays this file, it uses the tag to create a clean, click-free loop.

```
pysbagen make-loopable <input> [options]
```

| Option | Description |
|--------|-------------|
| `--min-loop S` | Smallest loop duration to consider (default: 20 seconds) |
| `--max-loop S` | Largest loop duration to consider (default: 90 seconds) |
| `--fade S` | Cross-fade duration at the loop boundary (default: 2 seconds) |
| `--type TYPE` | Force a specific audio type if detection gets it wrong |
| `-o OUTPUT` | Where to write the output file (default: `<input>-loop.ogg`) |
| `--preview` | Show candidates without writing anything |

Audio types: `nature_noise`, `broadband_noise`, `music_rhythmic`, `music_tonal`, `ambient`

The tool analyzes your audio, detects what kind of sound it is (rain vs. music vs. white noise, etc.), then searches for loop points that match the natural periodicity of the sound. For rain, that's the period between rainfall bursts; for music, it's the measure or phrase length.

Output looks like this:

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

Lower scores are better — the algorithm is looking for minimal spectral discontinuity at the loop boundary.

#### `analyze-bg`

This tool examines a background audio file and tells you how loud it is, what kind of sound it is, and proposes amplitude levels for mixing it with binaural beats and pink noise.

```
pysbagen analyze-bg <background> [options]
```

If you're designing a session with a specific intention, you can go further: add `--profile` to shape each carrier's amplitude to that intent, and `--gear` if your headphones have a known coloration you want to cancel out.

| Option | Description |
|--------|-------------|
| `--carriers HZ,...` | Carrier frequencies you'll be using (for binaural amplitude calculation) |
| `--sbg FILE` | A .sbg file to patch with the proposed levels |
| `--apply` | Apply the proposal directly to the .sbg file |
| `-o OUTPUT` | Where to write a patched .sbg file |
| `--profile NAME` | Psychoacoustic weighting profile. Shapes per-carrier amplitude by intent: `astral`, `gamma_sync`, `schumann`, `healing`, `focus`, `deep` |
| `--gear NAME` | Hardware correction profile (default: `hifi`): `airpods`, `earbuds`, `cheap`, `studio`, `open_back`, `hifi` |

Without `--profile`, all carriers get the same amplitude — the same behavior as before. With it, each carrier gets its own level:

```
pysbagen analyze-bg rain.ogg --carriers 100,200 --profile healing --gear airpods
```

```
Background: rain.ogg
  Type:    nature_noise
  RMS:     -28.4 dBFS
  Peak:    -8.1 dBFS
  Centroid:320 Hz

Proposed amplitudes:
  mix/120.0
  pink/6.0
  binaural (per carrier):
    100 Hz → 4.1   (healing peak at 60/120/240 Hz; AirPods sub-low boost)
    200 Hz → 1.8
```

The tool aims for a rough balance: the background sits at -12 dBFS (loud but not dominant), pink noise sits 26 dB below the mix (a spectral "gap filler"), and each binaural voice sits above the masking noise floor in its carrier band. These aren't hard rules — adjust to taste.

#### `apply-bg-levels`

Takes the proposals from `analyze-bg` and applies them to an existing .sbg file.

```
pysbagen apply-bg-levels <background> <sbg-file> [options]
```

| Option | Description |
|--------|-------------|
| `-o OUTPUT` | Where to write the patched file (default: overwrites input) |
| `--carriers HZ,...` | Carrier frequencies for binaural amplitude calculation |
| `--profile NAME` | Psychoacoustic weighting profile (optional) |
| `--gear NAME` | Hardware correction profile (default: `hifi`) |

Before (`session.sbg`):

```
relax: mix/100 100+10/60 200+4/60 pink/30
```

After (`--profile healing --gear airpods --carriers 100,200`):

```
relax: mix/120.0 100+10/4.1 200+4/1.8 pink/6.0
```

The key thing: when you don't pass `--profile`, every binaural voice gets the same amplitude — the same behavior as before. The profile is purely additive. Nothing breaks if you ignore it.

---

## Predefined Sequences

PySBaGen ships with several built-in sequences for common brainwave entrainment scenarios. Use `-p` to invoke them.

### Brainwave Presets

These are the classic brainwave frequencies — each has a standard carrier (100 Hz) and beat frequency that corresponds to a particular mental state:

| Name | Carrier (Hz) | Beat (Hz) | Mental state |
|------|-------------|-----------|--------------|
| `delta` | 100 | 2 | Deep, dreamless sleep |
| `theta` | 100 | 6 | Drowsy, meditative |
| `alpha` | 100 | 10 | Relaxed, eyes-closed |
| `salpha` | 100 | 8 | Slower alpha, deeper relaxation |
| `beta` | 100 | 20 | Alert, focused |
| `sbeta` | 100 | 15 | Slower beta, calm focus |
| `gamma` | 100 | 40 | High concentration |
| `epsilon` | 100 | 0.5 | Very deep, beyond delta |
| `lambda` | 100 | 100 | Very high, expanded awareness |
| `midline` | 100 | 12 | Middle ground between alpha and beta |

Just run `pysbagen -p alpha -L 0:30` and you've got a 30-minute alpha session. No .sbg file needed.

### The Drop Sequence

This is one of SBaGen's most popular features. Instead of holding a steady beat frequency, the "drop" sequence starts at one frequency and gradually slides down to a lower one — perfect for guiding yourself from wakefulness into deep relaxation or sleep.

The basic syntax is `drop` followed by a depth code:

```
pysbagen -p drop LLx[m][s][+][^][/amp]
```

**Depth codes** map to target frequencies:

| Code | Beats down to... |
|------|------------------|
| `a` | 20 Hz |
| `b` | 15 Hz |
| `c` | 12 Hz |
| `d` | 10 Hz |
| `e` | 8 Hz |
| `f` | 6 Hz (theta) |
| `g` | 5 Hz |
| `h` | 4 Hz |
| `i` | 3 Hz |
| `j` | 2 Hz (delta) |
| `k` | 1 Hz |
| `l` | 0.5 Hz (epsilon) |

So `drop f` would start at 20 Hz and gradually drop to 6 Hz over the session. `drop j` drops all the way to 2 Hz — good for sleep.

**Modifiers** add extra features:

| Code | What it does |
|------|--------------|
| `m` | Mix in pink noise at low amplitude |
| `s` | Add a subtle "shimmer" — slow amplitude variation |
| `+` | Start at current time instead of a fixed clock time |
| `^` | Add a wake-up sequence at the end (ramp back up) |
| `/amp` | Set the amplitude (default: 60) |

Example: `pysbagen -p drop efm+^ -L 0:45` drops from 8 Hz down to 6 Hz (theta), adds pink noise, starts NOW, and includes a wake-up at the end. Total 45 minutes.

You can also customize the timing: `pysbagen -p drop t30,60,5 ef` means "drop for 30 minutes, hold for 60 minutes, wake up over 5 minutes."

### The Slide Sequence

If drop isn't quite what you need, slide gives you more control — you pick the start and end frequencies, and PySBaGen sweeps smoothly between them.

```
pysbagen -p slide [t<duration_min>] carrier±beat/amp
```

Example: `pysbagen -p slide t20 100+10/60` starts at 10 Hz beat and slides to 20 Hz over 20 minutes.

---

## Audio Analysis Tools — Python API

Beyond generating tones, PySBaGen includes tools for analyzing and preparing your background audio files.

### Classifying a File

What kind of audio is it? Is it periodic? Where's the energy? Use `classify_file` to find out:

```python
from pysbagen.analysis.audio_type import classify_file

profile = classify_file("background.ogg")
print(profile.audio_type)               # AudioType.NATURE_NOISE
print(profile.rms_dbfs)                 # -33.0
print(profile.spectral_centroid_hz)      # 420.0
```

The classifier recognizes five types: `nature_noise` (rain, wind, water), `broadband_noise` (static, hiss), `rhythmic_music` (drums, beat), `tonal_music` (instruments, melodic), and `ambient` (drone, texture). Knowing the type helps PySBaGen pick better loop points and suggests appropriate mixing levels.

### Proposing Balanced Amplitudes

The `analyze_background` function examines your audio file and tells you what amplitude levels to use in your .sbg file:

```python
import pysbagen

proposal = pysbagen.analyze_background("rain.ogg", carriers=[100.0, 200.0])
print(proposal)
# mix/120.0
# pink/6.0
# binaural/2.4   (apply to each binaural voice, e.g. 100+4/2.4)
```

It calculates the RMS level, peak level, spectral centroid, and proposes mix amplitudes that place the background at a sensible level relative to your tones.

If you want to weight the binaural amplitude by session intent, pass a `PsychoacousticOptimizer` to `analyze_background`. Here's what that looks like for a healing session on AirPods:

```python
from pysbagen.analysis.psychoacoustic import PsychoacousticOptimizer
import pysbagen

opt = PsychoacousticOptimizer(profile="healing", gear="airpods")
proposal = pysbagen.analyze_background("rain.ogg", carriers=[100.0, 200.0], optimizer=opt)

print(proposal.binaural)              # 4.1  (representative max)
print(proposal.binaural_per_carrier)  # {100.0: 4.1, 200.0: 1.8}

# Apply — each voice gets its own amplitude
pysbagen.apply_to_sbg("session.sbg", proposal, "session-adjusted.sbg")
```

### Applying to a .sbg File

Once you've got a proposal, apply it directly to a .sbg file:

```python
import pysbagen

proposal = pysbagen.analyze_background("rain.ogg", carriers=[100.0])
pysbagen.apply_to_sbg("session.sbg", proposal, "session-adjusted.sbg")
```

Or if the `.sbg` content is already in memory (no file needed):

```python
content = open("session.sbg").read()
patched = pysbagen.patch_sbg_content(content, proposal)
```

Or use the CLI: `pysbagen apply-bg-levels rain.ogg session.sbg -o session-adjusted.sbg`

---

## Making Audio Loopable

If you've got a background audio file and you want it to play seamlessly in a long session, the `make_loopable` tool finds the best loop points and tags the file so PySBaGen knows how to handle it.

**Python API:**

```python
from pysbagen.analysis.looper import find_loop_points, make_loopable

# Just analyse — see what the tool suggests
candidates = find_loop_points("background.ogg", min_loop_s=20, max_loop_s=90)
for c in candidates[:3]:
    print(f"start={c.start_s:.1f}s  dur={c.duration_s:.1f}s  score={c.score:.3f}")
    print(f"  tag: SBAGEN_LOOPER={c.tag(2.0)}")

# Analyse and write a tagged OGG file
make_loopable("background.ogg", "background-loop.ogg", min_loop_s=20, fade_s=2)
```

**CLI:**

```bash
pysbagen make-loopable background.ogg \
    --min-loop 20 --max-loop 90 --fade 2 \
    -o background-loop.ogg \
    --preview
```

The tool looks for points where the audio naturally "matches up" — where the spectral content at the end is similar to the content at the start. For rain, that's where the rain intensity pattern repeats; for music, it's the start of a measure or phrase. It applies a cross-fade at both boundaries so there's no click when the loop restarts.

---

## Technical Notes

Justfication for the curious — here's how PySBaGen works under the hood.

### Pink Noise

PySBaGen's pink noise is an exact port of the original C algorithm (`noise2()`). It generates nine independent random "bands," each covering a different frequency range. The bands are linearly interpolated to smooth out transitions, and — here's the key — the internal counter wraps using int32 overflow semantics, which creates that characteristic -3 dB/octave spectral slope that distinguishes pink noise from white noise.

Why nine bands? Paul Kellet's original algorithm, which SBaGen borrowed, found that nine bands gave you full coverage from 20 Hz up to 20 kHz with minimal artefacts. That's what PySBaGen uses.

### Amplitude

In .sbg files, amplitudes are 0–100 (percentage of full scale). Internally, PySBaGen maps these to 0–4096 for integer processing. The rule of thumb is just to keep the total amplitude under 100 to avoid clipping.

One exception: `mix/` amplitudes are relative to the background file's own level, so values above 100 are allowed. This is useful when your background recording is quieter than you'd like — boost it with `mix/120`, `mix/150`, whatever works.

### The SBAGEN_LOOPER Tag

When you run `make-loopable`, PySBaGen embeds the loop information in the OGG file's Vorbis comments:

```
SBAGEN_LOOPER=d28.851 s49.200 f2.000
```

- `d` = start position (seconds from the file beginning)
- `s` = segment duration
- `f` = cross-fade duration at both ends

PySBaGen reads this tag when loading the file and uses it to construct a seamless loop — the cross-fade at each end softens the transition so there's no click.

### Sample Rate

Default is 44100 Hz, which covers the full audible range comfortably (up to 22 kHz is more than most speakers can reproduce). If you need broadcast-standard files, override with `-r 48000`.

---

## License

PySBaGen is available under the **GNU General Public License v2**.

It's a faithful Python port of the original SBaGen by Jim Peters, who created the C program that PySBaGen mimics. If you've used SBaGen before, PySBaGen should feel familiar — same file format, same algorithm, same ideas.
