# PySBaGen Documentation

## Contents

### Getting Started
- [Tutorial: Getting Started](tutorials/getting-started.md) - Quick introduction to PySBaGen

### User Guide
- [Voice Types Reference](user-guide/voices.md) - Complete guide to all 8 voice types
- [CLI Reference](user-guide/cli.md) - Full command-line interface documentation

### API Reference
- [Python API Reference](api/reference.md) - Complete Python API documentation

## Quick Links

| Topic | Description |
|--------|-------------|
| [Voices](user-guide/voices.md) | Binaural, pink noise, bell, spin, mix |
| [CLI](user-guide/cli.md) | Command-line options |
| [API](api/reference.md) | Python classes and methods |

## Quick Examples

### CLI

```bash
# Play alpha state
pysbagen -p alpha

# Generate 30 min session
pysbagen -p theta -L 0:30 -W -o session.wav

# Sleep drop
pysbagen -p drop 02a -L 8:00:00 -W -o sleep.wav
```

### Python API

```python
from pysbagen import Sequence, Timeline, Voice, Period
from pysbagen.clock import FixedClock
from pysbagen.output import WavOutput

# Create binaural beat
voice = Voice.binaural(carrier=200, beat=10, amp_percent=100)
period = Period(start_time=0, end_time=600000, v0=[voice], v1=[voice])

# Generate audio
sequence = Sequence(periods=[period])
timeline = Timeline(sequence, FixedClock(0))
output = WavOutput("session.wav", 44100)
timeline.play(output, duration_ms=600000)
```

## Voice Types

| Type | Description |
|------|-------------|
| OFF | Silence |
| BINAURAL | Binaural beat tone |
| PINK_NOISE | Pink noise |
| BELL | Decaying sine wave |
| SPIN | Spinning pink noise |
| MIX | External audio mix |
| MIX_SPIN | Mix with spin |
| MIX_BEAT | Mix with beat |

## Brainwave Presets

| Preset | Frequency | Effect |
|--------|-----------|--------|
| delta | 2 Hz | Deep sleep |
| theta | 6 Hz | Meditation |
| alpha | 10 Hz | Relaxation |
| beta | 18 Hz | Focus |
| gamma | 40 Hz | Peak cognition |
