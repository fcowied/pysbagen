# Análisis de Bugs: PySBaGen vs SBaGen C

## Metodología

Se comparó `src/sbagen.c` (referencia) con la implementación Python en `pysbagen/` línea por línea, focalizando en `correctPeriods()` (C) vs `correct_periods()` (Python) y el parser.

---

## Bug 1 (Crítico): `->` nunca se detecta en el parser

### C (`sbagen.c` ~línea 2881-2884)
```c
if (0 != (p= getWord())) {
    if (0 != strcmp(p, "->")) badSeq();
    pp->fi= -3;       // SLIDE en el periodo TRANSITIONAL auto-creado
    pp->tim= tim;     // mismo tiempo que el periodo principal
}
```
El `->` se lee DESPUÉS de crear el periodo principal y aplica al periodo transitional auto-creado.

### Python (`parser.py` líneas 232-239)
```python
for idx, part in enumerate(remaining_parts):
    if part in ("<>", "-", "=", "--", "=="):
        continue
    if part == "->":
        has_slide = True   # ← NUNCA LLEGA AQUÍ
        continue
    name = part
    break                  # ← rompe al encontrar el nombre, antes de ver "->"
```

**El bug**: el loop hace `break` al encontrar el nombre (ej: "estabilize"), por lo que "→" que viene DESPUÉS del nombre nunca se procesa. `has_slide` siempre es `False`.

### Consecuencia
- Ningún periodo tiene `fade_in = FadeMode.SLIDE`
- El primer branch de `correct_periods()` (`if p.fade_in < 0`) es **código muerto**
- Los slides `->` se comportan igual que `==` normales (cross-fade centrado en mitad del periodo, en lugar de slide de toda la duración)

### Fix
Hay que separar la búsqueda del nombre de la búsqueda de `->`:
```python
# Buscar nombre y -> en dos pasadas
name = ""
has_slide = False
for part in remaining_parts:
    if part in ("<>", "-", "=", "--", "=="):
        continue
    if part == "->":
        has_slide = True
    elif not name:
        name = part
```

---

## Bug 2 (Crítico): Faltan transiciones para periodos SMOOTH

### C: lógica en `correctPeriods()`
En C, por CADA par de periodos adyacentes (A → B), se crea **automáticamente** un periodo transitional al parsear. Este periodo tiene `fi=-2` (INHERIT), que luego se convierte en `fi=-1` (TRANSITIONAL). La función `correctPeriods()` procesa TODOS los periodos con `fi < 0`, usando:
- `fo = prv->fo` (fade-out del periodo anterior A)
- `fi = nxt->fi` (fade-in del periodo siguiente B)

El periodo transitional se expande hasta ±30s alrededor del punto de cambio.

### Python: `correct_periods()` solo procesa CROSS y SLIDE
```python
if p.fade_in < 0:        # Dead code (nunca se ejecuta)
    ...

if p.fade_out == FadeMode.CROSS and i + 1 < len(periods):   # Solo CROSS
    ...

result.append(p)          # SMOOTH pasa directo, sin transición
```

Para dos periodos SMOOTH adyacentes (ej: `theta6` → `alpha8`), **no se crea ninguna transición**. El cambio es instantáneo en lugar de tener 60 segundos de fade centrado en el cambio.

### Consecuencia para `names-session.sbg`
La transición de `background` (SMOOTH) → `== estabilize` (CROSS) es **instantánea**:
- C: background hace fade-out desde ~10.5s, estabilize hace fade-in hasta ~11.5s
- Python: a los 11s exactos se corta background y empieza estabilize

### Fix
`correct_periods()` debe procesar TODOS los pares adyacentes, no solo los CROSS:

```python
# Para cada par (curr, next):
fo = curr.fade_out
fi = next_p.fade_in
# Si fi == SLIDE: forzar fo=fi=CROSS y usar duración completa como ventana
# En cualquier otro caso: crear ventana de fade_interval centrada en el punto de cambio
# Calcular need_silence igual que C:
#   (fo==HARDBR or fi==HARDBR) or (types differ) or (SMOOTH + binaural + different pitch)
```

