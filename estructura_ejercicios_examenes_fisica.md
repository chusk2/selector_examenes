# Estructura y nomenclatura de los ejercicios – Física (PAU Andalucía)

Método: un examen elegido al azar por cada año par (2010–2026), texto extraído con `pdftotext -layout`.

| Año | Archivo muestreado |
|---|---|
| 2010 | `2010_fisica_fisica - fisica_sept - fisica_sept_rb - FISICA_EXAMEN_ANDALUCIA_4.pdf` |
| 2012 | `2012_fisica_sel_2012_fisica - 1 FÍSICA - FÍSICA_ANDALUCÍA_1.pdf` |
| 2014 | `2014_fisica_sel_2014_fisica - reserva b Examen_Andalucia_FISICA.pdf` |
| 2016 | `2016_fisica_fisica - reserva_b_EXAMEN FISICA ANDALUCIA 5.pdf` |
| 2018 | `2018_fisica_fisica - Reserva A - Examen-Fisica.pdf` |
| 2020 | `2020_fisica_fisica - fisica_P_C.pdf` |
| 2022 | `2022_fisica_fisica - FISICA-EXTRA-RESERVA-EXAMEN.pdf` |
| 2024 | `2024_fisica_FÍSICA - Examen_Reserva-B_FÍSICA.pdf` |
| 2026 | `2026_fisica_Fisica - Extraordinaria_Titular - Examen Titular Física_Ex.pdf` |

## Resumen por año

| Año | Estructura | Etiqueta de ejercicio | Etiqueta de apartado | Cabecera de opción |
|---|---|---|---|---|
| 2010 | 2 opciones × 4 ejercicios (2 cuestiones + 2 problemas) | `1.` `2.` `3.` `4.` | `a)` `b)` | `OPCIÓN A` / `OPCIÓN B` |
| 2012 | igual | `1.` … `4.` | `a)` `b)` | `OPCIÓN A` / `OPCIÓN B` |
| 2014 | igual | `1.` … `4.` | `a)` `b)` | `OPCIÓN A.` / `OPCIÓN B.` (con punto final) |
| 2016 | igual | `1.` … `4.` | `a)` `b)` | `OPCIÓN A` / `OPCIÓN B` |
| 2018 | 2 opciones × 4 preguntas | `1.` … `4.` | `a)` `b)`; sub-apartados `(i)`, `(ii)`, `(iii)` | `OPCIÓN A` / `OPCIÓN B` |
| 2020 | **Sin opciones**: 8 ejercicios, se responden 4 a libre elección | `1.` … `8.` (numeración corrida, sin A/B) | `a)` `b)`; sub-apartados `i)` `ii)` `iii)` | no hay |
| 2022 | **4 bloques** (A–D) × 2 ejercicios; se hacen 4 libres | `A1.` `A2.` `B1.` `B2.` `C1.` `C2.` `D1.` `D2.` | `a)` `b)`; sub `i)` `ii)` `iii)` | encabezado de bloque `A) INTERACCIÓN GRAVITATORIA`, etc. |
| 2024 | 4 bloques × 2 ejercicios; **uno por bloque** | `A1.` `A2.` … `D2.` | `a)` `b)`; sub `i)` `ii)` `iii)` | `A) CAMPO GRAVITATORIO`, etc. |
| 2026 | **4 bloques × 1 ejercicio con alternativas** (1 obligatorio, 3 optativos) | no hay número de ejercicio; el bloque es el ejercicio | `a1)` `a2)` `b1)` `b2)` (alternativa) o `a)` `b)` (sin alternativa); sub `i)` `ii)` con puntos entre paréntesis `(0,5 puntos)` | `A) CAMPO GRAVITATORIO`, etc. + línea `Responda a1 o a2` |

## Nomenclatura detallada y cambios detectados

