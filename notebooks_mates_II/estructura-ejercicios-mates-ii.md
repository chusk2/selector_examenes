# Estructura de ejercicios en los PDF de Matemáticas II (2010-2026)

Revisión hecha el 2026-12-19 en el Chrome de Dani sobre su carpeta pública de MEGA
`selector_examenes/examenes_mates_II` (sin iniciar sesión ni descargar nada).
Objetivo: ajustar `parse_exercises_from_pdf_file.py` en la rama de Mates II para
hacer split de ejercicios.

## Inventario

- 17 carpetas `AAAA_mates_II` (2010-2026) y un `.DS_Store` suelto.
- 101 entradas con extensión `.pdf`: 100 PDF reales + 1 falso (ver 2010).
- Patrón de nombre: `AAAA_mates_II_<letra>_modelo_N.pdf`, con la letra variando
  por año (`m`/`s` minúscula hasta 2023, `M` mayúscula 2024-2026).
- Modelos por año: 6 en general, pero 2016 y 2025 tienen 5, y 2010 tiene
  modelos 2-7 (no hay modelo_1 válido: en su lugar está
  `.DS_Store_modelo_1.pdf`, 6 KB, sin vista previa; no es un PDF y hay que
  filtrarlo).
- Los PDF de 2026 pesan mucho más (~700 KB) que los anteriores (~100-220 KB);
  el modelo_1 de 2026 tiene 3 páginas.
- Muestra abierta en vista previa (9 PDF, todos con capa de texto
  seleccionable): 2010_m_modelo_2, 2015_m_modelo_1, 2018_s_modelo_1,
  2020_m_modelo_1, 2021_m_modelo_1, 2023_m_modelo_1, 2024_M_modelo_1,
  2025_M_modelo_1, 2026_M_modelo_1. No se muestrearon 2019 ni 2022, así que
  las transiciones de formato quedan acotadas entre años muestreados, no
  fechadas al año exacto.

## Estructura por épocas

### 1. Era Opción A/B (2010, 2015, 2018 muestreados)

- 2 páginas: página 1 = «Opción A», página 2 = «Opción B» (rótulo en recuadro).
- Encabezado repetido en cada página: «PRUEBA DE ACCESO A LA UNIVERSIDAD /
  CURSO AAAA-AAAA / MATEMÁTICAS II» + instrucciones a)-e) (2018: a)-d)).
- 4 ejercicios por opción, numeración que se reinicia: «Ejercicio 1.-»,
  «Ejercicio 2.-»… (Title Case, con «.-»). Sin marcas de bloque/tema.
- Apartados: 2010 «(a) [1'25 puntos]», 2015 «a) [0'75 puntos]»,
  2018 «a) [0,25 puntos]»: cambia el paréntesis inicial y el separador
  decimal (apóstrofo → coma).
- Si el ejercicio no tiene apartados, la puntuación va tras el título
  («Ejercicio 3.- [2'5 puntos]»); si los tiene, solo aparece la de cada
  apartado.
- Líneas horizontales separadoras entre ejercicios.
- En 2010 la capa de texto trae acentos descompuestos («Opci ́on»,
  «MATEM ́ATICAS»): normalizar Unicode (NFC) antes de aplicar regex.

### 2. 2020, formato puente

- «PEvAU / CURSO 2019-2020 / MATEMÁTICAS II», instrucciones a)-h).
- Sin opciones ni bloques: 8 ejercicios seguidos «EJERCICIO 1 (2.5 puntos)»
  (mayúsculas, sin punto tras el número, decimal con punto), apartados
  «a) [1.25 puntos]».
- Ojo: las instrucciones citan «EJERCICIO 5», «EJERCICIO 8» etc. en mitad de
  frase; un split por regex global sin anclar a inicio de línea generaría
  falsos ejercicios.

### 3. Era bloques A/B (2021, 2023)

- «BLOQUE A» (ejercicios 1-4) y «BLOQUE B» (5-8), rótulo en recuadro
  (2024 lleva punto: «BLOQUE A.»).
