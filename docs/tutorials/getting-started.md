# Getting Started with PySBaGen

This tutorial walks you through from "never used it" to "have a complete 1-hour meditation session." Each section builds on the one before — read them in order the first time through.

---

## 1. Installation

If you've already got Python and pip, you're one command away:

```bash
pip install pysbagen
```

That's the base package — rendering, CLI, everything core. If you want to play audio to speakers, read OGG or MP3 files, or use the analysis tools:

```bash
pip install pysbagen[audio]
```

Quick sanity check:

```bash
pysbagen --help
```

If you see help text, you're ready to go.

---

## 2. Your First Session: Play a Preset

PySBaGen ships with ten brainwave presets. The simplest way to get sound is:

```bash
pysbagen -p alpha -L 0:30
```

This plays an alpha-state binaural beat (10 Hz beat, 100 Hz carrier) for 30 seconds. Press `Ctrl+C` to stop early.

Try a few others:

```bash
pysbagen -p theta -L 0:30     # 6 Hz — drowsy, meditative
pysbagen -p beta -L 0:30      # 20 Hz — alert, focused
pysbagen -p delta -L 0:30     # 2 Hz — deep sleep
```

To render a preset to a WAV file instead of playing it through speakers:

```bash
pysbagen -p alpha -S -W -L 0:30 -o alpha-preview.wav
```

The `-S` flag tells PySBaGen to start from the sequence beginning (rather than syncing to the current clock time), and `-W` turns on WAV output.

---

## 3. Immediate Mode

Sometimes you don't want a file — you just want to hear what a tone sounds like. The `-i` flag plays a voice spec directly:

```bash
pysbagen -i "100+7/60 pink/5"
```

This is 100 Hz carrier + 7 Hz beat at 60%, plus pink noise at 5%. It's that simple.

The format is `carrier+beat/amplitude`. Stack multiple voices by separating them with spaces:

```bash
# Two binaural beats + pink noise
pysbagen -i "100+7/30 200+4/20 pink/15" -L 0:30

# Pink noise only
pysbagen -i "pink/60" -L 0:30
```

Good for quick tests. Render a short clip to hear it before committing:

```bash
pysbagen -S -i "100+7/60 pink/5" -W -L 0:10 -o test.wav
```

---

## 4. Your First .sbg File

A `.sbg` file lets you schedule transitions between tone states over time. Create `first.sbg`:

```
## My first PySBaGen session
-S
-L 0:05:00

# Tone-set definitions
relax:   100+10/40 pink/20
alpha:   100+8/40  pink/15
deep:    100+6/40  pink/15
out:     -

# Timeline
NOW        <> relax
NOW+0:01   -- alpha
NOW+0:03   -- deep
NOW+0:04   -- out
```

What's going on:

- `## My first PySBaGen session` — user-visible comment
- `-S` and `-L 0:05:00` — embedded options: start from beginning, stop after 5 minutes
- `relax:`, `alpha:`, etc. — tone-set definitions; each names a combination of voices
- `NOW` — current time when playback begins
- `NOW+0:01` — one minute after playback begins
- `<>` — hard cut (instant switch); `--` — smooth fade (linear interpolation)

Play it:

```bash
pysbagen first.sbg
```

Or render to WAV:

```bash
pysbagen -W -o first.wav first.sbg
```

**Time formats:**

You can use absolute clock times (`22:00`), relative offsets (`+0:15`), or `NOW`-relative times:

```
08:00   alpha        # starts at 8:00 AM
+0:30   theta        # 30 minutes after the previous line
NOW     relax        # at the moment playback begins
NOW+1:00  deep       # 1 hour after playback begins
```

---

## 5. Adding a Background

Mix a background audio file into your session with `-m`:

```bash
pysbagen -S -m rain.ogg -L 0:05:00 first.sbg
```

Render it to WAV the same way:

```bash
pysbagen -S -m rain.ogg -W -L 0:05:00 -o first-with-rain.wav first.sbg
```

You can also embed `-m` inside the `.sbg` file:

```
## My first PySBaGen session
-S
-L 0:05:00
-m rain.ogg

# ... tone sets and timeline below
```

The `mix/amp` voice type controls how loudly the background plays. Use `analyze_background()` (section 7) to pick the right level automatically.

---

## 6. Python Notebook Workflow