---

## Bug 3 (Crítico): La corrección de `end_time` en el parser no cubre periodos CROSS

### Python (`parser.py` líneas 92-105)
```python
for j in range(len(periods) - 1):
    curr = periods[j]
    nxt = periods[j + 1]
    if curr.fade_in == FadeMode.SLIDE:        # Nunca True (Bug 1)
        curr.end_time = nxt.start_time
    elif curr.fade_out == FadeMode.CROSS and nxt.fade_in == FadeMode.SLIDE:  # Nunca True
        curr.end_time = nxt.start_time
    elif curr.fade_out == FadeMode.SMOOTH:     # Solo SMOOTH
        curr.end_time = nxt.start_time

# Los periodos CROSS mantienen end_time = start_time + H24 (¡incorrecto!)
if len(periods) >= 2:
    periods[-1].end_time = periods[-2].end_time   # El último hereda del penúltimo (¿?)
```

Los periodos con `fade_out = CROSS` (los marcados con `==`) tienen `end_time` incorrecto (`start_time + H24`). La función `correct_periods()` lo ignora al crear nuevos periodos con tiempos propios, pero es una fuente de confusión y potenciales bugs si el order cambia.

### Fix
Simplificar: todos los periodos deben tener `end_time = nxt.start_time`:
```python
for j in range(len(periods) - 1):
    periods[j].end_time = periods[j + 1].start_time
# El último periodo: end_time queda en start_time + H24 o se ajusta por lógica de sesión
```

---

## Bug 4 (Mayor): Falta fade-in del primer periodo desde silencio

### C
La lista circular siempre tiene un periodo transitional entre el "último" periodo y el "primero". Para secuencias con tiempos `NOW`/relativos que son menores de 24 horas, el periodo previo al primero es el último de la secuencia (típicamente `off`). Esto produce fade-in desde silencio al inicio.

Para sesiones cortas, la lógica es que el primer periodo (ej: `background` a `+00:00:00`) haría fade-in porque el periodo circular "anterior" sería el `off` al final de la secuencia.

### Python
No hay lógica para fade-in del primer periodo. `background` empieza a volumen completo en 0s.

### Fix
Antes del primer periodo, insertar un periodo de transición desde `[Voice.off() × N_CH]` usando la lógica normal de transición.

---

## Bug 5 (Mayor): Falta fade-out del último periodo hacia silencio

Similar al Bug 4. El último periodo (`off` o el que sea) debería hacer fade-out hacia silencio. En Python simplemente se corta.

### Fix
Después del último periodo, si su `v1` no es todo OFF, agregar un periodo de transición hacia silencio.

---

## Bug 6 (Menor): `FadeMode.LINEAR = 3` no existe en C

Python define `LINEAR = 3` en `FadeMode`, pero C no tiene este modo. No se usa en ningún lugar del código Python. Código muerto, podría causar confusión.

---

## Bug 7 (Medio): El segundo branch de `correct_periods()` usa `p.v0` en lugar de `p.v1`

### C (en el tercer paso de `correctPeriods()`):
```c
memcpy(pp->v0, pp->prv->v1, sizeof(pp->v0));   // v1 del periodo ANTERIOR
memcpy(qq->v1, qq->nxt->v0, sizeof(qq->v1));   // v0 del periodo SIGUIENTE
```

`pp->prv->v1` es el **final** del periodo anterior (no el inicio). Para periodos normales (v0==v1), da igual. Pero si un periodo es un SLIDE donde v0 ≠ v1, importa usar v1 (el final de ese periodo).

### Python segundo branch:
```python
v0_data = [v.copy() if v else Voice.off() for v in p.v0]   # ← usa v0, debería ser v1
v1_data = [v.copy() if v else Voice.off() for v in nxt.v0]  # ← correcto
```

