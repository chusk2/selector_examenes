"""Pipeline completo de los exámenes de física (antes, notebooks 01 a 04).

Etapas:
  1 / 4  Extraer los PDF de los ZIP y renombrarlos (año_fisica_modelo_i.pdf)
  2 / 4  Extraer el texto de los ejercicios      -> CSV/fisica/fisica_statements.csv
  3 / 4  Clasificar los ejercicios por tema      -> CSV/fisica/fisica_classified.csv
  4 / 4  Recortar la imagen de cada ejercicio    -> CSV/fisica/fisica_classified_images.csv

Uso:
  python notebooks_fisica/fisica_pipeline.py

OJO: la etapa 1 borra PDF/examenes_fisica y la crea de nuevo, y cada etapa
sobrescribe su CSV.
"""

import json
import re
import shutil
import time
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import notebooks_fisica.fisica_parser as fisica_parser  # notebooks_fisica/parser.py
import pdfplumber
from PIL import Image, ImageDraw, ImageFont, ImageOps

# =============================================================================
# CONFIGURACIÓN
# =============================================================================

# raíz del proyecto: la carpeta que contiene notebooks_fisica
ROOT = Path(__file__).resolve().parent.parent

# entradas
ZIP_FOLDER = ROOT / "ZIP/fisica_zip_files"
OVERWRITE_FOLDER = ROOT / "PDF/fisica_overwrite_exception_files"
KEYWORDS_JSON = ROOT / "JSON/fisica_keywords.json"
TOPICS_JSON = ROOT / "JSON/fisica_topics_based_on_exercise_number.json"

# salidas
EXAMS_PATH = ROOT / "PDF/examenes_fisica"
CSV_FOLDER = ROOT / "CSV/fisica"
PATHS_CSV = CSV_FOLDER / "original_paths.csv"
STATEMENTS_CSV = CSV_FOLDER / "fisica_statements.csv"
CLASSIFIED_CSV = CSV_FOLDER / "fisica_classified.csv"
IMAGES_CSV = CSV_FOLDER / "fisica_classified_images.csv"

YEARS = range(2010, 2027)
TOTAL_STAGES = 4

# --- Parámetros del recorte (etapa 4) ---
SIDE_MARGIN = 10      # puntos de aire a la izquierda del número de ejercicio
TOP_MARGIN = 8      # puntos de aire por encima (si no hay texto encima)
BOTTOM_TRIM = 0     # puntos que se recortan por abajo (0: no se corta el texto)
RESOLUTION = 300         # dpi del PNG
PADDING_PX = 25          # aire blanco final, arriba y abajo, en píxeles
INK_THRESHOLD = 250       # en gris (0-255), más oscuro que esto cuenta como texto
# borde negro con esquinas redondeadas (en píxeles)
BORDER_WIDTH = 6
CORNER_RADIUS = 20

# líneas que marcan el final de un ejercicio aunque no empiecen otro
# (cabeceras de pregunta de 2025+ y encabezados/pies de página)
CUT_LINES = ("PREGUNTA", "PRUEBA DE ACCESO", r"^[A-D]\)")

# continuación de un ejercicio en la página siguiente
HEADER_END = r"CURSO ?\d{4}-\d{4}"   # última línea de la cabecera de cada página
PAGE_FOOTER = r"PRUEBA DE ACCESO"      # una línea de corte que NO cierra el ejercicio
CONTINUATION_CUT_LINES = ("Instrucciones", r"OPCI[ÓO]N")  # cortes extra en la página siguiente
PART_GAP_PX = 20       # aire entre la parte de una página y la de la siguiente


# =============================================================================
# MENSAJES DE DEPURACIÓN
# =============================================================================

def print_stage(number: int, title: str) -> None:
    print(f"\n{'=' * 70}\nETAPA {number} / {TOTAL_STAGES}: {title}\n{'=' * 70}", flush=True)


def log(message: str) -> None:
    # flush: el mensaje aparece al momento, aunque la salida vaya a un archivo
    print(f"  {message}", flush=True)


# =============================================================================
# ETAPA 1 / 4: EXTRAER Y RENOMBRAR ARCHIVOS
# =============================================================================

def extract_files_from_zip(zip_path: Path) -> int:
    """Extrae un ZIP en su carpeta, borra los PDF de criterios de corrección
    y devuelve el número de PDF que quedan."""
    extract_path = EXAMS_PATH / zip_path.stem
    with ZipFile(zip_path, "r", metadata_encoding="cp850") as file:
        file.extractall(extract_path)
    for f in list(extract_path.rglob("*.pdf")):
        if "criterios" in f.name.lower():
            f.unlink(missing_ok=True)
    return len(list(extract_path.rglob("*.pdf")))


