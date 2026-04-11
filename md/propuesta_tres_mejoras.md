# Propuesta: Tres Mejoras de Audio

---

## A) Pink Noise: Port exacto del algoritmo C (`noise2()`)

### Diagnóstico

| Implementación | Slope espectral | Rango tras >>NS_ADJ |
|----------------|----------------|---------------------|
| Python actual (Voss 8 bandas) | -0.707 | ±524287 (incorrecto) |
| C `noise2()` (9 bandas con inc) | **-0.480** | ±~16000 |
| Pink noise ideal | -0.500 | — |

La Python actual es **demasiado oscura** (slope -0.71 vs -0.48 ideal), porque Voss-McCartney simple tiende al ruido marrón. El algoritmo C usa una variante con `inc` (interpolación entre muestras aleatorias) que suaviza el espectro y lo acerca al 1/f ideal.

También la amplitud de salida del C es distinta: el output de `noise2()` es `tot >> NS_ADJ` (NS_ADJ=12), produciendo ±~16000, NO ±ST_AMP (524287). El uso correcto en C es `ch->amp * noise_buf[...]` donde `noise_buf` ya contiene los valores escalados.

### Fix: portar `noise2()` exactamente

```python
# En _core/pink_noise.py — reemplazar completamente PinkNoiseGenerator

NS_BANDS = 9
NS_ADJ   = 12
ST_AMP   = 0x7FFFF           # 524287
NS_AMP   = ST_AMP << NS_ADJ  # ~2.147e9
BAND_CONTRIB = NS_AMP // 65535 // (NS_BANDS + 1)
RAND_MULT = 75

class PinkNoiseGenerator:
    def __init__(self, seed: int = 2):
        self._seed = seed
        self._val  = [0] * NS_BANDS   # ntbl[i].val
        self._inc  = [0] * NS_BANDS   # ntbl[i].inc
        self._off  = 0                 # nt_off

    def _zrand(self) -> int:
        self._seed = self._seed * RAND_MULT % 131074
        return self._seed - 65535      # range [-65535, 65536]

    def next_sample(self) -> int:
        tot = self._zrand() * BAND_CONTRIB
        off = self._off
        self._off += 1
        cnt = 1
        i = 0
        while (cnt & off) and i < NS_BANDS:
            val = self._zrand() * BAND_CONTRIB
            self._inc[i] = (val - self._val[i]) // cnt
            self._val[i] += self._inc[i]
            tot += self._val[i]
            cnt <<= 1
            i += 1
        while i < NS_BANDS:
            self._val[i] += self._inc[i]
            tot += self._val[i]
            i += 1
        return tot >> NS_ADJ  # range ±~16000

    def generate_block(self, n: int) -> np.ndarray:
        return np.array([self.next_sample() for _ in range(n)], dtype=np.int64)
```

**Impacto en `timeline.py`**: el rango de salida cambia de ±524287 a ±~16000. La fórmula `amps * noise_block` en `generate_chunk()` produce valores menores → el pink noise subirá o bajará de volumen. **No hay que tocar `timeline.py`** — la variación de amplitud se ajusta en el archivo `.sbg` con `pink/N`. El comportamiento será idéntico al C.

**Tests**: actualizar `test_pink_noise.py` para validar slope espectral ~-0.5 ± 0.1.

---

## B) Análisis de fondo: propuesta de amplitudes equilibradas

### Objetivo

Dado un archivo de fondo (OGG/MP3/WAV) y un conjunto de voces binaural/pink/spin, proponer valores de amplitud (`mix/N`, `pink/N`, `binaural/N`) que resulten en:
1. El fondo (mix) audible y agradable
2. El pink noise complementario al espectro del fondo
3. Los binaurales **audibles pero sutiles** — suficiente para inducir entrainment sin distraer conscientemente (típicamente -20 a -30 dB bajo el mix)

El análisis debe funcionar para **cualquier tipo de audio de fondo**: sonidos naturales (olas, lluvia, bosque), ruido broadband (ventilador, aire acondicionado), música rítmica, música tonal, o ambient/drone.

### Clasificación de tipo de audio

