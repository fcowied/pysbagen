# Voice Types Reference

PySBaGen gives you eight building blocks — different ways to make sound. Here's what each one does and when you'd use it.

## The Eight Voice Types

| Type | What it does |
|------|-------------|
| OFF | Silence |
| BINAURAL | Two tones, one per ear — your brain hears the difference as a beat |
| PINK_NOISE | That warm, rain-like sound with natural spectral rolloff |
| BELL | A tone that rings and fades — good for cues |
| SPIN | Pink noise that pans left-to-right in stereo |
| MIX | Your background audio (from `-m`) |
| MIX_SPIN | Background + spin effect |
| MIX_BEAT | Background + binaural overlay | |

## OFF (Type 0)

Silence. No sound is produced. Used as placeholder or to create silence between periods.

```python
voice = Voice.off()
```

**Characteristics:**
- Produces complete silence
- Useful for creating gaps in sequences
- Can be used for unused channels (up to 16 supported)

## BINAURAL (Type 1)

Binaural beat tone. Plays a different frequency in each ear, creating a perceived "beat" at the difference frequency.

### How It Works

```
Left ear frequency:  carrier + beat/2 Hz
Right ear frequency: carrier - beat/2 Hz
Beat frequency:      |beat| Hz
```

**Example:**
```python
from pysbagen.core.voice_spec import Voice

# 200 Hz center, +10 Hz spacing: 205 Hz left, 195 Hz right.
voice = Voice.binaural(carrier=200, beat=10, amp_percent=100)
```

With `beat=-10`, the left channel gets 195 Hz and the right gets 205 Hz.
Both settings give a 10 Hz difference. Check each channel separately to catch a stereo swap.

<details>
<summary>Expected channels for the +10 Hz example (Turtle)</summary>