`to_array()` gives you the audio as a NumPy array — perfect for Jupyter notebooks:

```python
import pysbagen
import numpy as np
import matplotlib.pyplot as plt

# Render at 100× speed for a quick preview
audio = pysbagen.to_array("first.sbg", duration_s=300, quick=100)
print(audio.shape)   # (13230000, 2) — 300s * 44100 Hz * 2 channels
print(audio.dtype)   # float32

# Plot a spectrogram of the left channel
fig, ax = plt.subplots(figsize=(12, 4))
ax.specgram(audio[:, 0], Fs=44100, NFFT=4096, noverlap=2048, cmap="inferno")
ax.set_xlabel("Time (s)")
ax.set_ylabel("Frequency (Hz)")
ax.set_ylim(0, 500)
ax.set_title("Left channel — binaural + pink noise")
plt.tight_layout()
plt.show()
```

You can also build sessions directly in Python — no `.sbg` file needed:

```python
player = pysbagen.Player.from_string("""
relax:  100+10/40 pink/20
alpha:  100+8/40  pink/15
deep:   100+6/40  pink/15
out:    -

NOW        <> relax
NOW+0:01   -- alpha
NOW+0:03   -- deep
NOW+0:04   -- out
""")

audio = player.to_array(duration_s=300, quick=100)
```

---

## 7. Analysing and Balancing a Background

When you mix a background file, you've got to pick amplitudes that let the binaural beat come through without being drowned out. Too loud and the beat gets masked; too quiet and the session sounds thin.

`analyze_background()` measures your background and proposes balanced levels:

```python
import pysbagen

proposal = pysbagen.analyze_background("rain.ogg", carriers=[100.0])
print(proposal)
```

Output:

```
mix/120.0
pink/6.0
binaural/2.4   (apply to each binaural voice, e.g. 100+4/2.4)

Background: nature_noise  RMS=-28.4 dBFS  centroid=320 Hz
  mix/120.0: background at -12.0 dBFS target
  pink/6.0: spectral complement (-26 dB below mix)
  binaural/2.4: entrainment (-34 dB below mix)
```

Apply the proposal to your session file:

```python
pysbagen.apply_to_sbg("first.sbg", proposal, "first-balanced.sbg")
```

Or do both steps in one CLI call:

```bash
pysbagen apply-bg-levels rain.ogg first.sbg -o first-balanced.sbg --carriers 100
```

The patched file will have `mix/120.0`, `pink/6.0`, and any `100+N/...` voices updated to `100+N/2.4`.

If you're building a session with a specific intent — a deep theta drop, a healing sequence, focus work — you can go one step further and shape the binaural amplitude by carrier frequency. Pass a `PsychoacousticOptimizer` to `analyze_background` and each carrier gets its own level instead of one shared value.

Available profiles and their effects:

| Profile | Intent / Effect | Frequency emphasis |
|---|---|---|
| `deep` | Theta / delta — deep meditation, sleep onset | Exponential decay; strongest below 100 Hz |
| `healing` | Pythagorean harmonic resonance — relaxation, restoration | Peaks at 60 / 120 / 240 Hz |
| `focus` | Sustained attention — reading, writing, quiet work | Log-Gaussian centered at 450 Hz |
| `gamma_sync` | Cognitive activation — energetic or rhythmic sessions | Log-Gaussian centered at 440 Hz; sub-100 Hz cut |
| `schumann` | Earth resonance harmonics — grounding, nature sessions | Peaks at 73.8 / 147.6 / 221.4 Hz |
| `astral` | Dissociative / expansive states — spiritual sessions | Dual peak: 50 Hz (body resonance) + 320 Hz (clarity) |

```python
from pysbagen.analysis.psychoacoustic import PsychoacousticOptimizer
import pysbagen

opt = PsychoacousticOptimizer(profile="healing", gear="airpods")
proposal = pysbagen.analyze_background(
    "rain.ogg",
    carriers=[100.0, 200.0],
    optimizer=opt,
)
# proposal.binaural_per_carrier → {100.0: 4.1, 200.0: 1.8}

# apply_to_sbg picks up the per-carrier values automatically
pysbagen.apply_to_sbg("first.sbg", proposal, "first-balanced.sbg")
```

The CLI equivalent:

```bash
pysbagen apply-bg-levels rain.ogg first.sbg \
    --carriers 100,200 \
    --profile healing \
    --gear airpods \
    -o first-balanced.sbg
```