```python
def classify_audio(y_mono: np.ndarray, sr: int) -> str:
    """
    Clasifica el tipo de audio para adaptar las heurísticas de balance.

    Retorna uno de:
      'nature_noise'    — periódico natural (olas, lluvia, viento)
      'broadband_noise' — ruido plano sin periodicidad (ventilador, AC)
      'music_rhythmic'  — música con beat definido (electrónica, percusión)
      'music_tonal'     — música sin beat marcado (ambient, drone, clásica)
      'ambient'         — capas mixtas sin clasificación clara

    Métricas usadas:
      - spectral_flatness: cercano a 1.0 → ruido; cercano a 0.0 → tonal
      - period_strength: autocorrelación máxima normalizada
        > 0.15 con período < 8s → periódico (nature/music)
        periodo + spectral centroid bajo → nature_noise
        periodo + centroid alto → music_rhythmic
      - spectral_centroid: < 1500Hz → grave/oscuro, > 3000Hz → brillante
    """
```

### Análisis del audio de fondo

```python
class BackgroundAnalyzer:
    def analyze(self, path: str) -> BackgroundProfile:
        """
        1. Leer archivo (OGG/MP3/WAV via soundfile)
        2. Medir:
           a. RMS global (dBFS)
           b. Peak level (dBFS) — para headroom
           c. Espectro por bandas: sub-bass (<80Hz), bass (80-300Hz),
              mid (300-2kHz), hi-mid (2-6kHz), air (>6kHz)
              (usando scipy.signal.welch, ventanas de 4096)
           d. Dinámica: percentil 10 vs 90 de RMS por ventanas de 500ms
              (indica si el fondo tiene silencios frecuentes)
           e. Tipo de audio: classify_audio() → nature_noise / broadband_noise /
              music_rhythmic / music_tonal / ambient
           f. Período natural (si aplica): autocorrelación para detect_period()
        3. Retornar BackgroundProfile con todos estos valores
        """

    def propose_amplitudes(self, profile: BackgroundProfile,
                           voices: List[VoiceSpec]) -> AmplitudeProposal:
        """
        Reglas de balance adaptadas al tipo de audio:

        MIX (fondo):
          - Target: -12 dBFS en el output final con mezcla completa
          - mix_amp = target_rms / profile.rms_overall * 100
          - Clamped a [30, 150] para evitar distorsión o inaudibilidad

        PINK NOISE (por tipo):
          - nature_noise rico en graves (centroid < 800Hz):
              pink_amp = mix_amp * 0.05  (~-26dB) — complementa frecuencias altas
          - nature_noise o broadband mid-heavy:
              pink_amp = mix_amp * 0.02  (~-34dB) — apenas perceptible
          - music_rhythmic o music_tonal:
              pink_amp = mix_amp * 0.01  (~-40dB) — prácticamente inaudible
          - ambient: pink_amp = mix_amp * 0.03  (~-30dB)
          - Propósito: relleno de espectro, no protagonismo

        BINAURAL (por tipo):
          - Para inducción de entrainment: -20 a -30 dB bajo el mix
          - Punto de partida: binaural_amp = mix_amp * 0.02
          - music_rhythmic: aumentar al 0.03 (el ritmo enmascara más)
          - nature_noise con mucha energía grave: aumentar al 0.025
          - broadband_noise: mantener 0.02 (enmascaramiento uniforme)
          - music_tonal / ambient: bajar al 0.01 (fondo más silencioso)

        SPECTRAL MASKING CHECK:
          - Para cada carrier binaural, medir PSD del fondo en carrier ± 100Hz
          - Si PSD del fondo > -20dBFS en esa banda: aumentar binaural_amp 50%
          - Log warning indicando la banda problemática y el carrier afectado
          - Aplica a cualquier frecuencia carrier (no solo bajos)

        Output: dict con 'mix': float, 'pink': float, 'binaural': float
        + texto explicativo con tipo detectado y razonamiento
        """
```

### Interface de usuario

```bash
python -m pysbagen analyze-bg background.ogg --carriers 52.5,105,210
python -m pysbagen analyze-bg rain.ogg --carriers 10,40
python -m pysbagen analyze-bg piano-ambient.mp3 --carriers 7,14,28
```