### 2010–2016: modelo clásico de Opción A / Opción B
- Cada hoja lleva su propia cabecera (con las instrucciones) y la línea `OPCIÓN A` u `OPCIÓN B`.
- Ejercicios numerados `1.` a `4.`, **reiniciando en cada opción**. Para identificar un ejercicio hace falta el par (opción, número): `A-1`, `B-3`, etc.
- Apartados `a)` y `b)`. Los ejercicios 1–2 son cuestiones teóricas y los 3–4 problemas (se ve en el texto, aunque no se etiqueta como tal).
- Variaciones menores:
  - 2012: la sangría del número es distinta (`1.` pegado al margen, resto indentado). Irrelevante, pero afecta a regex con espacios iniciales.
  - 2014: la cabecera es `OPCIÓN A.` con punto final, y la extracción mete restos de las instrucciones (`b)`, `c)`, `.`) entre la instrucción y la opción.
  - Errores de transcripción en el original que rompen el patrón: 2014 B2 empieza sin `a)` (`2. Escriba la ecuación…`, y luego `b)`); 2014 A1 solo tiene `a)`; 2016 B2 también empieza sin `a)`.
- Las instrucciones dicen: «cuestiones y problemas de una de las dos opciones»; cada uno vale 2,5 puntos.

### 2018: cambio de redacción, misma estructura
- Misma estructura `OPCIÓN A/B` + `1.`–`4.`, pero las instrucciones pasan de «cuestiones y problemas» a «cuatro preguntas».
- **Primer cambio en apartados**: aparecen sub-apartados con paréntesis `(i)`, `(ii)`, `(iii)` dentro de `a)`/`b)`.
- Primera aparición de la línea `Debe desarrollar las cuatro preguntas`.

### 2020: desaparecen las opciones
- **Cambio importante**: ya no hay `OPCIÓN A/B`. Hay 8 ejercicios `1.`–`8.` y se eligen 4 libremente.
- La numeración `1.`–`8.` es global, así que las antiguas opciones desaparecen. Los ejercicios 1–4 (primera hoja) y 5–8 (segunda hoja) no equivalen a las opciones A y B.
- Los sub-apartados pasan a `i)` `ii)` `iii)` (sin paréntesis de apertura).
- Puntuación: `a)` hasta 1 punto y `b)` hasta 1,5 puntos (antes 1,25 cada uno).
- El texto se extrae con espacios variables, por lo que el patrón `^\d+\.` a veces va precedido de 0–4 espacios.

### 2022: aparecen los bloques
- **Cambio importante**: 8 ejercicios agrupados en 4 bloques temáticos. Etiqueta compuesta `A1.`, `A2.`, `B1.`, `B2.`, `C1.`, `C2.`, `D1.`, `D2.` (letra del bloque + número).
- Encabezado de bloque: `A) INTERACCIÓN GRAVITATORIA`, `B) INTERACCIÓN ELECTROMAGNÉTICA`, `C) ONDAS. ÓPTICA GEOMÉTRICA`, `D) FÍSICA DEL SIGLO XX`.
- **Ojo**: la letra A–D del bloque ya no tiene nada que ver con la «Opción A/B» de años anteriores.
- Se eligen 4 ejercicios libremente (se puede repetir bloque).

### 2024: mismo etiquetado, regla distinta
- Etiquetas iguales a 2022 (`A1.`…`D2.`), pero cambian los nombres de los bloques (`A) CAMPO GRAVITATORIO`, `B) CAMPO ELECTROMAGNÉTICO`, `C) VIBRACIONES Y ONDAS`, `D) FÍSICA RELATIVISTA, CUÁNTICA, NUCLEAR Y DE PARTÍCULAS`).
- Regla: **un ejercicio por bloque**, no 4 libres.
- **Anomalía de extracción**: en esta muestra el ejercicio `A1` no tiene etiqueta en el texto: el bloque A empieza directamente con `a) Una partícula puntual…` (sin `A1.`). Hay que inferirlo por orden. Un parser debe tolerar etiquetas ausentes (no se ha comprobado si ocurre en otros PDFs de 2024).
- En 2024, los apartados `b)` a veces empiezan con sub-apartado `i)` directamente (`b) i) Un protón…`).

### 2026: nueva estructura con alternativas
- **Cambio importante**: ya no hay números de ejercicio. Solo 4 bloques `A)`, `B)`, `C)`, `D)` y dentro de cada uno los apartados.
- Etiquetas de apartado nuevas: `a1)`, `a2)`, `b1)`, `b2)` (alternativas), o `a)`/`b)` simples cuando no hay alternativa (bloque C y, parcialmente, D).
- Líneas guía: `Responda a1 o a2`, `Responda b1 o b2`, `Responda a y b`.
- Un ejercicio completo = apartado a (a1 o a2) + apartado b (b1 o b2). Es decir, el ejercicio ya no es una unidad contigua en el texto.
- Los sub-apartados llevan su puntuación entre paréntesis: `i) (0,5 puntos)`.
- El bloque obligatorio no está marcado de forma explícita en la sección extraída; solo se dice en las instrucciones.