def flatten_exam_folders() -> dict:
    """Mueve los PDF de las subcarpetas a la carpeta de su año.
    Devuelve un diccionario {ruta nueva: ruta original}, relativas a ROOT."""
    original_paths = {}
    for folder in sorted(EXAMS_PATH.iterdir()):
        if not folder.is_dir():
            continue
        for f in sorted(folder.rglob("*.pdf")):
            # el nombre de las subcarpetas pasa a formar parte del nombre del archivo
            subfolder = str(f.relative_to(folder).parent).replace("/", " - ")
            dest = folder / f"{subfolder} - {f.name}"
            original_paths[str(dest.relative_to(ROOT))] = str(f.relative_to(ROOT))
            shutil.move(f, dest)
        # borrar las subcarpetas, ya sin PDF
        for item in list(folder.iterdir()):
            if item.is_dir():
                shutil.rmtree(item)
    return original_paths


def rename_and_track(file: Path, new_path: Path, original_paths: dict) -> None:
    """Renombra un archivo y actualiza su clave en original_paths."""
    original_paths[str(new_path.relative_to(ROOT))] = original_paths.pop(str(file.relative_to(ROOT)))
    shutil.move(file, new_path)


def run_stage_1() -> None:
    print_stage(1, "Extraer y renombrar archivos")

    # 1.1) comprobar que están todos los ZIP ANTES de borrar nada
    zip_files = [ZIP_FOLDER / f"{year}_fisica.zip" for year in YEARS]
    missing = [z.name for z in zip_files if not z.exists()]
    if missing:
        raise FileNotFoundError(f"Faltan archivos en {ZIP_FOLDER}: {', '.join(missing)}")
    log(f"ZIP encontrados: {len(zip_files)}")

    # 1.2) borrar la versión anterior de examenes_fisica y crearla de nuevo
    if EXAMS_PATH.exists():
        log(f"Borrando la versión anterior de {EXAMS_PATH.relative_to(ROOT)}")
        shutil.rmtree(EXAMS_PATH)
    EXAMS_PATH.mkdir(parents=True)

    # 1.3) extraer los PDF de cada año
    for index, zip_path in enumerate(zip_files, start=1):
        pdf_count = extract_files_from_zip(zip_path)
        log(f"[{index}/{len(zip_files)}] {zip_path.name}: {pdf_count} PDF")

    # 1.4) sacar los PDF de las subcarpetas, guardando su ruta original
    original_paths = flatten_exam_folders()
    log(f"PDF movidos a la carpeta de su año: {len(original_paths)}")

    # 1.5) borrar los criterios de corrección de 2020 (su nombre no dice "criterios")
    criteria_files = [f for f in (EXAMS_PATH / "2020_fisica").iterdir() if "fisica_C" in f.name]
    for file in criteria_files:
        file.unlink()
    original_paths = {k: v for k, v in original_paths.items() if "fisica_C" not in k}
    log(f"Criterios de corrección de 2020 borrados: {len(criteria_files)}")

    # 1.6) añadir año y asignatura al principio del nombre
    for file in sorted(EXAMS_PATH.rglob("*.pdf")):
        rename_and_track(file, file.with_name(f"{file.parent.name}_{file.name}"), original_paths)

    # 1.7) nombre definitivo: año_fisica_modelo_i.pdf
    for folder in sorted(EXAMS_PATH.iterdir()):
        for index, file in enumerate(sorted(folder.iterdir()), start=1):
            rename_and_track(file, file.with_name(f"{file.name[:11]}_modelo_{index}.pdf"), original_paths)
    log(f"PDF renombrados: {len(original_paths)}")

    # 1.8) exportar el CSV de rutas
    df_paths = (pd.DataFrame(original_paths.items(), columns=["renamed_path", "original_path"])
                .sort_values("renamed_path"))
    CSV_FOLDER.mkdir(parents=True, exist_ok=True)
    df_paths[["renamed_path", "original_path"]].to_csv(PATHS_CSV, index=False)
    log(f"Guardado {PATHS_CSV.relative_to(ROOT)} ({len(df_paths)} filas)")

    # 1.9) sobrescribir los PDF problemáticos (p. ej. 2014 modelo 2, escaneado)
    shutil.copytree(OVERWRITE_FOLDER, EXAMS_PATH, dirs_exist_ok=True)
    for file in sorted(OVERWRITE_FOLDER.rglob("*.pdf")):
        log(f"Sobrescrito: {file.name}")


