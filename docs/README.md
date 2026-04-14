# PySBaGen Documentation

Start here if you're new to PySBaGen. This page points you to the right docs and gives you a taste of what's possible.

---

## What Do You Want to Do?

**Play something right now** → run a preset from the CLI

```bash
pysbagen -p alpha
```

**Build a custom session** → read the [Getting Started](tutorials/getting-started.md) tutorial

**Learn about voice types** → check the [Voice Types Reference](user-guide/voices.md)

**Deep dive on the CLI** → see the [CLI Reference](user-guide/cli.md)

**Balance binaural levels against a background file** → `analyze-bg` and `apply-bg-levels` in the [CLI Reference](user-guide/cli.md) — add `--profile` to weight by session intent

**Python API details** → browse the [Python API Reference](api/reference.md)

---

## Quick Examples

### From the CLI

```bash
# Play alpha state for 30 seconds
pysbagen -p alpha -L 0:30

# Render a 30-minute theta session to WAV
pysbagen -p theta -L 0:30 -W -o session.wav

# Sleep drop — 8 hours of decreasing frequency
pysbagen -p drop 02a -L 8:00:00 -W -o sleep.wav

# Apply balanced levels with a healing profile for AirPods
pysbagen apply-bg-levels rain.ogg session.sbg \
    --carriers 100,200 --profile healing --gear airpods \
    -o session-adjusted.sbg
```

### From Python

```python
import pysbagen

# Render to a numpy array (great for Jupyter)
audio = pysbagen.to_array("session.sbg", duration_s=300, quick=100)
# audio.shape == (1323000, 2) — float32, stereo

# Or directly to a file
pysbagen.render("session.sbg", "output.wav", duration_s=3600)

# Build a session in code
player = pysbagen.Player.from_string("""
relax: 100+10/40 pink/20
0:00 relax
0:30 off
""")
player.render("quick.wav", duration_s=1800)
```

---

## The Voice Types

PySBaGen gives you eight building blocks to work with:

| Type | What it does |
|------|---------------|
| OFF | Silence |
| BINAURAL | Two tones, one per ear — your brain hears the difference as a beat |
| PINK_NOISE | That warm, rain-like sound with natural spectral rolloff |
| BELL | A short tone that rings and fades — good for cues |
| SPIN | Pink noise that pans left-to-right in stereo |
| MIX | Your background audio (from `-m`) |
| MIX_SPIN | Background + spin effect |
| MIX_BEAT | Background + binaural overlay |

---

## The Brainwave Presets

All presets use a 100 Hz carrier — that's the standard. The beat frequency is what matters:

| Preset | Beat | When to use it |
|--------|------|----------------|
| delta | 2 Hz | Deep, dreamless sleep |
| theta | 6 Hz | Drowsy, meditative |
| alpha | 10 Hz | Relaxed, eyes-closed |
| beta | 18 Hz | Alert, focused |
| gamma | 40 Hz |Peak cognition |

Try one: `pysbagen -p theta -L 0:30`