---

## 8. Making a Loopable OGG

If your background file is shorter than the session, it stops halfway — unless it loops. PySBaGen can find the best loop points and embed a metadata tag so it plays seamlessly.

**Note:** You can use **any audio format** supported by `ffmpeg` (MP3, WAV, FLAC, etc.) as input. However, the output will always be an **OGG** file because the `SBAGEN_LOOPER` tag is stored as a Vorbis Comment.

If the input is not already an OGG file, **ffmpeg** is required for the conversion. 

**Install ffmpeg:**
- **macOS:** `brew install ffmpeg`
- **Linux:** `sudo apt install ffmpeg` (or whatever is needed in your distro)
- **Windows:** `choco install ffmpeg`

**CLI:**

```bash
pysbagen make-loopable rain.ogg -o rain-loop.ogg --min-loop 20 --max-loop 90 --fade 2
```

This analyses the file, finds the best loop point (a segment where the start and end "match" spectrally), and writes a new OGG with the `SBAGEN_LOOPER` tag.

**Python:**

```python
from pysbagen.analysis.looper import find_loop_points, make_loopable

# Inspect candidates first
candidates = find_loop_points("rain.ogg", min_loop_s=20, max_loop_s=90)
for c in candidates[:3]:
    print(f"start={c.start_s:.1f}s  duration={c.duration_s:.1f}s  score={c.score:.4f}")
    print(f"  SBAGEN_LOOPER={c.tag(2.0)}")

# Write the tagged file
make_loopable("rain.ogg", "rain-loop.ogg", min_loop_s=20, fade_s=2.0)
```

Then use `rain-loop.ogg` with `-m`:

```bash
pysbagen -S -m rain-loop.ogg -W -L 1:00:00 -o session.wav first.sbg
```

---

## 9. 3D Soundscaping

Once you have a background file, you can go beyond flat stereo and place it at a specific position in 3D space using an HRTF. The binaural beats remain centred and unchanged; only the background (`-m`) is processed.

**Requires** `pip install pysbagen[audio]`. The MIT KEMAR HRTF dataset (~10 MB) downloads automatically on first use.

### The coordinate system

```
               elevation +90° (above)
                      |
    270° (left) ------+------ 90° (right)
                      |
               elevation -90° (below)

azimuth 0° = directly in front
```

### Fixed position

The simplest use is a fixed position for the background. Just add `--spatial-azimuth` (and optionally `--spatial-elevation`, `--spatial-distance`) to any command that uses `-m`:

```bash
# Rain 90° to the right, 2 m away
pysbagen -S -m rain.ogg \
  --spatial-azimuth 90 --spatial-distance 2 \
  -L 0:30 -W -o right.wav first.sbg

# Rain from overhead (60° up), 2 m
pysbagen -S -m rain.ogg \
  --spatial-azimuth 0 --spatial-elevation 60 --spatial-distance 2 \
  -L 0:30 -W -o dome.wav first.sbg
```

In Python:

```python
from pysbagen import Player, SoundscapeConfig

sc = SoundscapeConfig(azimuth=90, elevation=0, distance=2.0)
Player("first.sbg", mix="rain.ogg", soundscape=sc).render("right.wav", duration_s=1800)
```

### Animated trajectory

`--spatial-trajectory` lets the background move through a path over time. The format is `<time_s>s:<azimuth>,<elevation>,<distance>` separated by spaces:

```bash
# Background slowly orbits over 10 minutes
pysbagen -S -m rain.ogg \
  --spatial-trajectory "0s:0,0,2 150s:90,0,2 300s:180,0,2 450s:270,0,2 600s:0,0,2" \
  -L 10:00 -W -o orbit.wav first.sbg
```

In Python, pass a list of `(time_s, azimuth, elevation, distance)` tuples:

```python
from pysbagen import Player, SoundscapeConfig

sc = SoundscapeConfig(trajectory=[
    (0,   0,   0, 2.0),   # front
    (150, 90,  0, 2.0),   # right
    (300, 180, 0, 2.0),   # behind
    (450, 270, 0, 2.0),   # left
    (600, 0,   0, 2.0),   # front again
])
Player("first.sbg", mix="rain.ogg", soundscape=sc).render("orbit.wav", duration_s=600)
```

### A few profiles worth trying