# =============================================================================
# ETAPA 2 / 4: EXTRAER EL TEXTO DE LOS EJERCICIOS
# =============================================================================

def run_stage_2() -> None:
    print_stage(2, "Extraer el texto de los ejercicios")

    # 2.1) extraer el texto de cada examen y dividirlo en ejercicios
    rows = []
    exam_files = sorted(EXAMS_PATH.glob("*/*.pdf"))
    for index, exam_file in enumerate(exam_files, start=1):
        year = int(exam_file.parent.name[:4])
        exam_match = re.search(r"modelo_\d{1}", exam_file.stem)
        exam = exam_match[0] if exam_match else None
        exercises = fisica_parser.split_exercises(fisica_parser.extract_text(exam_file), year)
        rows += [{"year": year, "exam": exam, "subject": "física",
                  "statement": ex, "file": exam_file.name} for ex in exercises]
        log(f"[{index}/{len(exam_files)}] {exam_file.name}: {len(exercises)} ejercicios")
    df = pd.DataFrame(rows)

    # 2.2) separar el número de ejercicio del enunciado
    df["exercise_number"], df["statement"] = zip(*df.apply(fisica_parser.get_exercise_number, axis=1))

    # 2.3) limpiar los enunciados (cabeceras de página, "OPCIÓN B"...)
    df["statement"] = df.apply(lambda row: fisica_parser.clean_exercise_statement(row.statement, row.year), axis=1)

    # 2.4) exportar
    df.to_csv(STATEMENTS_CSV, index=False, encoding="utf-8")
    log(f"Guardado {STATEMENTS_CSV.relative_to(ROOT)} ({len(df)} ejercicios)")


# =============================================================================
# ETAPA 3 / 4: CLASIFICAR LOS EJERCICIOS POR TEMA
# =============================================================================

def load_json(json_file: Path) -> dict:
    with open(json_file, encoding="utf-8") as file:
        return json.load(file)


def normalize_statement(statement: str) -> str:
    # convertir saltos de línea (y espacios repetidos) en un solo espacio
    statement = re.sub(r"\s+", " ", statement)

    # Vocales acentuadas (minúsculas y mayúsculas) → sin acentuar
    accent_table = str.maketrans(
        "áéíóúàèìòùäëïöüâêîôûÁÉÍÓÚÀÈÌÒÙÄËÏÖÜÂÊÎÔÛ",
        "aeiouaeiouaeiouaeiouAEIOUAEIOUAEIOUAEIOU"
        )

    return statement.translate(accent_table)


def classify_exercise(row, topic_keywords: dict, topics_by_exercise_number: dict) -> list:
    """Devuelve el tema con más coincidencias de keywords (varios si empatan,
    lista vacía si no hay ninguna)."""
    statement = normalize_statement(row.statement)
    year = row.year

    # los temas posibles dependen del periodo y del número de ejercicio
    if 2017 <= year <= 2019:    # A1, A2, A3, A4, B1, B2, B3, B4
        exam_model = "modelo_17-20"
        exercise_number = row.exercise_number[1]
    elif year == 2020:          # 1, 2, 3, 4, 5, 6, 7, 8
        exam_model = "modelo_17-20"
        exercise_number = row.exercise_number[0]
    elif 2021 <= year <= 2026:  # A1, A2, B1... D2 (2021-24); A), B), C), D) (2025+)
        exam_model = "modelo_2021-"
        exercise_number = row.exercise_number[0]
    else:
        exam_model = "modelo_2010-2016"
        exercise_number = "all_exercises"
    possible_topics = topics_by_exercise_number[exam_model][exercise_number]

    # puntuar cada tema por el número de coincidencias
    topic_scores = {}
    for topic in possible_topics:
        pattern = re.compile("|".join(topic_keywords[topic]), flags=re.IGNORECASE)
        matches_count = len(pattern.findall(statement))
        if matches_count:
            topic_scores[topic] = matches_count

    if not topic_scores:
        return []
    best = max(topic_scores.values())
    return [t for t, v in topic_scores.items() if v == best]


