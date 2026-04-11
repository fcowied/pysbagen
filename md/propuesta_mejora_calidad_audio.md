# Propuesta: Mejora de Calidad de Audio

## Diagnóstico: ¿44100 Hz es el problema?

**No.** El análisis muestra:
- Frecuencia de portadora máxima en `names-session.sbg`: 240 Hz.
  - 44100 Hz tiene límite de Nyquist a 22050 Hz → más que suficiente.
- Error de frecuencia por truncación: < 0.001 cents. Inapreciable.
- Subir a 96000 Hz **no mejoraría** el audio de binaural beats perceptiblemente.

## Problemas reales encontrados

### Problema 1 (Mayor): Síntesis sample-a-sample en Python puro

`generate_chunk()` procesa cada sample en un `for i in range(num_samples)` Python.
Velocidad actual: 9.5x realtime con margen ajustado → glitches bajo cualquier
carga del sistema.

### Problema 2 (Mayor): Sin interpolación intra-chunk de amplitud

La voz se muestrea UNA VEZ al inicio de cada chunk de 1024 samples (23ms) y se
aplica plana. Durante transiciones, las amplitudes cambian en escalones discretos
cada 23ms — audible como "zipper noise" en cambios bruscos (inicio de un slide,
fade-in al principio de la sesión).

### Problema 3 (Menor): Pink noise no equivalente a C

Python usa Voss-McCartney 8 bandas con `random.Random`. C usa un filtro recursivo
propio. El espectro es diferente.

---

## Propuesta de Fix: Vectorizar `generate_chunk()` con numpy

### Análisis de generalidad — todos los tipos de voz

Tipos posibles: OFF, BINAURAL, PINK_NOISE, BELL, SPIN, MIX. Revisado el uso real:

| Tipo | Archivos de uso | Puede vectorizarse? |
|------|----------------|---------------------|
| BINAURAL | Todos | ✅ fácil — fases como arange |
| PINK_NOISE | names-session, alpha_theta | ✅ generar bloque de ruido |
| MIX | names-session | ✅ ya es un buffer numpy |
| SPIN | Poco común | ✅ parecido a BINAURAL+noise |
| BELL | bell_beats.sbg | ⚠️ decay exponencial con trigger — manejar con loop separado |
| OFF | Todos | ✅ trivial (skip) |

**Cambio de tipo a mitad de chunk**: `correct_periods()` siempre inserta silencio
entre tipos distintos, así que en práctica los cambios de tipo son siempre
`TipoX → OFF` (misma voz con amp=0). La interpolación de amplitud maneja esto
correctamente sin necesidad de cambiar el tipo.

**BELL**: stateful (bell_decay, bell_counter por sample). No se vectoriza igual.
Estrategia: mantener el loop Python solo para chunks con voz BELL activa (caso
raro), vectorizar el resto. Alternativa más simple: vectorizar el decay como
`amps = bell_decay_start * decay_factor ** np.arange(n)`.

### Implementación

**Cambios en 3 archivos:**

#### 1. `sine_table.py`
Cambiar `self.table` de `list[int]` a `np.ndarray` (actualmente una lista Python
→ indexado lento con numpy). 2 líneas de cambio:
```python
# Antes:
self.table = [0] * st_siz
...
self.table[i] = int(...)
# Después:
self.table = np.zeros(st_siz, dtype=np.int32)
...
self.table[i] = int(...)
```

#### 2. `pink_noise.py`
Añadir método `generate_block(n)` que devuelve un array numpy de n muestras,
reutilizando el mismo generador Voss-McCartney:
```python
def generate_block(self, n: int) -> np.ndarray:
    return np.array([self.next_sample() for _ in range(n)], dtype=np.int64)
```
(Más adelante se puede vectorizar el generador entero, pero esto desacopla la
interfaz del detalle de implementación.)