Output ejemplo (nature_noise — olas):
```
Background: background.ogg
  Type: nature_noise (periodicity=4.2s, centroid=420Hz)
  RMS: -32.6 dBFS, Peak: -10.2 dBFS
  Spectrum: 91% sub-bass/bass, dominante <300Hz

Amplitudes propuestas:
  mix/98       # fondo a -12 dBFS objetivo
  pink/4.9     # complemento espectral altas frecuencias (-26dB bajo mix)
  binaural/2.5 # binaurales (-32dB bajo mix)

Nota: carrier 52.5Hz cae en banda de alta energía del fondo (sub-bass, -8dBFS).
      binaural_amp aumentado 50% por enmascaramiento espectral.
      Ajustar a binaural/1.8 si se perciben como distracción.
```

Output ejemplo (music_tonal — ambient drone):
```
Background: piano-ambient.mp3
  Type: music_tonal (spectral_flatness=0.004, no periodicity detected)
  RMS: -18.3 dBFS, Peak: -4.1 dBFS

Amplitudes propuestas:
  mix/62       # fondo a -12 dBFS objetivo
  pink/0.6     # mínimo, fondo ya cubre espectro (~-40dB bajo mix)
  binaural/0.6 # binaurales sutiles (-40dB bajo mix)

Nota: fondo tonal denso — los binaurales competirán con armónicos.
      Verificar audibilidad con reproducción real.
```

### Implementación

- **Nuevo archivo**: `pysbagen/analysis/background.py`
- **Nuevo subcomando CLI**: `analyze-bg` en `cli/main.py`
- **Dependencias**: solo `scipy` + `soundfile` (ya disponibles)
- **Sin ML**: reglas heurísticas basadas en acústica, predecibles y auditables

---

## C) Conversión de Audio a "Loopable"

### Objetivo

Encontrar automáticamente puntos de loop (start, end) en un archivo OGG tal que:
1. La transición end→start sea imperceptible al oído
2. El loop tenga una duración razonable (evitar loops muy cortos o muy largos)
3. Exportar el OGG con el tag `SBAGEN_LOOPER` en el formato exacto que `OggLooper` espera

El algoritmo debe funcionar para **cualquier tipo de audio**: sonidos naturales periódicos (olas, lluvia), ruido broadband (ventilador), música con BPM definido, drones/ambient sin periodicidad.

### Formato de tag (crítico)

El parser de `OggLooper._parse_looper_spec()` lee tokens del tipo `x{valor}` donde el valor se detiene al primer carácter no numérico (incluyendo `-`). El formato correcto es:

```
SBAGEN_LOOPER=d{start_s} s{duration_s} f{fade_s}
```

Ejemplos válidos:
```
SBAGEN_LOOPER=d12.8 s32.4 f2.0
SBAGEN_LOOPER=d0 s45.0 f3.0
```

Donde `start_s` = tiempo de inicio del loop, `duration_s` = duración del loop, `fade_s` = duración del crossfade.

El tag se escribe con `vorbiscomment` (disponible en el sistema) o `ffmpeg`:
```bash
vorbiscomment -a -t "SBAGEN_LOOPER=d12.8 s32.4 f2.0" input.ogg output.ogg
```

### Algoritmo de detección de loop points