def run_stage_3() -> None:
    print_stage(3, "Clasificar los ejercicios por tema")

    # 3.1) cargar los enunciados y los JSON de keywords y temas
    df = pd.read_csv(STATEMENTS_CSV)
    topic_keywords = load_json(KEYWORDS_JSON)
    topics_by_exercise_number = load_json(TOPICS_JSON)
    log(f"Ejercicios cargados: {len(df)}. Temas con keywords: {len(topic_keywords)}")

    # 3.2) clasificar cada ejercicio (dtype object: cada celda guarda una lista)
    df["topic"] = pd.Series(index=df.index, dtype="object")
    for idx, row in df.iterrows():
        try:
            df.at[idx, "topic"] = classify_exercise(row, topic_keywords, topics_by_exercise_number)
        except Exception as e:
            log(f"ERROR {row.year} - {row.exam} - {row.exercise_number}: {e}")

    # 3.3) una fila por tema: los ejercicios con empate se repiten
    exercises_count = len(df)
    df = df.explode("topic")
    log(f"Filas añadidas por empate de temas: {len(df) - exercises_count}")

    # 3.4) añadir columna con nombre del tema acentuado
    TEMAS_FISICA = {
    "campo_gravitatorio": "campo gravitatorio",
    "plano_inclinado": "plano inclinado",
    "campo_electrico": "campo eléctrico",
    "campo_magnetico": "campo magnético",
    "induccion_magnetica": "inducción magnética",
    "movimiento_ondulatorio": "movimiento ondulatorio",
    "movimiento_armonico_simple": "movimiento armónico simple",
    "optica_fisica": "óptica física",
    "optica_geometrica": "óptica geométrica",
    "fisica_nuclear": "física nuclear",
    "fisica_moderna": "física moderna",
    }

    df["topic_denormalized"] = df.topic.apply(lambda x: TEMAS_FISICA.get(x))

    # 3.5) resumen por tema y ejercicios sin clasificar
    for topic, count in df.topic.value_counts().items():
        log(f"    {topic}: {count}")
    unclassified = df[df.topic.isna()]
    log(f"Ejercicios sin clasificar: {len(unclassified)}")
    for row in unclassified.itertuples():
        log(f"    {row.year} - {row.exam} - {row.exercise_number}")

    # 3.6) exportar
    df.to_csv(CLASSIFIED_CSV, index=False, encoding="utf-8")
    log(f"Guardado {CLASSIFIED_CSV.relative_to(ROOT)} ({len(df)} filas)")


# =============================================================================
# ETAPA 4 / 4: RECORTAR LAS IMÁGENES DE LOS EJERCICIOS
# =============================================================================

def get_exercise_boxes(file):
    # patrón de detección de comienzo de ejercicio
    # en función del periodo del examen
    subject , year, exam = fisica_parser.get_exam_info(file)

    # pattern to split exercises depending on exercise year period

    if year <= 2020:
        pattern = r"^\d{1}\."  # 1.
    elif year == 2021:
        pattern = r"^[A-D]\.[1-2]" # A.1
    elif year <= 2024:
        pattern = r"^[A-D][1-2]\.?" # A1.
    else:
        pattern = r"[A-D]\)"


    exercise_positions_list = []
    with pdfplumber.open(file) as pdf:
        for page_index, p in enumerate(pdf.pages[:2]):
            # se busca el patrón al comienzo de cada línea; las coordenadas
            # de la línea (x0, top) son las de su primer carácter
            for line in p.extract_text_lines():
                match = re.match(pattern, line["text"])
                if match:
                    exercise_positions_list.append({
                        "x0": line["x0"],
                        "top": line["top"],
                        "bottom": line["bottom"],
                        "text": match[0],
                        "page": page_index,
                        "exercise_info" : (subject, year, exam)
                    })

    return exercise_positions_list