| Effect | Key settings |
|--------|-------------|
| Rain from above | `azimuth=0, elevation=60, distance=2` |
| Distant forest behind | `azimuth=180, elevation=-5, distance=4` |
| Intimate overhead | `azimuth=0, elevation=80, distance=0.8` |
| Slow orbit | trajectory: front → right → back → left → front |
| Receding distance | trajectory: `(0, 0, 0, 1.0)` → `(300, 0, 0, 6.0)` |

See [3D Soundscaping in the CLI Reference](../user-guide/cli.md#3d-soundscaping) for the full set of profiles and trajectory presets, and [SoundscapeConfig in the API Reference](../api/reference.md#soundscapeconfig) for all parameters.

---

## 11. Putting It All Together

Here's a complete 1-hour meditation session — bell cue, ease into alpha, drop to theta, return gently to alpha, then out:

```
## 1-Hour Meditation Session
## Background: rain-loop.ogg
-S
-L 1:00:00
-m rain-loop.ogg

# ── Tone-set definitions ──────────────────────────────────────────
bells:  100+7/5
start:  mix/120 100+10/2.4 pink/6
alpha:  mix/120 100+10/2.4 pink/6
theta:  mix/120 100+6/2.4  pink/6
deep:   mix/120 100+4/2.4  pink/6
return: mix/120 100+8/2.4  pink/6
out:    -

# ── Session timeline ─────────────────────────────────────────────
#
# 0:00 – Brief introductory bell, then fade into alpha
NOW         <> bells
NOW+0:01    -- start

# 0:05 – Settle into alpha
NOW+0:05    -- alpha

# 0:15 – Begin descent to theta
NOW+0:15    -- theta

# 0:30 – Deepen to low theta
NOW+0:30    -- deep

# 0:45 – Begin gentle return
NOW+0:45    -- return

# 0:55 – Return to alpha for final minutes
NOW+0:55    -- alpha

# 1:00 – Fade to silence
NOW+1:00    <> out
```

Render it:

```bash
pysbagen -W -o meditation-1h.wav meditation.sbg
```

Quick preview at 60× speed (renders the full hour in ~1 minute):

```bash
pysbagen -q 60 -W -o preview.wav meditation.sbg
```

---

## 12. Tips

### Amplitude Balancing

- Keep the total under 100 to avoid clipping
- `mix/N` values above 100 are valid — they boost a quiet background
- Use `analyze_background()` instead of guessing
- A rough starting point for nature backgrounds: `mix/80 pink/10 binaural/6`

### Binaural Amplitude Tuning

`analyze_background()` gives you two knobs for binaural amplitude:

- `--binaural-margin` (default: 12 dB) — the floor. How far above the background noise the tone needs to be to register. Raise it if the binaural feels absent.
- `--binaural-ceiling` (default: 20 dB below mix) — the ceiling. The maximum the binaural can be below the overall background. Lower this value if the tones feel too quiet or masked; raise it if they feel intrusive.

The psychoacoustic optimizer (`--profile`, `--gear`) applies within this window — it shapes which carriers get more or less of the available headroom, but it can't push any carrier above the ceiling.

### Carrier Frequency

- 100 Hz is the standard — it sits where headphones reproduce well and most listeners find comfortable
- Lower (80–120 Hz) works well for sleep and deep meditation
- Higher (200–300 Hz) is sometimes preferred for alertness
- The "beat" is only the difference frequency — the carrier isn't the entrainment mechanism

### Fade Modes

| Mode | When to use |
|------|-------------|
| `<>` (hard break) | Sharp events — bells, sudden transitions |
| `--` (smooth, default) | Normal transitions; PySBaGen interpolates linearly |
| `==` (cross-fade) | Overlap two tone-sets during transition |
| `->` (slide) | Full period leading up to the line slides to the new state |

### Testing Efficiently

Use `-q` to compress time:

```bash
# 1 hour renders in ~36 seconds
pysbagen -q 100 -W -L 1:00:00 -o preview.wav session.sbg
```

Same in Python:

```python
audio = pysbagen.to_array("session.sbg", duration_s=3600, quick=100)
# 36s of audio instead of 1h; transitions are visible but timing is compressed
```

### Headphones Required

Binaural beats need stereo headphones. The left and right channels play slightly different frequencies — your brain hears the difference as a beat. On speakers, they mix in the air and the effect is lost.