To compare the settings with another generator, save this [SSTIM](https://w3id.org/sstim/exposure)
example as `stereo.ttl`. It assumes ordinary stereo headphones with the left channel routed to the left ear.

```turtle
@prefix ex: <https://w3id.org/sstim/exposure#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

<#left> a ex:StimulusChannel ; rdfs:label "Left" ;
    ex:hasBodyPlacement ex:placementEarLeft ; ex:hasCarrierFrequencyHz 205.0 ;
    ex:deliveryMedium ex:mediumAirConductedSound ; ex:perceivedModality ex:modalityAuditory .
<#right> a ex:StimulusChannel ; rdfs:label "Right" ;
    ex:hasBodyPlacement ex:placementEarRight ; ex:hasCarrierFrequencyHz 195.0 ;
    ex:deliveryMedium ex:mediumAirConductedSound ; ex:perceivedModality ex:modalityAuditory .
```

</details>

### Brainwave Frequency Bands

| Band | Frequency | Effect |
|------|-----------|--------|
| Delta | 0.5-4 Hz | Deep sleep |
| Theta | 4-8 Hz | Drowsiness, meditation |
| Alpha | 8-13 Hz | Relaxation, calm |
| Beta | 14-30 Hz | Focus, alertness |
| Gamma | 30-100 Hz | Cognition, peak awareness |

### Carrier Frequency Considerations

- **200-400 Hz**: Most commonly used, natural-sounding
- **100-200 Hz**: Richer, more bass-like
- **400+ Hz**: More clinical, less effective for some users

## PINK_NOISE (Type 2)

Pink noise using the Voss-McCartney algorithm. Has equal energy per octave, making it sound more natural than white noise.

### Characteristics

- Frequency distribution: Equal energy per octave (1/f)
- Sound quality: Like rain, wind, or distant ocean
- psychoacoustic properties: Natural, non-intrusive

```python
# Full amplitude pink noise
voice = Voice.pink_noise(amp_percent=100)

# Half amplitude
voice = Voice.pink_noise(amp_percent=50)
```

### Uses

- Background noise masking
- Sleep aid
- Tinnitus masking
- Focus enhancement
- Natural ambient sound

## BELL (Type 3)

Decaying sine wave tone. Triggers when entering a new period, then decays exponentially.

### How It Works

1. Bell is silent until a period starts
2. On period entry, bell triggers at full amplitude
3. Amplitude decays by ~10% every 50ms
4. Bell becomes inaudible after several seconds

```python
# Bell at 1000Hz, full amplitude
voice = Voice.bell(freq=1000, amp_percent=100)
```

### Bell Parameters

| Parameter | Description | Typical Values |
|-----------|-------------|----------------|
| freq | Frequency in Hz | 440-2000 Hz |
| amp | Amplitude % | 50-100% |

### Uses

- Hourly chimes
- Period markers
- Gentle notifications
- Rhythm cues

## SPIN (Type 4)

Spinning pink noise. Creates a rotating stereo effect by modulating pink noise between left and right channels.

### How It Works

```
width_us: Sweep width in microseconds (determines stereo spread)
freq: Spin frequency in Hz (rotation speed)
```

```python
# Slow spin with wide stereo field
voice = Voice.spin(width_us=200, freq=0.3, amp_percent=100)

# Fast spin with narrow field
voice = Voice.spin(width_us=50, freq=2.0, amp_percent=80)
```

### Parameter Details

| Parameter | Range | Effect |
|-----------|-------|--------|
| width_us | 0-500 μs | Larger = wider stereo image |
| freq | 0.1-10 Hz | Faster = more rotation |

### Uses

- Whirling/whispering effects
- Spatial audio experiences
- Dynamic panning
- Nature sounds (wind, water)

## MIX (Type 5)

External audio mix. Passes through audio from the `-m` input channel.

```python
# Mix at full volume
voice = Voice.mix(amp_percent=100)

# Mix at half volume
voice = Voice.mix(amp_percent=50)
```

### Requirements

Must use `-m` or `-M` option to provide audio input.

### Uses

- Volume control for background music
- Ducking external audio with binaural beats
- Combining generated audio with ambient sounds

## MIX_SPIN (Type 6)

Mix with spin effect applied. External audio is processed with stereo rotation.

```python
# Spin-mixed audio
voice = Voice(typ=VoiceType.MIX_SPIN, amp=4096, carr=100, res=0.5)
```

## MIX_BEAT (Type 7)

Mix with beat effect. External audio is modulated with a binaural beat overlay.

```python
# Beat-mixed audio
voice = Voice(typ=VoiceType.MIX_BEAT, amp=4096, carr=200, res=10)
```

## Voice Interpolation

Voices can be interpolated over time within a period:

```python
# Start with alpha, transition to theta
alpha = Voice.binaural(carrier=200, beat=10, amp_percent=100)
theta = Voice.binaural(carrier=200, beat=6, amp_percent=100)

period = Period(
    start_time=0,
    end_time=300000,  # 5 minutes
    v0=[alpha],       # Start
    v1=[theta],       # End
)
```

The `t` parameter (0.0 to 1.0) controls interpolation:

```python
interpolated = alpha.interpolate_to(theta, t=0.5)
```

All voice properties (carrier, beat, amplitude) are linearly interpolated.

## Amplitude Scale

Internal amplitude scale: 0-4096

| Percentage | Internal Value | Use Case |
|-----------|----------------|----------|
| 100% | 4096 | Full volume |
| 50% | 2048 | Background |
| 25% | 1024 | Subtle |
| 10% | 410 | Very quiet |

## Complete Example

```python
from pysbagen import Voice, VoiceType, Period, Sequence, Timeline
from pysbagen.clock import FixedClock

# Create multiple voices
binaural = Voice.binaural(carrier=200, beat=10, amp_percent=100)
noise = Voice.pink_noise(amp_percent=30)
bell = Voice.bell(freq=440, amp_percent=50)
silence = Voice.off()

# Mix binaural with pink noise
mixed = [binaural, noise, silence, silence, silence, silence, silence, silence]

# Create periods
period1 = Period(start_time=0, end_time=300000, v0=mixed, v1=mixed)
period2 = Period(start_time=300000, end_time=600000, v0=[bell], v1=[silence])

sequence = Sequence(periods=[period1, period2])
clock = FixedClock(0)
timeline = Timeline(sequence, clock)
```