def render_region(page, bbox):
    """Renderiza la zona bbox (en puntos PDF) de la página y la recorta en vertical
    a la tinta. Devuelve una imagen de Pillow, o None si la zona está en blanco."""
    # RENDERIZAR (rasterizar): las instrucciones de dibujo del PDF se pintan
    # sobre una cuadrícula de píxeles. A 300 dpi, 1 punto ≈ 4,17 píxeles.
    # to_image() devuelve un PageImage de pdfplumber (un envoltorio pensado
    # para depurar); la imagen de Pillow de verdad está dentro, en .original.
    # Desde aquí: coordenadas de Pillow, origen arriba a la izquierda, en píxeles.
    img = page.crop(bbox).to_image(resolution=RESOLUTION).original

    # RECORTE FINO A LA TINTA (solo en vertical), para que el aire de arriba
    # y de abajo lo decida solo PADDING_PX.
    #    - convert("L"): escala de grises, 0 = negro, 255 = blanco
    #    - point(): máscara invertida → tinta = 255, fondo = 0
    #    - getbbox() da la caja de lo que NO es 0 (por eso se invierte: en la
    #      imagen original el fondo blanco tampoco es 0)
    mask = img.convert("L").point(lambda p: 255 if p < INK_THRESHOLD else 0)
    ink_box = mask.getbbox()   # (izq, arriba, der, abajo) o None si está en blanco
    if not ink_box:
        return None
    # se recorta la imagen original (no la máscara), con el ancho completo
    return img.crop((0, ink_box[1], img.width, ink_box[3]))


def continuation_bbox(page, x0, bottom_limit, pattern):
    """Caja de la continuación de un ejercicio en la parte de arriba de la página
    siguiente, o None si no hay continuación.

    La continuación es el texto que hay por debajo de la cabecera de la página
    (la línea "CURSO 20XX-20XX") y por encima de la primera línea de corte
    (inicio de otro ejercicio, "PREGUNTA", "OPCIÓN B", "Instrucciones"...) o de
    bottom_limit (inicio del siguiente ejercicio, si está en esta página).
    """
    lines = page.extract_text_lines()

    # fin de la cabecera: bottom de la línea "CURSO 20XX-20XX" (si la hay;
    # en algunos exámenes la cabecera es una imagen y no tiene texto)
    header_bottoms = [l["bottom"] for l in lines if re.search(HEADER_END, l["text"])]
    top = max(header_bottoms) if header_bottoms else 0

    # la primera línea de corte por debajo de la cabecera cierra la continuación
    for line in lines:
        if line["top"] > top and line["top"] < bottom_limit and re.search(pattern, line["text"]):
            bottom_limit = line["top"]
            break

    words = [w for w in page.extract_words() if top < w["top"] < bottom_limit]
    if not words:
        return None

    return [
        max(x0 - SIDE_MARGIN, 0),
        max(min(w["top"] for w in words) - TOP_MARGIN, top),
        page.width - 2,
        min(max(w["bottom"] for w in words), page.height),
    ]