Para periodos sin slide interno (v0 == v1), este bug no se manifiesta. Pero es una discrepancia con C.

---

## Resumen de la Arquitectura C vs Python

### C: Estructura de datos (lista circular)
Para cada línea de tiempo en el .sbg, C inserta:
1. **Periodo principal**: `fi=fo=modo_usuario`, `v0=v1=voces`
2. **Periodo transitional** (auto-creado, insertado DESPUÉS): `fi=-2` (o `-3` si `->`)

`correctPeriods()` procesa TODOS los periodos con `fi < 0`:
- Paso 1: Resolver tiempos (fi=-2 → fi=-1, tiempo = siguiente periodo)
- Paso 2: Expandir transitionals cortos (hasta ±30s alrededor del cambio)
- Paso 3: Crear punto medio, calcular v0/v1 para fade-in/out
- Paso 4: Eliminar periodos duplicados o de duración cero

### Python: Estructura de datos (lista lineal)
El parser crea una lista de periodos principales sin transitionals. `correct_periods()` debería insertarlos, pero solo lo hace para CROSS y (en teoría) SLIDE.

---

## Plan de Corrección Propuesto

### Paso 1: Arreglar el parser (`parser.py`)

1. Corregir la detección de `->` (Bug 1)
2. Simplificar la corrección de `end_time` (Bug 3): todos los periodos usan el `start_time` del siguiente

### Paso 2: Reescribir `correct_periods()` (`period.py`)

Reemplazar el algoritmo actual por uno que replique exactamente la lógica C:

```python
def correct_periods(periods, fade_interval_ms=60000):
    """
    Para cada par (A, B) de periodos adyacentes:
    1. Determinar fo=A.fade_out, fi=B.fade_in
    2. Calcular ventana de transición:
       - Si fi == SLIDE (->): ventana = [A.start_time, B.start_time] (completa)
       - Si fi == SLIDE: forzar fo=fi=CROSS
       - En otro caso: ventana centrada en B.start_time, max ±fade_interval/2
         ajustada si los periodos adyacentes son más cortos
    3. Para cada canal ch:
       vp = A.v1[ch], vq = B.v0[ch]
       Si SLIDE: ajustar tipos OFF→non-OFF copiando tipo con amp=0
       need_silence = (
           fo==HARDBR or fi==HARDBR
           or vp.typ != vq.typ                          # siempre silencio si tipos difieren
           or (SMOOTH in (fo,fi) and binaural and diferentes frecuencias)
       )
       Si need_silence:
           vp.amp = vq.amp = 0
           midpt = True
       Elif BELL:
           vp = vq = OFF
       Else:  # smooth slide
           vp.amp = vq.amp = (vp.amp + vq.amp) / 2
           if binaural/spin: promediar carr y res también
    4. Si midpt:
       Insertar dos periodos: [A.start → mid_time] y [mid_time → B.start]
       con las voces modificadas (fade a silencio y desde silencio)
    5. Si no midpt (smooth slide):
       Merge con el periodo principal si voces son iguales
    """
```

### Paso 3: Fade-in del primer periodo (Bug 4)

Insertar un periodo transitional al inicio desde silencio total usando la misma lógica.

### Paso 4: Fade-out del último periodo (Bug 5)

Insertar un periodo transitional al final hacia silencio usando la misma lógica.

---

## Verificación

Después de los cambios, verificar con:
```bash
cd pysbagen
python -m pysbagen.cli.main scripts/names-session.sbg -L 0:05:08 -D
# Comparar con:
./sbagen -D scripts/names-session.sbg -L 0:05:08
```

El flag `-D` dumpa la secuencia interpretada. Los periodos resultantes (con tiempos y voces) deben coincidir entre C y Python.

También ejecutar todos los tests:
```bash
cd pysbagen && python -m pytest tests/ -v
```