```
1. PREPROCESO
   - Leer audio, convertir a mono normalizado
   - Calcular RMS en ventanas de 50ms
   - Clasificar tipo de audio: classify_audio() (igual que en B)

2. ESTRATEGIA POR TIPO DE AUDIO

   NATURE_NOISE (olas, lluvia, viento):
   - Detectar período natural via autocorrelación (0.5s-10s)
   - Buscar loop points en múltiplos del período natural
   - Scoring: diferencia RMS + diferencia espectral (menor peso en forma de onda)

   BROADBAND_NOISE (ventilador, AC, ruido blanco):
   - Cualquier punto es candidato (ruido estacionario)
   - Buscar overlap de mayor RMS similarity en ventanas de 1s
   - Preferir loops largos (>60s) para naturalidad

   MUSIC_RHYTHMIC (música con beat):
   - Detectar BPM via autocorrelación de onset envelope
   - Buscar loop points en múltiplos del beat/compás
   - Scoring: waveform correlation alta prioridad (evitar clicks en beat)

   MUSIC_TONAL / AMBIENT:
   - Búsqueda exhaustiva por similitud espectral (STFT cosine distance)
   - Penalizar loops muy cortos
   - Scoring: espectral similarity > RMS similarity > waveform

3. SCORING DE CADA PAR (menor = mejor)
   a. Diferencia de RMS: |rms(t_end) - rms(t_start)|
      → evitar saltos de volumen
   b. Diferencia espectral: distancia coseno entre STFT en ventana de ±0.5s
      → evitar cambios de timbre/textura
   c. Diferencia de forma de onda: correlación cruzada de 50ms alrededor
      de t_end y t_start
      → evitar clicks/glitches en la unión
   d. Penalización por duración corta: loops < 15s penalizados
      → prefiere loops largos para mayor naturalidad

4. CROSSFADE VALIDATION
   Simular crossfade de N segundos en el punto de unión y medir
   la discontinuidad resultante. Retener el candidato con menor
   discontinuidad.

5. OUTPUT
   - Top 3 candidatos con sus scores
   - Tag generado: d{start_s} s{duration_s} f{fade_s}
   - Exportar OGG con tag via vorbiscomment o ffmpeg
   - Opcional: exportar WAV de preview con el loop aplicado para verificación
```

### Interface de usuario

```bash
# Uso básico (detección automática)
python -m pysbagen make-loopable background.ogg

# Con parámetros explícitos
python -m pysbagen make-loopable rain.ogg \
    --min-loop 20 --max-loop 120 --fade 2 \
    --output rain-loop.ogg --preview

# Para música (fuerza búsqueda por beat)
python -m pysbagen make-loopable track.ogg \
    --type music_rhythmic --fade 4 --output track-loop.ogg
```

Output ejemplo (nature_noise — olas):
```
Analizando background.ogg (577s, 48kHz)...
Tipo detectado: nature_noise
Periodicidad detectada: ~4.2s (señal periódica natural)

Top 3 candidatos:
  1. start=12.8s  duration=32.4s  score=0.023  ← RECOMENDADO
  2. start=13.1s  duration=76.5s  score=0.041
  3. start=55.9s  duration=10.7s  score=0.089  [loop corto, menos natural]

Tag: SBAGEN_LOOPER=d12.8 s32.4 f2.0
Exportando background-loop.ogg...
```

Output ejemplo (broadband_noise — ventilador):
```
Analizando fan.ogg (300s, 44100Hz)...
Tipo detectado: broadband_noise (spectral_flatness=0.82)
Sin periodicidad detectable — cualquier punto es válido.

Top 3 candidatos:
  1. start=5.0s   duration=240.0s  score=0.003  ← RECOMENDADO (loop largo)
  2. start=10.2s  duration=180.3s  score=0.005
  3. start=2.1s   duration=120.0s  score=0.008

Tag: SBAGEN_LOOPER=d5.0 s240.0 f3.0
Exportando fan-loop.ogg...
```

### Implementación

- **Nuevo archivo**: `pysbagen/analysis/looper.py`
- **Nuevo subcomando CLI**: `make-loopable` en `cli/main.py`
- **Dependencias**: `scipy` + `soundfile` + `numpy` (ya disponibles)
- **Escritura de tags**: subprocess a `vorbiscomment` o `ffmpeg` (ambos disponibles en el sistema)
- **Integración con OggLooper existente**: el tag generado es exactamente el formato que `OggLooper._parse_looper_spec()` ya sabe leer (`d{start} s{duration} f{fade}`)

---

## D) API Python para ejecutar archivos `.sbg`

### Objetivo

Poder controlar PySBaGen completamente desde Python, sin pasar por la línea de comandos.
Útil para integraciones, notebooks, aplicaciones con GUI, scripts de meditación, etc.

### API propuesta

**`pysbagen/__init__.py`** — funciones de nivel superior:

```python
import pysbagen

# Reproducir a dispositivo de audio
pysbagen.play("session.sbg")
pysbagen.play("session.sbg", rate=44100, mix="background.ogg", quiet=True)

# Renderizar a archivo WAV
pysbagen.render("session.sbg", "output.wav", rate=44100)
pysbagen.render("session.sbg", "output.wav", mix="background.ogg", duration="30:00")

# Renderizar a numpy array (sin archivo de salida)
audio = pysbagen.to_array("session.sbg", duration_s=60.0, rate=44100)
# audio.shape == (2646000, 2)  — stereo float32

# Modo inmediato: spec directo sin archivo .sbg
pysbagen.play_spec("100+7/60 pink/5", duration_s=30.0)
```