def crop_exercises(pdf_path, df, start_coordinates, output_folder:str | Path) -> None:
    """Recorta cada ejercicio del examen y lo guarda como PNG.

    start_coordinates: lista de dicts con 'page' (índice de página), 'top', 'bottom', 'x0'
                       de la línea con la que empieza cada ejercicio.
    output_folder: carpeta donde se guardan ejercicio_01.png, ejercicio_02.png...

    Recordatorio de coordenadas en pdfplumber: el origen (0, 0) está en la esquina
    SUPERIOR izquierda y "top" crece hacia abajo. Número más grande = más abajo.
    Todo va en puntos PDF (1 pt = 1/72 de pulgada) hasta el paso 5; a partir de
    ahí, la imagen es de Pillow y todo va en píxeles.

    Idea general:
      paso 1: límite inferior provisional y zona "en bruto"
      paso 2: se afina el límite (cabeceras / pies)
      paso 3: borde inferior real = última palabra por encima del límite
      paso 4: borde superior sin pisar el texto de arriba
      paso 5: imagen recortada a la tinta
      paso 6: continuación en la página siguiente (si el ejercicio no cabe en una)
      pasos 7-9: margen blanco, contorno y guardado
    """

    # filtered dataframe for file
    df = df[df.file == pdf_path.name].sort_values("exercise_number")
    # one row per exercise, joining its topics
    topics_by_exercise = (df.groupby("exercise_number")["topic_denormalized"]
                          .agg(lambda s: ", ".join(s.dropna()).replace("_", " ")))

    # la carpeta se prepara una sola vez (acepta str o Path)
    destination_folder = Path(output_folder)
    destination_folder.mkdir(exist_ok=True, parents=True)

    # líneas que cierran un ejercicio: inicio de otro ejercicio y líneas de corte
    pattern = re.compile("|".join(CUT_LINES))
    # en la página siguiente, además, cierran la continuación "Instrucciones" y
    # "OPCIÓN B" (exámenes antiguos: la página 2 empieza con la otra opción)
    pattern_continuacion = re.compile("|".join(CUT_LINES + CONTINUATION_CUT_LINES))

    with pdfplumber.open(pdf_path) as pdf:
        # ordenamos por página y luego por altura, por si vienen desordenados.
        # La clave es una tupla: Python compara primero la página y, si empatan,
        # la altura. Resultado: orden de lectura del examen. Importa porque más
        # abajo se da por hecho que el ejercicio index + 1 es el siguiente.
        start_coordinates = sorted(start_coordinates, key=lambda w: (w["page"], w["top"]))
        
        for index, exercise_start in enumerate(start_coordinates):
            page = pdf.pages[exercise_start["page"]]

            # 1) LÍMITE INFERIOR PROVISIONAL: el "top" de la línea con la que empieza
            #    el siguiente ejercicio, si está en la misma página; si no (o si
            #    este es el último), el final de la página
            next_exercise = start_coordinates[index + 1] if index + 1 < len(start_coordinates) else None
            if next_exercise and next_exercise["page"] == exercise_start["page"]:
                limite_inf = next_exercise["top"]
            else:
                limite_inf = page.height

            # zona "en bruto" del ejercicio: de su inicio al límite provisional.
            # page.crop() no pinta nada: es una "ventana" sobre la página, y sus
            # objetos conservan las coordenadas de la página completa (no empiezan
            # en 0), por eso luego se pueden comparar con limite_inf directamente
            zone = page.crop((0, exercise_start["top"], page.width, limite_inf))

            # 2) AFINAR EL LÍMITE: se comprueba cada línea de la zona, de arriba abajo.
            #    Si una línea es de corte ("PREGUNTA 2.- ...", pie "PRUEBA DE ACCESO..."),
            #    el ejercicio termina justo por encima de ella: limite_inf pasa a ser
            #    el "top" de esa línea.
            #    - top > inicio + 1: la línea tiene que estar POR DEBAJO de la primera
            #      línea del ejercicio. Así se salta la propia línea de inicio (el
            #      ejercicio 5 de 2025+ empieza por "PREGUNTA 5.-" y, sin esto, se
            #      cortaría a sí mismo y saldría vacío). El +1 es un punto de margen
            #      por si dos funciones calculan esa línea con unas décimas de diferencia.
            #    - break: con la primera que aparece (la más alta) ya tenemos el límite;
            #      si siguiéramos, podríamos bajar hasta un pie y meter cabeceras.
            #    OJO: aquí solo cambia el NÚMERO limite_inf; el objeto zone sigue
            #    siendo la zona en bruto. El límite nuevo se aplica en el paso 3.
            #    cortado_en_pagina: True si el ejercicio termina en esta página
            #    (siguiente ejercicio o línea de corte); si no, puede seguir en la
            #    página siguiente (paso 6).
            cortado_en_pagina = limite_inf < page.height
            for line in zone.extract_text_lines():
                if line["top"] > (exercise_start["top"] + 1) and re.search(pattern, line["text"]):
                    limite_inf = line["top"]
                    # un pie de página ("PRUEBA DE ACCESO") no cierra el ejercicio
                    cortado_en_pagina = not re.search(PAGE_FOOTER, line["text"])
                    break

            # 3) BORDE INFERIOR REAL: se sacan las palabras de la zona en bruto y se
            #    filtran con el límite afinado (solo las que empiezan por encima).
            #    bottom_real es el "bottom" de la palabra que queda más abajo.
            #    Se usa < y no <= porque page.crop() incluye lo que TOCA el borde:
            #    la primera línea de lo que viene después tiene top == limite_inf.
            #    (Solo cuenta texto: una figura por debajo de la última palabra se cortaría.)
            zone_words = [w for w in zone.extract_words() if w["top"] < limite_inf]
            bottom_real = max(w["bottom"] for w in zone_words)

            # caja de recorte [izquierda, arriba, derecha, abajo], en puntos PDF.
            # Es lista y no tupla porque el paso 4 modifica bbox[1].
            # max(..., 0) y min(..., page.height) evitan salirse de la página.
            bbox = [
                max(exercise_start["x0"] - SIDE_MARGIN, 0),
                max(exercise_start["top"] - TOP_MARGIN, 0),
                page.width - 2,
                min(bottom_real - BOTTOM_TRIM, page.height),
            ]

            # 4) BORDE SUPERIOR SIN PISAR EL TEXTO DE ARRIBA.
            #    En resumen: deja TOP_MARGIN de aire por arriba, salvo que eso
            #    le haga comerse la línea de encima; en ese caso, deja el aire que haya.
            #    - se buscan en TODA la página (no en zone) las palabras que terminan
            #      por encima del inicio del ejercicio, y se guardan sus "bottom"
            #    - max(bottoms_above) = la palabra más pegada al ejercicio por arriba
            #    - de los dos candidatos (el del margen y el de esa palabra + 0.5)
            #      gana el MAYOR, que es el que queda más abajo en la página.
            #      Ej.: inicio en 200 → margen en 192. Si la palabra de arriba acaba
            #      en 180, gana 192 (hay sitio); si acaba en 195, gana 195.5.
            #    - if bottoms_above: si no hay nada encima, la lista está vacía y
            #      max([]) daría error
            bottoms_above = [
                w["bottom"] for w in page.extract_words()
                if w["bottom"] <= exercise_start["top"]
            ]
            if bottoms_above:
                bbox[1] = max(bbox[1], max(bottoms_above) + 0.5)

            # 5) IMAGEN de la zona, recortada en vertical a la tinta
            #    (ver render_region)
            partes = [render_region(page, bbox)]

            # 6) CONTINUACIÓN EN LA PÁGINA SIGUIENTE: si el ejercicio llega al final
            #    de la página sin que nada lo cierre, se busca su continuación en la
            #    parte de arriba de la página siguiente (ver continuation_bbox).
            #    Si el siguiente ejercicio empieza en esa página, la continuación
            #    termina como mucho en su "top".
            next_page_index = exercise_start["page"] + 1
            if not cortado_en_pagina and next_page_index < len(pdf.pages):
                next_page = pdf.pages[next_page_index]
                if next_exercise and next_exercise["page"] == next_page_index:
                    limite_siguiente = next_exercise["top"]
                else:
                    limite_siguiente = next_page.height
                cont_bbox = continuation_bbox(next_page, exercise_start["x0"],
                                              limite_siguiente, pattern_continuacion)
                if cont_bbox:
                    partes.append(render_region(next_page, cont_bbox))

            # se apilan las partes en vertical, separadas por PART_GAP_PX
            partes = [p for p in partes if p is not None]
            img = Image.new(
                "RGB",
                (max(p.width for p in partes),
                 sum(p.height for p in partes) + PART_GAP_PX * (len(partes) - 1)),
                "white",
            )
            y = 0
            for parte in partes:
                img.paste(parte, (0, y))
                y += parte.height + PART_GAP_PX

            # 7) BORDE BLANCO.
            #    border=(horizontal, vertical), como fila por columna:
            #    0 px a izquierda/derecha, PADDING_PX arriba/abajo
            #    (con 4 valores: izquierda, arriba, derecha, abajo)
            img = ImageOps.expand(img, border=(0, PADDING_PX), fill="white")

            # 7b) FOOTER: grey line + text below the exercise
            # get exercise info: subject, year, exam
            year, subject, exam= df[["year", "subject", "exam"]].iloc[0]
            exam = exam.replace("_", " ").title()
            year = int(year)
            # get exercise number and topic            
            ex_number = topics_by_exercise.index[index]
            topic = topics_by_exercise.iloc[index]
            # create footer
            footer_text = f"{subject.title()} - {year} - {exam}, ejercicio {ex_number}"
            if topic:
                footer_text += f", {topic}"
            # fuente del pie: DejaVu Sans Bold (libre, licencia en fonts/DejaVu-LICENSE.txt),
            # cargada desde la carpeta fonts/ del proyecto (ROOT / "fonts/DejaVuSans-Bold.ttf")
            font = ImageFont.truetype(ROOT / "fonts/DejaVuSans-Bold.ttf", size=32)
            pad = 12           # horizontal margin (left of the text)
            top_pad = 30       # space between the horizontal line and the text
            bottom_pad = 30    # space between the text and the bottom of the frame
            # real height of the text
            _, text_top, _, text_bottom = font.getbbox(footer_text)
            footer_height = top_pad + (text_bottom - text_top) + bottom_pad
            with_footer = Image.new("RGB", (img.width, img.height + footer_height), "white")
            with_footer.paste(img, (0, 0))
            draw = ImageDraw.Draw(with_footer)
            draw.line([(0, img.height), (img.width, img.height)], fill="#999", width=1)
            # - text_top: the bbox does not start at 0 (font ascent), so we shift it
            draw.text((pad, img.height + top_pad - text_top), footer_text, fill="black", font=font)
            img = with_footer

            # 8) margen extra para el contorno: el grosor del trazo más un tercio del
            #    radio, para que la curva de las esquinas no pise el texto
            margen_borde = BORDER_WIDTH + CORNER_RADIUS // 3
            img = ImageOps.expand(img, border=margen_borde, fill="white")

            # 9) contorno negro con esquinas redondeadas, dibujado sobre ese margen.
            #    La caja termina en width-1 / height-1 porque los píxeles van de 0 a width-1
            ImageDraw.Draw(img).rounded_rectangle(
                (0, 0, img.width - 1, img.height - 1),
                radius=CORNER_RADIUS,
                outline="black",
                width=BORDER_WIDTH,
            )
            # :02d → entero con 2 cifras rellenado con ceros (01, 02...), para que el
            # orden alfabético de los archivos coincida con el numérico
            img.save(destination_folder / f"ejercicio_{index + 1:02d}.png")