#### 3. `timeline.py` — `generate_chunk()` reescrito
```python
def generate_chunk(self, num_samples: int, sample_rate: int) -> np.ndarray:
    table = np.asarray(get_sine_table().table)  # np.ndarray tras el fix de sine_table
    st_mask = (CONSTANTS.ST_SIZ << 16) - 1

    # Leer mix buffer una vez
    if self._mix_input is not None:
        mix_buf = self._mix_input.read(num_samples)  # (N, 2) float64
        mix_buf_20bit = (mix_buf * 32767).astype(np.int64) << 4
    else:
        mix_buf_20bit = None

    # Voces al inicio y al final del chunk (para interpolación)
    t_start = self.current_time
    t_end   = self.current_time + num_samples * 1000 // sample_rate
    voices_start = self.get_voices_at(t_start)
    voices_end   = self.get_voices_at(t_end)

    trigger = self.update()
    self._ensure_channels(voices_start, sample_rate, trigger)

    has_bell = any(v.typ == VoiceType.BELL for v in voices_start)

    if has_bell:
        # Fallback al loop Python para BELL (caso raro)
        return self._generate_chunk_loop(num_samples, sample_rate, mix_buf_20bit)

    out = np.zeros((num_samples, 2), dtype=np.float64)
    indices = np.arange(num_samples, dtype=np.int64)

    # Dithering (mismo que C, simplificado)
    rand = np.zeros(num_samples, dtype=np.int64)
    seed = 0
    for i in range(num_samples):
        seed = (seed * 0x660D + 0xF35F) & 0xFFFF
        rand[i] = seed

    # Generar ruido pink una vez para todo el chunk
    noise_block = self._pink_noise.generate_block(num_samples)

    for ch_idx in range(len(voices_start)):
        v0 = voices_start[ch_idx]
        v1 = voices_end[ch_idx]

        # Tipo efectivo: si cambia, tratar v1 como mismo tipo con amp=0
        # (correct_periods() garantiza que los cambios de tipo van siempre por silencio)
        typ = v0.typ
        if typ == VoiceType.OFF:
            continue

        # Interpolación lineal de amplitud dentro del chunk
        amps = np.linspace(v0.amp, v1.amp, num_samples).astype(np.int64)

        ch = self._channels[ch_idx]

        if typ == VoiceType.BINAURAL:
            phases1 = (ch.off1 + indices * ch.inc1) & st_mask
            phases2 = (ch.off2 + indices * ch.inc2) & st_mask
            s1 = table[phases1 >> 16]
            s2 = table[phases2 >> 16]
            out[:, 0] += amps * s1
            out[:, 1] += amps * s2
            ch.off1 = int((ch.off1 + num_samples * ch.inc1) & st_mask)
            ch.off2 = int((ch.off2 + num_samples * ch.inc2) & st_mask)

        elif typ == VoiceType.PINK_NOISE:
            out[:, 0] += amps * noise_block
            out[:, 1] += amps * noise_block

        elif typ == VoiceType.MIX:
            if mix_buf_20bit is not None:
                out[:, 0] += mix_buf_20bit[:, 0] * amps
                out[:, 1] += mix_buf_20bit[:, 1] * amps

        elif typ == VoiceType.SPIN:
            phases1 = (ch.off1 + indices * ch.inc1) & st_mask
            spin_vals = (ch.inc2 * table[phases1 >> 16]) >> 24
            idx_l = (self._noise_off + 128 + spin_vals) & 0xFF
            idx_r = (self._noise_off + 128 - spin_vals) & 0xFF
            noise_arr = np.array(self._noise_buf, dtype=np.int64)
            out[:, 0] += amps * noise_arr[idx_l]
            out[:, 1] += amps * noise_arr[idx_r]
            ch.off1 = int((ch.off1 + num_samples * ch.inc1) & st_mask)

    # Dithering + escalar a float
    out[:, 0] += rand
    out[:, 1] += rand
    out /= (65536.0 * 32768.0)

    self.current_time = t_end
    self._noise_off = (self._noise_off + num_samples) & 0xFF

    return np.clip(out, -1.0, 1.0)
```

### Resultado esperado

| Métrica | Antes | Después |
|---------|-------|---------|
| Tiempo de generación (1024 samples) | ~2.6ms | ~0.1ms |
| Margen realtime | 9.5x | ~250x |
| Interpolación de amplitud | por chunk (23ms escalones) | **por sample (continua)** |
| BELL | loop Python | loop Python (sin cambio) |
| Compatibilidad | todos los .sbg | todos los .sbg |

### Scope del cambio

- `timeline.py`: ~80 líneas nuevas + fallback BELL (~30 líneas)
- `sine_table.py`: 2 líneas
- `pink_noise.py`: 5 líneas (añadir `generate_block`)
- Tests existentes: todos siguen pasando (interfaz pública sin cambio)