**Clase `Player`** para control más fino:

```python
from pysbagen import Player

player = Player(
    "session.sbg",
    rate=44100,
    mix="background.ogg",
    quick=None,        # multiplicador de velocidad (None = tiempo real)
)

# Información
print(player.duration_ms)    # duración total en ms
print(player.periods)        # lista de períodos

# Ejecución
player.play()                          # bloquea hasta el final
player.play(duration_s=600)            # con límite de tiempo
player.render("output.wav")            # renderiza a WAV
audio = player.to_array(duration_s=60) # numpy array

# Desde texto SBG en lugar de archivo
player = Player.from_string("""
    0:00 100+7/60 pink/5
   20:00 100+4/60 pink/5
   40:00 off
""", mix="background.ogg")
```

### Implementación

- **`pysbagen/__init__.py`**: exponer `play()`, `render()`, `to_array()`, `play_spec()`, `Player`
- **`pysbagen/player.py`**: clase `Player` — wrapper sobre `SBGParser` + `Timeline` + outputs
- La clase `Player` reutiliza exactamente la misma lógica que `cli/main.py`, sin duplicación
- `to_array()` usa un output en memoria en lugar de archivo o dispositivo
- `play_spec()` construye un `Sequence.from_immediate()` y lo pasa al Player
- `from_string()` escribe el string a un `io.StringIO` y usa el parser existente

### Output en memoria para `to_array()`

```python
class ArrayOutput:
    """Captura el audio en un buffer numpy en lugar de escribirlo a disco."""
    def __init__(self, rate: int):
        self.rate = rate
        self._chunks: list[np.ndarray] = []

    def write(self, chunk: np.ndarray) -> None:
        self._chunks.append(chunk)

    def result(self) -> np.ndarray:
        return np.concatenate(self._chunks, axis=0) if self._chunks else np.empty((0, 2))
```

### Ejemplo de uso en notebook

```python
import pysbagen
import sounddevice as sd
import matplotlib.pyplot as plt

# Renderizar 60s a array
audio = pysbagen.to_array("alpha_session.sbg", duration_s=60.0)
print(f"Shape: {audio.shape}, dtype: {audio.dtype}")

# Reproducir en notebook
sd.play(audio, 44100)

# Visualizar espectrograma
plt.specgram(audio[:, 0], Fs=44100)
plt.show()
```

---

## Módulo compartido: clasificación de tipo de audio

Tanto B) como C) comparten la misma lógica de clasificación. Extraer a:

**`pysbagen/analysis/audio_type.py`**

```python
def classify_audio(y_mono: np.ndarray, sr: int) -> AudioType:
    """
    Clasifica cualquier audio de fondo usando métricas de señal.

    spectral_flatness → ¿ruido o tonal?
    period_strength   → ¿periódico o estacionario?
    spectral_centroid → ¿grave o agudo?

    Umbrales (empíricos, validados en nature/music/noise):
      flatness > 0.3   → broadband_noise
      period_strength > 0.15 y período < 8s:
        centroid < 1500Hz → nature_noise
        centroid >= 1500Hz → music_rhythmic
      flatness < 0.05 sin periodicidad → music_tonal
      resto → ambient
    """
```

---

## Orden de implementación sugerido

1. **A** — Pink noise (cambio contenido en un solo archivo, tests claros)
2. **D** — Python API (wrapper sobre código existente, sin cambios de comportamiento)
3. **`audio_type.py`** — módulo compartido, sin dependencias externas
4. **C** — Make-loopable (independiente, útil para preparar assets)
5. **B** — Analyze-bg (usa audio_type; propuestas más precisas con A implementado)

## Dependencias

`librosa>=0.10.0` añadido como dependencia opcional en `pyproject.toml` bajo `[audio]` y `[all]`.
Para instalar: `pip install pysbagen[audio]`

Si librosa no está disponible, B) y C) usan scipy como fallback.