def crop_and_assign_into_df(file: Path, df: pd.DataFrame) -> int:
    """Recorta los ejercicios de un examen y anota en df (lo modifica) la ruta
    de cada imagen. Devuelve el número de imágenes generadas."""
    exercises = fisica_parser.get_exercise_numbers(file, df)
    box_positions = get_exercise_boxes(file)
    if len(exercises) != len(box_positions):
        log(f"AVISO {file.name}: {len(exercises)} ejercicios en el CSV, "
            f"{len(box_positions)} detectados en el PDF")

    # borrar las imágenes anteriores y recortar las nuevas
    images_folder = file.parent / f"{file.stem}_exercise_images"
    if images_folder.exists():
        shutil.rmtree(images_folder)
    crop_exercises(file, df, box_positions, images_folder)

    # renombrar cada imagen con su número de ejercicio
    for ex, img_file in zip(exercises, sorted(images_folder.iterdir())):
        shutil.move(img_file, images_folder / f"{file.stem}_ejercicio_{ex}.png")

    # asignar a cada ejercicio la ruta de su imagen
    subject, year, exam = fisica_parser.get_exam_info(file)
    mask = (df.year == year) & (df.exam == exam)
    image_files = sorted(images_folder.iterdir())
    for ex, img_path in zip(exercises, image_files):
        exercise_mask = mask & (df.exercise_number == ex)
        df.loc[exercise_mask, "img_path"] = str(img_path.relative_to(ROOT))
        df.loc[exercise_mask, "subject"] = subject
    return len(image_files)


