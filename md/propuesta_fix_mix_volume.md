# Bug: Background OGG casi inaudible tras el fix de volumen

## Root cause

En `timeline.py`, `generate_chunk()`, hay **dos lecturas separadas** de `mix1`/`mix2` por sample:

```python
# Bloque exterior (por sample)
if self._mix_input is not None:
    mix1 = int(self._mix_buf[i, 0] * 32767) << 4   # ← correcto, 20-bit
    mix2 = int(self._mix_buf[i, 1] * 32767) << 4
    if not has_mix_voice:
        tot1 = mix1 << 12   # passthrough directo, no hay voice MIX
        tot2 = mix2 << 12

# Handler de VoiceType.MIX (dentro del for ch_idx)
elif voice.typ == VoiceType.MIX:
    if self._mix_input is not None:
        mix1 = int(self._mix_buf[i, 0] * 32767)     # ← SOBREESCRIBE sin << 4!
        mix2 = int(self._mix_buf[i, 1] * 32767)
        tot1 += mix1 * amp
        tot2 += mix2 * amp
```

El fix de ayer añadió `<< 4` al bloque exterior, pero el handler de MIX
**re-lee y sobreescribe** `mix1`/`mix2` sin el shift. Como `names-session.sbg`
tiene `background: mix/120`, siempre hay un voice MIX, por lo que el bloque
exterior nunca afecta el output real. El OGG sigue a 1/16 del volumen correcto.

## Math

| Caso | mix1 | amp (mix/120) | tot1 max | output |
|------|------|---------------|----------|--------|
| Antes del fix (incorrecto) | 32767 | 4915 | 161 M | 0.075 = 7.5% |
| Después del fix (exterior, no usado) | 524272 | 4915 | 2576 M | ~1.0 |
| Después del fix (handler MIX, SÍ usado) | 32767 | 4915 | 161 M | 0.075 = 7.5% |

El handler MIX nunca se benefició del fix.

## Fix

Eliminar la re-lectura dentro del handler MIX y usar `mix1`/`mix2` ya
computados (con `<< 4`) del bloque exterior. En C, `mix1`/`mix2` son variables
locales del bucle y se leen una sola vez por sample:

```c
mix1 = tmp_buf[off];   // ya es 20-bit
mix2 = tmp_buf[off+1];
...
// handler MIX usa las mismas variables:
tot1 += mix1 * ch->amp;
tot2 += mix2 * ch->amp;
```

### Cambio en timeline.py (handler VoiceType.MIX)

```python
# ANTES:
elif voice.typ == VoiceType.MIX:
    if self._mix_input is not None:
        mix1 = int(self._mix_buf[i, 0] * 32767)   # ← eliminar estas dos líneas
        mix2 = int(self._mix_buf[i, 1] * 32767)
        tot1 += mix1 * amp
        tot2 += mix2 * amp

# DESPUÉS:
elif voice.typ == VoiceType.MIX:
    if self._mix_input is not None:
        tot1 += mix1 * amp   # usa mix1 del bloque exterior (ya con << 4)
        tot2 += mix2 * amp
```

### Caveat: mix1/mix2 no definidos si mix_input es None

El bloque exterior sólo define `mix1`/`mix2` cuando `self._mix_input is not None`.
El check `if self._mix_input is not None` dentro del handler MIX ya garantiza
que `mix1`/`mix2` están definidos, así que no hay riesgo de NameError.

## Verificación

Después del fix, con mix/120 y OGG a volumen máximo:
- `mix1 = 524272`, `amp = 4915`
- `tot1 = 524272 * 4915 = 2 576 M`
- `output = 2576M >> 16 / 32768 ≈ 1.20` → correcto (mix/120 = 120%)

Binaural (1.6%): sin cambio — ese path no toca mix1.
Pink noise (1.3%): sin cambio.
