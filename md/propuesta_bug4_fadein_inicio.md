# Propuesta: Bug 4 — Fade-in desde silencio al inicio de la sesión

## Diagnóstico

El primer periodo en Python para `names-session.sbg` es:

```
t=0..5s  v0=mix/120 pink/1.3   (full vol)
         v1=mix/120 pink/1.3   (full vol)
```

Background arranca **a volumen máximo** desde t=0. No hay fade-in.

### ¿Por qué no funciona NOW off -> ?

En el sbg:
```
NOW off ->
+00:00:00 background
```

`NOW` en C = hora del reloj del sistema. `+00:00:00` = `NOW + 0`. Ambos están en el **mismo instante** → el SLIDE tiene duración cero → `correct_periods()` lo descarta (zero-length period). C tampoco hace fade-in para este archivo.

### ¿Cómo funciona realmente la sesión?

La estructura del sbg indica claramente la intención:

- **Inicio**: `NOW off ->` (fade desde silencio)
- **Fin**: `+00:04:57 background ->` y `+00:05:08 off ->` (fade hacia silencio)

El fade-out al final SÍ funciona (el último periodo slide lleva background → silence). El fade-in al inicio NO funciona porque NOW = t=0 en Python y la duración del slide es cero.

### Estado actual de los periodos relevantes

| Periodo | t_start | t_end | v0 | v1 |
|---------|---------|-------|----|----|
| result[0] | 0s | 5s | mix/120 pink/1.3 | mix/120 pink/1.3 |
| result[-1] (last) | 308s | 86708s | OFF | OFF |

El último periodo de INPUT (antes de correct_periods) es `off ->` (todo silencio). El primer OUTPUT es background a volumen completo. El sistema diseñado para empezar en silencio lo hace a full.

---

## Propuesta de Fix

### Estrategia

Detectar en `correct_periods()` que la secuencia "terminó en silencio" (el último periodo INPUT es todo silencio) y "empieza en no-silencio" (result[0].v0 no es silencio). En ese caso, modificar `result[0].v0` para que sea silencio → fade-in natural sobre la duración del primer periodo.

Esto replica el comportamiento que el sbg file INTENTA lograr con `NOW off ->`.

### Implementación en `period.py` — `correct_periods()`

Al final de la función, justo antes del return, añadir:

```python
# Fade-in from silence at start: if the sequence ends in silence (last input
# period is all-OFF) and the first output period doesn't start from silence,
# modify result[0].v0 to be silence so it fades in naturally.
if merged and _ends_in_silence(periods):
    first = merged[0]
    if not _is_silence(first.v0):
        new_v0 = []
        for v in first.v0:
            if v.typ == VoiceType.OFF:
                new_v0.append(v.copy())
            else:
                faded = v.copy()
                faded.amp = 0.0
                new_v0.append(faded)
        merged[0] = Period(
            start_time=first.start_time,
            end_time=first.end_time,
            v0=new_v0,
            v1=first.v1,
            fade_in=first.fade_in,
            fade_out=first.fade_out,
            is_slide=first.is_slide,
            fi_internal=first.fi_internal,
        )
```

Con helpers:

```python
def _is_silence(voices):
    return all(v.typ == VoiceType.OFF or v.amp == 0.0 for v in voices)

def _ends_in_silence(input_periods):
    """True if the last input period (before correction) is all silence."""
    return input_periods and _is_silence(input_periods[-1].v0) and _is_silence(input_periods[-1].v1)
```

### Efecto sobre names-session.sbg

| Periodo | v0 antes | v0 después |
|---------|----------|------------|
| result[0] t=0..5s | mix/120 pink/1.3 | **mix/0 pink/0** |
| result[1] t=5..11s | mix/120 pink/1.3 (binaurales amp=0) | sin cambio |

El primer periodo pasa de ser constante a ser un **fade-in de 5 segundos** desde silencio hasta mix/120 pink/1.3. Los binaural channels del periodo 1 (t=5..11s) ya comienzan con amp=0 por la lógica existente de CROSS transition, así que no cambia nada ahí.

### ¿Por qué 5 segundos y no más?

El primer periodo tiene 5s porque el mid-point entre background (t=0) y estabilize (t=11s) es t=5.5s. La duración del fade-in depende de cuándo llega el primer cambio de voces, no de un valor fijo.

Para una sesión que empiece con un largo periodo constante (ej. 60s de background sin transiciones), el fade-in sería proporcional (ej. 30s).

### Casos edge contemplados

1. **Secuencia que NO termina en silencio**: no se aplica el fix (ej. loops infinitos).
2. **result[0] ya empieza desde silencio**: `_is_silence(first.v0)` → no se modifica.
3. **result[0] es un SLIDE**: el SLIDE ya maneja sus propios v0/v1 correctamente; aún así si v0 no es silencio, aplicar el fix es correcto (empieza el slide desde silencio).

---

## Verificación

```bash
cd pysbagen
python -c "
from pysbagen.parsing.parser import SBGParser
from pysbagen.core.voice_spec import VoiceType
s = SBGParser().parse_file('scripts/names-session.sbg')
p = s.periods[0]
print('v0[0] amp:', p.v0[0].amp)  # debe ser 0.0
print('v1[0] amp:', p.v1[0].amp)  # debe ser 4915.2
"
python -m pytest tests/ -q
```
