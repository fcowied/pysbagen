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

**Place the background in 3D space** → see [3D Soundscaping](#3d-soundscaping) below, or the full reference in [CLI Reference](user-guide/cli.md#3d-soundscaping) and [API Reference](api/reference.md#soundscapeconfig)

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

# Place rain 90° to the right, 2 metres away
pysbagen -S -m rain.ogg --spatial-azimuth 90 --spatial-distance 2 \
    -L 0:30 -W -o session.wav session.sbg

# Rain slowly rotating around your head over 10 minutes
pysbagen -S -m rain.ogg \
    --spatial-trajectory "0s:0,0,2 150s:90,0,2 300s:180,0,2 450s:270,0,2 600s:0,0,2" \
    -L 10:00 -W -o orbit.wav session.sbg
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

---

## 3D Soundscaping

PySBaGen can spatialise the background audio (`-m FILE`) using a real Head-Related Transfer Function (HRTF) — the same technique used in spatial audio headphones. The binaural beats are left untouched; only the background is processed.

The result is that instead of rain (or any background) sitting in a flat stereo field, it can come from a specific point in 3D space: to your right, above you, behind and far away, or moving through a trajectory as the session progresses.

**Requires** `pip install pysbagen[audio]`. The MIT KEMAR HRTF dataset (~10 MB) is downloaded automatically on first use and cached in `~/.cache/pysbagen/hrtf/`.

### Coordinate system

```
               elevation +90° (above)
                      |
                      |
    270° (left) ------+------ 90° (right)   ← azimuth
                      |
                      |
               elevation -90° (below)

azimuth 0° = directly in front of you (default)
distance in metres; gain scales as 1/r
```

### Fixed positions

| Profile | `azimuth` | `elevation` | `distance` | Character |
|---------|-----------|-------------|------------|-----------|
| Reference (flat stereo) | 0 | 0 | 1 | Neutral; effectively no spatial processing |
| Right of field | 90 | 0 | 1.5 | Nature to the right, wide stereo |
| Dome — rain from above | 0 | 60 | 2 | Precipitation falling from overhead |
| Distant behind | 180 | -5 | 4 | Background far away, very open feel |
| Intimate overhead | 0 | 80 | 0.8 | Close and enveloping — cocoon / sleep |

### Trajectory presets

| Name | `--spatial-trajectory` snippet | Character |
|------|-------------------------------|-----------|
| Slow orbit (10 min) | `0s:0,0,2 150s:90,0,2 300s:180,0,2 450s:270,0,2 600s:0,0,2` | Full rotation, very meditative |
| Pendulum (left–right) | `0s:270,0,2 60s:0,0,2 120s:90,0,2 180s:0,0,2 240s:270,0,2` | Gentle swing, hypnotic |
| Receding into distance | `0s:0,0,1 300s:0,0,6` | Begins close, drifts far away |
| Descending from above | `0s:0,60,2 600s:0,0,2` | Starts overhead, settles to horizon |
| Wandering (organic) | `0s:0,0,2 90s:45,20,1.5 180s:180,10,3 270s:270,-10,2 360s:0,0,2` | Irregular, exploratory |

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