def run_stage_4() -> None:
    print_stage(4, "Recortar las imágenes de los ejercicios")

    # 4.1) cargar los ejercicios clasificados y ordenar las columnas
    df = pd.read_csv(CLASSIFIED_CSV)
    df = df[["year", "exam", "subject", "exercise_number", "topic_denormalized", "statement", "file"]].copy()
    # sin imagen hasta que se recorte: si un examen falla, sus filas quedan en None
    df["img_path"] = None

    # 4.2) recortar todos los exámenes; si uno falla, se avisa y se sigue
    exam_files = sorted(EXAMS_PATH.rglob("*.pdf"))
    images_count = 0
    failed_files = []
    for index, file in enumerate(exam_files, start=1):
        try:
            cropped_count = crop_and_assign_into_df(file, df)
            images_count += cropped_count
            log(f"[{index}/{len(exam_files)}] {file.name}: {cropped_count} imágenes")
        except Exception as e:
            failed_files.append(file.name)
            log(f"[{index}/{len(exam_files)}] ERROR {file.name}: {e}")

    # 4.3) resumen
    log(f"Imágenes generadas: {images_count}. Exámenes con error: {len(failed_files)}")
    log(f"Filas sin imagen: {df.img_path.isna().sum()}")

    # 4.4) exportar
    df.to_csv(IMAGES_CSV, index=False, encoding="utf-8")
    log(f"Guardado {IMAGES_CSV.relative_to(ROOT)} ({len(df)} filas)")


# =============================================================================
# EJECUCIÓN
# =============================================================================

def main() -> None:
    pipeline_start = time.perf_counter()
    stages = [run_stage_1, run_stage_2, run_stage_3, run_stage_4]
    for number, run_stage in enumerate(stages, start=1):
        stage_start = time.perf_counter()
        run_stage()
        log(f"Etapa {number} / {TOTAL_STAGES} completada en {time.perf_counter() - stage_start:.1f} s")
    print(f"\nProceso completado en {time.perf_counter() - pipeline_start:.1f} s", flush=True)


if __name__ == "__main__":
    main()