## Cronología de cambios en el patrón

| Cambio | Año de la muestra | Qué cambia |
|---|---|---|
| Sub-apartados `(i)`, `(ii)` | 2018 | aparecen dentro de `a)`/`b)` |
| Fin de «OPCIÓN A/B» | 2020 | 8 ejercicios `1.`–`8.` a libre elección |
| Etiquetas de bloque `A1.`…`D2.` | 2022 | cabeceras `A) NOMBRE` |
| Regla «un ejercicio por bloque» | 2024 | mismo etiquetado, otras instrucciones |
| Alternativas `a1)/a2)/b1)/b2)` y sin número de ejercicio | 2026 | cambio más grande |

Los años impares se comprobaron después con una detección automática sobre todos los PDF (ver «Modelo por año»).

## Modelo por año (todos los PDF, 2010–2026)

| Años | Modelo | Etiquetas |
|---|---|---|
| 2010–2019 | clásico | `OPCIÓN A/B`, ejercicios `1.`–`4.` por opción |
| 2020 | 8 ejercicios sin opciones | `1.`–`8.` |
| 2021 | 4 bloques × 2 ejercicios, elegir 4 | `A.1.`, `A.2.`, … `D.2.` (**con punto entre letra y número**) |
| 2022–2024 | 4 bloques × 2 ejercicios | `A1.`, `A2.`, … `D2.` |
| 2025 | 4 bloques, un apartado `a)` común y dos `b)` alternativos | `a)`, `b1)`, `b2)` dentro de cada bloque `A)`–`D)` |
| 2026 | 4 bloques con alternativas en `a` y en `b` | `a1)`, `a2)`, `b1)`, `b2)` (o `a)`/`b)`), con `Responda …` |

Notas de la detección: 2019 sigue siendo clásico (todos con `OPCIÓN A/B`). 2021 no es igual que 2022: usa `A.1.`. 2025 es un modelo intermedio entre 2024 y 2026 (apartado `a)` fijo y `b1)/b2)` alternativos). Excepciones: un PDF de 2014 no tiene la cabecera `OPCIÓN` detectable por regex, y un PDF de 2022 y otro de 2024 dan 7 etiquetas `A1.`-`D2.` en lugar de 8 (etiqueta perdida en la extracción).

## Opción A y opción B

- **2010–2018**: las opciones son explícitas (`OPCIÓN A`, `OPCIÓN B`, con punto final en 2014). Cada una repite las instrucciones en su propia hoja y la numeración `1.`–`4.` reinicia. El identificador correcto es opción + número.
- **2020 en adelante**: no existen. Cualquier «A»/«B» que se detecte en 2022 y 2024 es un **bloque temático**, no una opción. En 2026 `A)`–`D)` también son bloques y `a1/a2/b1/b2` son alternativas dentro del bloque.
- Aviso: los nombres de archivo de 2014–2018 (`reserva a`, `reserva b`, `suplente`, `titular`) hablan de la convocatoria/modelo de examen, no de la opción A/B del contenido. Cada PDF antiguo contiene **ambas** opciones.

## Recomendaciones para el parser

1. Elegir el modelo por año (tabla «Modelo por año»).
2. Regex de ejercicio tolerante a espacios iniciales: `^\s*(\d)\.\s` (clásico y 2020), `^\s*([A-D][12])\.\s` (2022/2024), `^\s*([ab][12]?)\)\s` (2026).
3. Aceptar ejercicios sin `a)` inicial (2014, 2016) y etiquetas ausentes (2024 A1): inferir por orden y por cambio de bloque.
4. Los restos de las instrucciones (`b)`, `c)`, `.`) en 2014 y el pie/cabecera repetido en cada hoja deben filtrarse antes de segmentar.
5. En 2026 el «ejercicio» se compone de apartados no contiguos: modelar como bloque + alternativa elegida.
6. Limitación de este informe: solo se ha mirado un PDF por año par; los años impares y las demás convocatorias del mismo año no se han comprobado.