- «EJERCICIO 1 (2.5 puntos)» en 2021; «EJERCICIO 1. (2,5 puntos)» en 2023
  (aparece el punto y la coma decimal).
- En 2021 la puntuación del apartado va al final del apartado, en negrita y
  entre paréntesis («a) … (1.25 puntos)»), no al principio entre corchetes
  como en el resto de años.

### 4. 2024

- 4 bloques A-D con 2 ejercicios cada uno (8 total), «BLOQUE A.» en recuadro,
  «EJERCICIO 1. (2,5 puntos)», apartados «a) [1 punto]».
- Encabezado «PEvAU / CURSO 2023-2024 / MATEMÁTICAS II», instrucciones a)-f).

### 5. 2025

- «PAU / CURSO 2024-2025».
- «BLOQUE OBLIGATORIO» (ejercicio 1) + «BLOQUE OPTATIVO 1» (2-3),
  «BLOQUE OPTATIVO 2» (4-5), «BLOQUE OPTATIVO 3» (6-7): 7 ejercicios.
- «EJERCICIO 1. (2,5 puntos)», apartados «a) [1,5 puntos]».
- 2 páginas, sin tabla de la normal aunque las instrucciones la mencionan.

### 6. 2026

- «PAU / CURSO 2025-2026».
- «PARTE OBLIGATORIA» (EJERCICIO 1 y 2) + «BLOQUE OPTATIVO 1» con
  subnumeración «EJERCICIO 3.1» / «EJERCICIO 3.2» + «BLOQUE OPTATIVO 2» con
  «EJERCICIO 4.1» / «EJERCICIO 4.2».
- Apartados «a) [1,25 puntos]» (con alguna errata tipo «[1,5 punto]» en
  singular).
- 3 páginas: la última es la tabla de la distribución normal («FUNCIÓN DE
  DISTRIBUCIÓN DE UNA VARIABLE NORMAL ESTÁNDAR» + tabla de números), que hay
  que recortar para que no se pegue al ejercicio 4.2.

## Implicaciones para `parse_exercises_from_pdf_file.py`

- Regex de ejercicio insensible a mayúsculas y anclada a inicio de línea,
  admitiendo «Ejercicio N.-», «EJERCICIO N», «EJERCICIO N.» y subnumeración
  «EJERCICIO N.M» (2026), con puntuación opcional a continuación en
  «(2,5 puntos)» o «[2'5 puntos]». Validar la secuencia esperada (1-4 por
  opción con reinicio; 1-8; 1-7; 1, 2, 3.1, 3.2, 4.1, 4.2) para descartar
  menciones en las instrucciones.
- Estado de contexto (opción/bloque/parte) con rótulos: «Opción A|B»,
  «BLOQUE A|B|C|D» (con o sin punto), «BLOQUE OBLIGATORIO»,
  «BLOQUE OPTATIVO n», «PARTE OBLIGATORIA». No hay marcas de tema en ningún
  año muestreado; el bloque es la única agrupación.
- Apartados: «(a)» (2010) o «a)» (resto), con puntuación «[x puntos]» al
  inicio salvo 2021 (al final, «(x puntos)»). Las instrucciones previas
  también usan a), b), c)…: empezar a parsear tras el primer rótulo de
  opción/bloque/ejercicio.
- Separador decimal variable: apóstrofo (2010/2015: 2'5), coma (2018,
  2023-2026: 2,5) y punto (2020/2021: 2.5). Aceptar «punto/puntos».
- Descartar encabezado+instrucciones repetidos por página (era Opción A/B) y
  la página final de tabla normal cuando exista (2026; mencionada en las
  instrucciones de 2025).
- Filtrar `.DS_Store*` aunque acabe en `.pdf`, y no asumir 6 modelos por año
  (2016 y 2025 tienen 5; 2010 tiene 2-7) ni letra fija en el nombre (m/s/M).
- Metadatos fiables desde el nombre de archivo (año, modelo) y desde el
  encabezado (curso, tipo de prueba: Prueba de Acceso → PEvAU → PAU); el
  número de modelo no aparece dentro del PDF muestreado.
