# Getting Started with PySBaGen

This tutorial takes you from installation to a complete, polished 1-hour meditation session. Each section builds on the one before it, so read them in order the first time through.

---

## 1. Installation

Install the base package for rendering and CLI use:

```bash
pip install pysbagen
```

If you want to play audio to a device, read OGG/MP3 background files, or use the analysis tools, you'll need the `audio` extra:

```bash
pip install pysbagen[audio]
```

Verify the installation:

```bash
pysbagen --help
```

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

The `-S` flag tells PySBaGen to start from the beginning of the sequence (rather than syncing to the current clock time), and `-W` enables WAV output.

---

## 3. Immediate Mode

If you want to experiment with custom voice specs without writing a file, use `-i`:

```bash
pysbagen -i "100+7/60 pink/5"
```

This plays a binaural beat (100 Hz carrier, 7 Hz beat, 60% amplitude) mixed with a small amount of pink noise (5% amplitude), indefinitely.

The spec format is `carrier+beat/amplitude`. Multiple voices are separated by spaces:

```bash
# Two binaural beats + pink noise
pysbagen -i "100+7/30 200+4/20 pink/15" -L 0:30

# Background-style pink noise only
pysbagen -i "pink/60" -L 0:30
```

Render a quick clip to hear what a spec sounds like:

```bash
pysbagen -S -i "100+7/60 pink/5" -W -L 0:10 -o test.wav
```

---

## 4. Your First .sbg File

A `.sbg` file lets you schedule transitions between tone states over time. Create a file called `first.sbg`:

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

Here's what's going on:

- `## My first PySBaGen session` — a user-visible comment
- `-S` and `-L 0:05:00` — embedded options: start from the beginning, stop after 5 minutes
- `relax:`, `alpha:`, etc. — tone-set definitions; each names a combination of voices
- `NOW` — the current time when playback begins
- `NOW+0:01` — one minute after playback begins
- `<>` — hard cut (instant switch); `--` — smooth fade (linear interpolation)

Play it:

```bash
pysbagen first.sbg
```

Render it:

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

To render to WAV with the background included:

```bash
pysbagen -S -m rain.ogg -W -L 0:05:00 -o first-with-rain.wav first.sbg
```

You can also embed the `-m` option inside the `.sbg` file itself:

```
## My first PySBaGen session
-S
-L 0:05:00
-m rain.ogg

# ... tone sets and timeline below
```

The `mix/amp` voice type controls how loudly the background is played. Use `analyze_background()` (see section 7) to choose the right level automatically.

---

## 6. Python Notebook Workflow

`to_array()` renders a session into a NumPy array, which is ideal for inspection in Jupyter notebooks.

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

You can also build sessions from strings, which is handy for interactive notebooks:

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

When you mix a background file, you'll want to choose amplitudes that balance the binaural beat against the background. Too loud and the binaural beat gets masked; too quiet and it sounds thin.

`analyze_background()` measures your background file and returns a proposal:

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

---

## 8. Making a Loopable OGG

If your background file is shorter than your session, it'll stop playing partway through — unless it loops. PySBaGen can embed a loop point tag into an OGG file so it loops seamlessly.

**From the CLI:**

```bash
pysbagen make-loopable rain.ogg -o rain-loop.ogg --min-loop 20 --max-loop 90 --fade 2
```

This analyses `rain.ogg`, finds the best loop point (a segment of 20–90 seconds with minimal spectral discontinuity), and writes `rain-loop.ogg` with the `SBAGEN_LOOPER` tag embedded.

**From Python:**

```python
from pysbagen.analysis.looper import find_loop_points, make_loopable

# Inspect candidates before committing
candidates = find_loop_points("rain.ogg", min_loop_s=20, max_loop_s=90)
for c in candidates[:3]:
    print(f"start={c.start_s:.1f}s  duration={c.duration_s:.1f}s  score={c.score:.4f}")
    print(f"  SBAGEN_LOOPER={c.tag(2.0)}")

# Write the tagged file
make_loopable("rain.ogg", "rain-loop.ogg", min_loop_s=20, fade_s=2.0)
```

Now use `rain-loop.ogg` wherever you would use `rain.ogg`:

```bash
pysbagen -S -m rain-loop.ogg -W -L 1:00:00 -o session.wav first.sbg
```

---

## 9. Full Example: A 1-Hour Meditation Session

Here's a complete `.sbg` file for a 1-hour session. It starts with a short bell cue, eases into relaxed alpha, drops to theta for a deep meditation phase, then gently returns to alpha before silence.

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

Quick-render a preview at 60× speed (~1 minute to render the full hour):

```bash
pysbagen -q 60 -W -o preview.wav meditation.sbg
```

---

## 10. Tips

### Amplitude Balancing

- The sum of all voice amplitudes in a tone-set shouldn't exceed 100 to avoid clipping
- `mix/N` values above 100 are valid — they boost a quiet background file
- Use `analyze_background()` rather than guessing; it accounts for the background's actual RMS level
- A good starting heuristic without analysis: `mix/80 pink/10 binaural/6` for a nature background

### Carrier Frequency Selection

- 100 Hz is the standard carrier; it sits in a range that headphones reproduce accurately and that most listeners find comfortable
- Lower carriers (80–120 Hz) work well for sleep and deep meditation
- Higher carriers (200–300 Hz) are sometimes preferred for alertness protocols
- The perceived "beat" is the difference frequency only; the carrier itself isn't the entrainment mechanism

### Fade Modes

| Mode | When to use |
|------|-------------|
| `<>` (hard break) | Sharp events — bells, sudden transitions |
| `--` (smooth, default) | Normal transitions between tone-sets; PySBaGen interpolates voices linearly |
| `==` (cross-fade) | Overlap two tone-sets during the transition |
| `->` (slide) | Let the full period preceding the line be a smooth slide to the new state |

### Testing Efficiently

Use `-q MULT` to compress time during development:

```bash
# Preview a 1-hour session in ~36 seconds
pysbagen -q 100 -W -L 1:00:00 -o preview.wav session.sbg
```

This is also useful in Python:

```python
audio = pysbagen.to_array("session.sbg", duration_s=3600, quick=100)
# Produces ~36s of audio instead of 1h; transitions are visible but timing is compressed
```

### Headphones Required

Binaural beats only work with stereo headphones. The left and right channels play slightly different frequencies, and your brain perceives the difference as a beat. On speakers, the channels mix in air and the effect is lost.
