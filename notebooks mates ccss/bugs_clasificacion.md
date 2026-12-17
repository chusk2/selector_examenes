# Bugs en la clasificación de ejercicios (mates CCSS)

Revisión de `03_classify_exercises.ipynb` y `JSON/mates_ccss/mates_ccss_keywords.json`.

Síntoma: 352 ejercicios sin tema (NaN) y 198 en `sistemas_ecuaciones` asignados por descarte.

---

## 1. `classify_exercise` consulta `matches_count` de la última iteración (bug principal)

```python
for topic in possible_topics:
    ...
    matches_count = len(re.findall(TOPIC_PATTERNS, statement))
    if matches_count:
        topics.append(topic)
if not matches_count:      # ← solo mira el ÚLTIMO tema del bucle
    ...
```

Al salir del bucle, `matches_count` solo tiene el resultado del **último tema del bloque en el JSON**:

| Bloque | Último tema | Efecto |
|---|---|---|
| A | `sistemas_ecuaciones` | Casi nunca coincide, así que se descartan los aciertos de programación lineal y matrices. Con el fallback activo, todo iba a `sistemas_ecuaciones` (198). Con el fallback comentado, todo va a NaN. |
| C | `distribucion_binomial` | Salvo que aparezca "veces" o "al menos", se descarta `probabilidad` y queda NaN. |
| D | `muestreo` | Solo se clasifica si coincide muestreo (por eso salían a la vez 26 de muestreo y 25 de inferencia). |

Usando la lista `topics` (o un dict de puntuaciones) en lugar de `matches_count`, **solo 5 de 785 ejercicios se quedan sin ninguna coincidencia** (1 del bloque A y 4 del C).

Además, los ejercicios de sistemas de ecuaciones son muy raros en este examen: solo unos 5 enunciados del bloque A tratan de verdad un sistema de ecuaciones. Los 198 eran programación lineal y matrices mal asignados.

## 2. Se devuelven todos los temas con ≥1 coincidencia

El markdown del notebook dice "al menos la mitad de coincidencias que el mejor", pero ese código está comentado.

| Criterio | Ejercicios con 2+ temas | Reparto |
|---|---|---|
| ≥1 coincidencia | 190 | `distribucion_normal` sale 129 veces |
| ≥ mitad del mejor | 43 | probabilidad 194, inferencia 144, programación lineal 106, matrices 93, contraste 31, normal 31, muestreo 18, binomial 14, sistemas 1 |

### Versión corregida

```python
def classify_exercise(row) -> list | None:
    statement = normalize_statement(row.statement)
    block_key = get_exercise_block(row.exercise_number, row.year)
    block = TOPIC_KEYWORDS[block_key]
    if "default_topic" in block and len(block) == 1:
        return [block["default_topic"]]

    topic_scores = {}
    for topic, keywords in block.items():
        if topic == "default_topic":
            continue
        pattern = re.compile("|".join(k.replace(" ", r"\s*") for k in keywords), flags=re.IGNORECASE)
        if n := len(pattern.findall(statement)):
            topic_scores[topic] = n

    if not topic_scores:
        default = block.get("default_topic")
        return [default] if default else None

    best = max(topic_scores.values())
    return [t for t, v in topic_scores.items() if v >= max(1, best / 2)]
```

Si un bloque necesita un tema por defecto, se pone como `"default_topic"` en el JSON y no en el código.

## 3. Problemas del JSON de keywords

- **Keywords con tildes o ñ que nunca coinciden.** `normalize_statement` quita tildes y ñ del enunciado, pero en el bloque D hay `"(?:tamaño)?\\s*mínimo"` y `"de tamaño \\d{1}"`. Ver la sección 5.
- **El bloque D no tiene `probabilidad`.** En 2026 el ejercicio 4 mezcla probabilidad y estadística, así que, por ejemplo, 2026 modelo_3 4A ("Sean A y B dos sucesos…") acaba como `distribucion_binomial`. Hay que añadir `probabilidad` al bloque D o usar un bloque propio para 2026.
- **`"al menos"`, `"a lo sumo"` y `"como mucho"` en `distribucion_binomial` del bloque D** coinciden en 25 ejercicios, casi todos de contraste de hipótesis ("afirma que al menos el 26%…").
- **`"probabilidad"` como keyword de `distribucion_normal`** sube la puntuación de la normal en cualquier enunciado que la mencione. Es mejor quitarla y dejar `normal`, `sea inferior a`, etc.
- **`sistemas_ecuaciones` casi no tiene coincidencias**: `gauss` y `compatible` aparecen 0 veces e `incognita` 1. Se pueden añadir `discut(?:a|ir)`, `clasifique el sistema` y `sistema de ecuaciones lineales`, aunque hay muy pocos ejercicios de este tema.

## 4. CSV intermedio desactualizado

`CSV/mates_ccss/df_all_years_mates_ccss.csv` tiene los números de 2025 como `"1."`, y con eso `get_exercise_block` falla con `UnboundLocalError` (`block_key` sin asignar). El parser actual da `"1A."`, así que el notebook funciona porque vuelve a parsear los PDF, pero el CSV no sirve para probar el clasificador.

Conviene que `get_exercise_block` lance un error explícito si no encuentra el bloque.

## 5. Conservar la ñ en la normalización

En los PDF la ñ se extrae bien: hay 149 enunciados con ñ, y "tamaño" aparece 96 veces y nunca como "tamano". En algunos PDF antiguos la ñ sale como `æ` ("tamaæo", 40 veces). La ñ se pierde en `normalize_statement` por dos sitios:

1. `"ÆØœæ" → "aeun"`: convierte `æ` en `n`.
2. La tabla de tildes incluye `ñ → n` y `Ñ → N`.

Para conservarla, se quitan las tildes con `unicodedata`, eliminando los acentos pero no la virgulilla de la ñ:

```python
import unicodedata

# acentos agudo, grave, circunflejo y diéresis (NO la virgulilla U+0303 de la ñ)
_ACCENTS = {"\u0301", "\u0300", "\u0302", "\u0308"}


def strip_accents_keep_enie(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    kept = "".join(c for c in decomposed if c not in _ACCENTS)
    return unicodedata.normalize("NFC", kept)


def normalize_statement(statement: str) -> str:
    statement = re.sub(r"\(cid:(\d+)\)", lambda m: CID_MAP.get(m.group(1), " "), statement)
    statement = statement.translate(str.maketrans("ÆØœæ", "aeuñ"))  # æ era una ñ mal extraída
    statement = re.sub(r"\s+", " ", statement)
    return strip_accents_keep_enie(statement)
```

Con este cambio, la convención del JSON pasa a ser **sin tildes pero con ñ**. Hay que dejar `"tamaño"` y cambiar `"mínimo"` por `"minimo"`. Si queda alguna duda sobre la extracción de algún PDF, se puede escribir la keyword con las dos opciones: `"tama[nñ]o"`.
