"""Pipeline completo de los exámenes de química (antes, notebooks 01 a 04).

Etapas:
  1 / 4  Extraer los PDF de los ZIP y renombrarlos (año_quimica_modelo_i.pdf)
  2 / 4  Extraer el texto de los ejercicios      -> CSV/quimica/quimica_statements.csv
  3 / 4  Clasificar los ejercicios por tema      -> CSV/quimica/quimica_classified.csv
  4 / 4  Recortar la imagen de cada ejercicio    -> CSV/quimica/quimica_classified_images.csv

Uso:
  python notebooks_quimica/quimica_pipeline.py

OJO: la etapa 1 borra PDF/examenes_quimica y la crea de nuevo, y cada etapa
sobrescribe su CSV.
"""

import json
import re
import shutil
import time
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import pdfplumber
import quimica_parser as parser  # notebooks_quimica/quimica_parser.py
from PIL import Image, ImageDraw, ImageFont, ImageOps
from pypdf import PdfWriter

# =============================================================================
# CONFIGURACIÓN
# =============================================================================

# raíz del proyecto: la carpeta que contiene notebooks_quimica
ROOT = Path(__file__).resolve().parent.parent
SUBJECT = "quimica"

# entradas
ZIP_FOLDER = ROOT / "ZIP/quimica_zip_files"
KEYWORDS_JSON = ROOT / "JSON/quimica/quimica_keywords.json"
TOPICS_BY_NUMBER_JSON = ROOT / "JSON/quimica/quimica_topics_based_on_exercise_number.json"
FONT_PATH = ROOT / "fonts/DejaVuSans-Bold.ttf"  # licencia en fonts/DejaVu-LICENSE.txt

# salidas
EXAMS_PATH = ROOT / "PDF/examenes_quimica"
CSV_FOLDER = ROOT / "CSV/quimica"
PATHS_CSV = CSV_FOLDER / "quimica_original_paths.csv"
STATEMENTS_CSV = CSV_FOLDER / "quimica_statements.csv"
CLASSIFIED_CSV = CSV_FOLDER / "quimica_classified.csv"
IMAGES_CSV = CSV_FOLDER / "quimica_classified_images.csv"

YEARS = range(2010, 2027)
TOTAL_STAGES = 4

# --- Archivos (etapa 1) ---
# en 2012 cada opción del examen viene en un PDF distinto ("modelo 2.pdf" y
# "modelo 2b.pdf"): hay que fusionarlos
SPLIT_OPTIONS_YEAR = 2012
# PDF de 2012 que repiten las dos opciones ("modelo 6a y 6b.pdf", "modelo 3 a y b.pdf")
BOTH_OPTIONS_PATTERN = r"\d*a y \d*b"

# --- Clasificación (etapa 3) ---
FORMULATION_TOPIC = "Formulación"
# tema de los ejercicios en los que no aparece ninguna keyword
DEFAULT_TOPIC = "cantidad_quimica"

# nombre de cada tema en el pie de la imagen
FOOTER_TOPIC_NAMES = {
    "Formulación": "formulación",
    "acido_base": "ácido-base",
    "redox": "redox",
    "equilibrio_quimico": "equilibrio químico",
    "configuracion_electronica": "configuración electrónica",
    "reactividad_organica": "reactividad orgánica",
    "enlace_quimico": "enlace químico",
    "solubilidad": "solubilidad",
    "cantidad_quimica": "cantidad química",
    "termoquimica": "termoquímica",
    "propiedades_periodicas": "propiedades periódicas",
    "cinetica": "cinética",
}

# --- Parámetros del recorte (etapa 4) ---
SIDE_MARGIN = 10         # puntos de aire a la izquierda del número de ejercicio
TOP_MARGIN = 8           # puntos de aire por encima (si no hay texto encima)
BOTTOM_TRIM = 0          # puntos que se recortan por abajo (0: no se corta el texto)
RESOLUTION = 300         # dpi del PNG
PADDING_PX = 25          # aire blanco final, arriba y abajo, en píxeles
INK_THRESHOLD = 250      # en gris (0-255), más oscuro que esto cuenta como texto
# borde negro con esquinas redondeadas (en píxeles)
BORDER_WIDTH = 6
CORNER_RADIUS = 20
# pie de la imagen (en píxeles)
FOOTER_FONT_SIZE = 32
FOOTER_SIDE_PAD = 12     # a la izquierda del texto
FOOTER_LINE_GAP = 25     # entre el enunciado y la línea gris
FOOTER_TOP_PAD = 30      # entre la línea gris y el texto
FOOTER_BOTTOM_PAD = 30   # entre el texto y el final del pie

# líneas que marcan el final de un ejercicio aunque no empiecen otro (cabeceras
# de pregunta de 2025+ y encabezados/pies de página). Son expresiones regulares
CUT_LINES = ("PREGUNTA", "PRUEBA DE ACCESO", r"^BLOQUE [A-C]")

# continuación de un ejercicio en la página siguiente
HEADER_END_PATTERN = r"CURSO ?\d{4}-\d{4}"  # última línea de la cabecera de cada página
PAGE_FOOTER_PATTERN = r"PRUEBA DE ACCESO"   # una línea de corte que NO cierra el ejercicio
CONTINUATION_CUT_LINES = ("Instrucciones", r"OPCI[ÓO]N")  # cortes extra en la página siguiente
PARTS_GAP_PX = 20        # aire entre la parte de una página y la de la siguiente

# inicio de un ejercicio, según el periodo del examen: {último año: patrón}
DASHES = r"[-‐‑‒–—―−﹘﹣－]"
EXERCISE_START_PATTERNS = {
    2019: rf"\d{{1}}\.\s*{DASHES}",                    # 3.-
    2024: r"[A-C]\d{1}\.",                             # B2.
    2026: rf"\d{{1}}[AB]\.|PREGUNTA 5\.\s*{DASHES}",   # 4A.  /  PREGUNTA 5.-
}


# =============================================================================
# MENSAJES DE DEPURACIÓN
# =============================================================================

def print_stage(number: int, title: str) -> None:
    print(f"\n{'=' * 70}\nETAPA {number} / {TOTAL_STAGES}: {title}\n{'=' * 70}", flush=True)


def log(message: str) -> None:
    # flush: el mensaje aparece al momento, aunque la salida vaya a un archivo
    print(f"  {message}", flush=True)


def relative(path: Path) -> str:
    """Ruta relativa a la raíz del proyecto, como texto."""
    return str(path.relative_to(ROOT))


# =============================================================================
# ETAPA 1 / 4: EXTRAER Y RENOMBRAR ARCHIVOS
# =============================================================================

def is_criteria_file(file: Path) -> bool:
    """True para los PDF con criterios de corrección."""
    return "criterios" in file.name.lower() or re.search(r"CRI|_C_", file.name) is not None


def extract_files_from_zip(zip_path: Path) -> int:
    """Extrae un ZIP en su carpeta, borra los criterios de corrección y devuelve
    el número de PDF que quedan."""
    extract_path = EXAMS_PATH / zip_path.stem
    with ZipFile(zip_path, "r", metadata_encoding="cp850") as file:
        file.extractall(extract_path)
    for f in list(extract_path.rglob("*.pdf")):
        if is_criteria_file(f):
            f.unlink()
    return len(list(extract_path.rglob("*.pdf")))


def flatten_exam_folders() -> dict:
    """Mueve los PDF de las subcarpetas a la carpeta de su año.
    Devuelve un diccionario {ruta nueva: ruta original}, relativas a ROOT."""
    original_paths = {}
    for folder in sorted(EXAMS_PATH.iterdir()):
        for index, f in enumerate(sorted(folder.rglob("*.pdf")), start=1):
            # el índice evita que se pisen los archivos que se llaman igual en
            # subcarpetas distintas; desaparece en el nombre definitivo
            dest = folder / f"{f.stem}_{index}.pdf"
            original_paths[relative(dest)] = relative(f)
            shutil.move(f, dest)
        # borrar las subcarpetas, ya sin PDF
        for item in list(folder.iterdir()):
            if item.is_dir():
                shutil.rmtree(item)
    return original_paths


def merge_split_options(original_paths: dict) -> int:
    """Fusiona los PDF de las opciones A y B de cada modelo de 2012 y devuelve el
    número de exámenes resultantes. En original_paths queda el último PDF fusionado."""
    folder = EXAMS_PATH / f"{SPLIT_OPTIONS_YEAR}_{SUBJECT}"
    for f in list(folder.glob("*.pdf")):
        if re.search(BOTH_OPTIONS_PATTERN, f.name):
            f.unlink()
            del original_paths[relative(f)]

    files = sorted(folder.glob("*.pdf"))
    model_numbers = sorted({re.search(r"modelo (\d)", f.name)[1] for f in files})
    for number in model_numbers:
        merged_path = folder / f"{folder.name}_modelo_{number}.pdf"
        model_files = [f for f in files if f"modelo {number}" in f.name]
        writer = PdfWriter()
        for f in model_files:
            writer.append(f)
            original_paths[relative(merged_path)] = original_paths.pop(relative(f))
        writer.write(merged_path)
        writer.close()
        for f in model_files:
            f.unlink()
    return len(model_numbers)


def rename_and_track(file: Path, new_path: Path, original_paths: dict) -> None:
    """Renombra un archivo y actualiza su clave en original_paths."""
    original_paths[relative(new_path)] = original_paths.pop(relative(file))
    shutil.move(file, new_path)


def run_stage_1() -> None:
    print_stage(1, "Extraer y renombrar archivos")

    # 1.1) comprobar que está todo lo necesario ANTES de borrar nada
    zip_files = [ZIP_FOLDER / f"{year}_{SUBJECT}.zip" for year in YEARS]
    missing = [relative(f) for f in [*zip_files, KEYWORDS_JSON, TOPICS_BY_NUMBER_JSON, FONT_PATH]
               if not f.exists()]
    if missing:
        raise FileNotFoundError(f"Faltan archivos: {', '.join(missing)}")
    log(f"ZIP encontrados: {len(zip_files)}")

    # 1.2) borrar la versión anterior de examenes_quimica y crearla de nuevo
    if EXAMS_PATH.exists():
        log(f"Borrando la versión anterior de {relative(EXAMS_PATH)}")
        shutil.rmtree(EXAMS_PATH)
    EXAMS_PATH.mkdir(parents=True)

    # 1.3) extraer los PDF de cada año
    for index, zip_path in enumerate(zip_files, start=1):
        pdf_count = extract_files_from_zip(zip_path)
        log(f"[{index}/{len(zip_files)}] {zip_path.name}: {pdf_count} PDF")

    # 1.4) sacar los PDF de las subcarpetas, guardando su ruta original
    original_paths = flatten_exam_folders()
    log(f"PDF movidos a la carpeta de su año: {len(original_paths)}")

    # 1.5) fusionar las opciones A y B de los exámenes de 2012
    merged_count = merge_split_options(original_paths)
    log(f"Exámenes de {SPLIT_OPTIONS_YEAR} fusionados: {merged_count}")

    # 1.6) nombre definitivo: año_quimica_modelo_i.pdf
    for folder in sorted(EXAMS_PATH.iterdir()):
        for index, file in enumerate(sorted(folder.glob("*.pdf")), start=1):
            rename_and_track(file, folder / f"{folder.name}_modelo_{index}.pdf", original_paths)
    log(f"PDF renombrados: {len(original_paths)}")

    # 1.7) exportar el CSV de rutas
    df_paths = (pd.DataFrame(original_paths.items(), columns=["renamed_path", "original_path"])
                .sort_values("renamed_path"))
    CSV_FOLDER.mkdir(parents=True, exist_ok=True)
    df_paths.to_csv(PATHS_CSV, index=False)
    log(f"Guardado {relative(PATHS_CSV)} ({len(df_paths)} filas)")


# =============================================================================
# ETAPA 2 / 4: EXTRAER EL TEXTO DE LOS EJERCICIOS
# =============================================================================

def get_exam_information(file: Path) -> tuple[int, str]:
    """Año y modelo de un examen, a partir del nombre del archivo."""
    match = re.fullmatch(rf"(\d{{4}})_{SUBJECT}_(modelo_\d+)", file.stem)
    if match is None:
        raise ValueError(f"nombre de archivo inesperado: {file.name}")
    return int(match[1]), match[2]


def remove_option_b_lines(statement: str) -> str:
    """Quita la cabecera "Opción B", que queda al final del último ejercicio de la A."""
    lines = [line for line in statement.split("\n") if not re.search(r"Opci[óo]n B", line)]
    return "\n".join(lines).strip()


def parse_exam_into_df(file: Path) -> pd.DataFrame:
    """Extrae los ejercicios de un examen, uno por fila."""
    year, exam = get_exam_information(file)
    exam_text = parser.extract_text_from_file(file)
    exercises = parser.split_exercises(exam_text, parser.get_exam_period(year))

    df = pd.DataFrame({
        "year": year,
        "exam": exam,
        "subject": SUBJECT,
        "statement": [parser.normalize_statement(exercise) for exercise in exercises],
        "file": relative(file),
    })
    # separar el número de ejercicio del enunciado
    df["exercise_number"], df["statement"] = zip(*df.apply(parser.get_exercise_number, axis=1))
    df["statement"] = df.statement.apply(remove_option_b_lines)
    return df[["year", "exam", "subject", "exercise_number", "statement", "file"]]


def run_stage_2() -> None:
    print_stage(2, "Extraer el texto de los ejercicios")

    # 2.1) extraer el texto de cada examen y dividirlo en ejercicios;
    #      si un examen falla, se avisa y se sigue
    exam_dfs = []
    exam_files = sorted(EXAMS_PATH.rglob("*.pdf"))
    for index, file in enumerate(exam_files, start=1):
        try:
            exam_df = parse_exam_into_df(file)
            exam_dfs.append(exam_df)
            log(f"[{index}/{len(exam_files)}] {file.name}: {len(exam_df)} ejercicios")
        except Exception as e:
            log(f"[{index}/{len(exam_files)}] ERROR {file.name}: {e}")
    df = pd.concat(exam_dfs)

    # 2.2) exportar
    df.to_csv(STATEMENTS_CSV, index=False, encoding="utf-8")
    log(f"Guardado {relative(STATEMENTS_CSV)} ({len(df)} ejercicios)")


# =============================================================================
# ETAPA 3 / 4: CLASIFICAR LOS EJERCICIOS POR TEMA
# =============================================================================

def load_json(json_file: Path) -> dict:
    with open(json_file, encoding="utf-8") as file:
        return json.load(file)


def get_candidate_topics(exercise_number: str, year: int, topics_by_number: dict) -> list:
    """Temas a los que puede pertenecer un ejercicio, según su número y el año.
    Las claves del JSON son "2,3,4" y "5,6" hasta 2019, la letra del bloque (B, C)
    hasta 2024, y "1", "2", "3", "4A", "4B" y "5" desde 2025."""
    if year <= 2019:
        if exercise_number[0] == "1":
            return [FORMULATION_TOPIC]
        key = "2,3,4" if exercise_number[0] in "234" else "5,6"
        return topics_by_number["modelo_2010_2019"][key]

    if year <= 2024:
        if exercise_number[0] == "A":
            return [FORMULATION_TOPIC]
        return topics_by_number["modelo_2020_2024"][exercise_number[0]]

    if exercise_number == "4A":
        return [FORMULATION_TOPIC]
    key = exercise_number if exercise_number[0] == "4" else exercise_number[0]
    return topics_by_number["modelo_2025+"][key]


def get_topics_by_keywords(statement: str, candidate_topics: list, topic_keywords: dict) -> list:
    """Devuelve los candidatos con más coincidencias de keywords (varios si hay
    empate), o una lista vacía si no hay ninguna."""
    statement = parser.normalize_statement(statement)
    topic_scores = {}
    for topic in candidate_topics:
        pattern = "|".join(topic_keywords[topic]["topic_kw"])
        score = len(re.findall(pattern, statement, flags=re.IGNORECASE | re.DOTALL))
        if score:
            topic_scores[topic] = score
    return [t for t, score in topic_scores.items() if score == max(topic_scores.values())]


def classify_exercise(row, topics_by_number: dict, topic_keywords: dict) -> list:
    candidate_topics = get_candidate_topics(row.exercise_number, row.year, topics_by_number)
    if candidate_topics == [FORMULATION_TOPIC]:
        return candidate_topics
    return get_topics_by_keywords(row.statement, candidate_topics, topic_keywords)


def run_stage_3() -> None:
    print_stage(3, "Clasificar los ejercicios por tema")

    # 3.1) cargar los enunciados y los JSON
    df = pd.read_csv(STATEMENTS_CSV, dtype={"exercise_number": str})
    topic_keywords = load_json(KEYWORDS_JSON)
    topics_by_number = load_json(TOPICS_BY_NUMBER_JSON)
    log(f"Ejercicios cargados: {len(df)}")

    # 3.2) clasificar cada ejercicio (dtype object: cada celda guarda una lista)
    df["topic"] = pd.Series(index=df.index, dtype="object")
    for idx, row in df.iterrows():
        try:
            df.at[idx, "topic"] = classify_exercise(row, topics_by_number, topic_keywords)
        except Exception as e:
            log(f"ERROR {row.year} - {row.exam} - {row.exercise_number}: {e!r}")

    # 3.3) una fila por tema: los ejercicios con varios temas se repiten
    exercises_count = len(df)
    df = df.explode("topic")
    log(f"Filas añadidas por ejercicios con varios temas: {len(df) - exercises_count}")

    # 3.4) tema por defecto para los ejercicios sin ninguna keyword
    unclassified = df[df.topic.isna()]
    log(f"Ejercicios sin keywords, asignados a {DEFAULT_TOPIC}: {len(unclassified)}")
    for row in unclassified.itertuples():
        log(f"    {row.year} - {row.exam} - {row.exercise_number}")
    df["topic"] = df.topic.fillna(DEFAULT_TOPIC)

    # 3.5) resumen por tema
    for topic, count in df.topic.value_counts().items():
        log(f"    {topic}: {count}")

    # 3.6) exportar
    df.to_csv(CLASSIFIED_CSV, index=False, encoding="utf-8")
    log(f"Guardado {relative(CLASSIFIED_CSV)} ({len(df)} filas)")


# =============================================================================
# ETAPA 4 / 4: RECORTAR LAS IMÁGENES DE LOS EJERCICIOS
# =============================================================================
# Coordenadas de pdfplumber: puntos PDF (1/72 de pulgada), con el origen arriba a
# la izquierda y "top" creciendo hacia abajo.

def get_exercise_boxes(file: Path, year: int) -> list:
    """Coordenadas de la línea con la que empieza cada ejercicio, en orden de lectura."""
    last_year = min(y for y in EXERCISE_START_PATTERNS if year <= y)
    pattern = EXERCISE_START_PATTERNS[last_year]

    positions = []
    with pdfplumber.open(file) as pdf:
        for page_index, page in enumerate(pdf.pages[:2]):
            for line in page.extract_text_lines():
                match = re.match(pattern, line["text"])
                if match:
                    positions.append({
                        "x0": line["x0"],
                        "top": line["top"],
                        "text": match[0],
                        "page": page_index,
                    })
    return sorted(positions, key=lambda pos: (pos["page"], pos["top"]))


def sort_exercise_numbers(exercise_numbers, year: int) -> list:
    """Números de ejercicio en el orden en que aparecen en el examen: hasta 2019 va
    primero toda la opción A (1A, 2A..., 6A, 1B...); después, orden alfabético."""
    if year <= 2019:
        return sorted(exercise_numbers, key=lambda number: (number[1], number[0]))
    return sorted(exercise_numbers)


def check_exercise_numbers(exercise_numbers: list, positions: list) -> None:
    """Comprueba que los ejercicios del CSV son los detectados en el PDF. Sin este
    control, una imagen podría asignarse a un ejercicio equivocado."""
    if len(exercise_numbers) != len(positions):
        raise ValueError(f"{len(exercise_numbers)} ejercicios en el CSV, "
                         f"{len(positions)} detectados en el PDF")
    for exercise_number, position in zip(exercise_numbers, positions):
        # "3.-" -> 3, "B2." -> B2, "PREGUNTA 5.-" -> 5 (hasta 2019 el PDF no da la opción)
        detected = re.search(r"[A-C]?\d[AB]?", position["text"])[0]
        if not exercise_number.startswith(detected):
            raise ValueError(f"el ejercicio {exercise_number} del CSV es el {detected} en el PDF")


def get_crop_bbox(page, exercise_start: dict, next_exercise: dict | None,
                  cut_pattern: re.Pattern) -> tuple[list, bool]:
    """Caja [izquierda, arriba, derecha, abajo] de un ejercicio en su página, y si
    termina en ella (False: puede continuar en la página siguiente)."""
    # 1) límite inferior: el inicio del siguiente ejercicio si está en la
    #    misma página; si no, el final de la página
    if next_exercise and next_exercise["page"] == exercise_start["page"]:
        bottom_limit = next_exercise["top"]
    else:
        bottom_limit = page.height
    ends_in_page = bottom_limit < page.height
    zone = page.crop((0, exercise_start["top"], page.width, bottom_limit))

    # 2) si antes aparece una línea de corte, el ejercicio termina ahí. Se ignora la
    #    primera línea (+1 pt): el ejercicio 5 de 2025+ empieza por "PREGUNTA 5.-".
    #    Un pie de página corta la imagen, pero no cierra el ejercicio
    for line in zone.extract_text_lines():
        if line["top"] > exercise_start["top"] + 1 and cut_pattern.search(line["text"]):
            bottom_limit = line["top"]
            ends_in_page = not re.search(PAGE_FOOTER_PATTERN, line["text"])
            break

    # 3) borde inferior real: la palabra más baja por encima del límite. Se usa < y
    #    no <= porque page.crop() incluye la primera línea de lo que viene después
    text_bottom = max(w["bottom"] for w in zone.extract_words() if w["top"] < bottom_limit)

    # 4) borde superior: TOP_MARGIN de aire, sin pisar el texto que haya encima
    top = max(exercise_start["top"] - TOP_MARGIN, 0)
    bottoms_above = [w["bottom"] for w in page.extract_words() if w["bottom"] <= exercise_start["top"]]
    if bottoms_above:
        top = max(top, max(bottoms_above) + 0.5)

    bbox = [
        max(exercise_start["x0"] - SIDE_MARGIN, 0),
        top,
        page.width - 2,
        min(text_bottom - BOTTOM_TRIM, page.height),
    ]
    return bbox, ends_in_page


def get_continuation_bbox(page, x0: float, bottom_limit: float, cut_pattern: re.Pattern) -> list | None:
    """Caja de la continuación de un ejercicio en la parte de arriba de la página
    siguiente, o None si no la hay. Es el texto entre la cabecera de la página y la
    primera línea de corte (o bottom_limit, el inicio del siguiente ejercicio)."""
    lines = page.extract_text_lines()

    # fin de la cabecera (en algunos exámenes es una imagen y no tiene texto)
    header_bottoms = [line["bottom"] for line in lines if re.search(HEADER_END_PATTERN, line["text"])]
    header_bottom = max(header_bottoms, default=0)

    for line in lines:
        if header_bottom < line["top"] < bottom_limit and cut_pattern.search(line["text"]):
            bottom_limit = line["top"]
            break

    words = [w for w in page.extract_words() if header_bottom < w["top"] < bottom_limit]
    if not words:
        return None
    return [
        max(x0 - SIDE_MARGIN, 0),
        max(min(w["top"] for w in words) - TOP_MARGIN, header_bottom),
        page.width - 2,
        min(max(w["bottom"] for w in words), page.height),
    ]


# --- Composición de la imagen ---

def render_region(page, bbox: list) -> Image.Image | None:
    """Renderiza la zona bbox de la página y la ajusta en vertical a la tinta, para
    que el aire de arriba y de abajo lo decida solo PADDING_PX. Devuelve None si la
    zona está en blanco."""
    # .original es la imagen PIL que hay dentro del PageImage
    img = page.crop(bbox).to_image(resolution=RESOLUTION).original
    # la máscara vale 255 donde hay texto y 0 en el fondo; getbbox() da la caja
    # (izq, arriba, der, abajo) de lo que no es 0, o None si está en blanco
    mask = img.convert("L").point(lambda p: 255 if p < INK_THRESHOLD else 0)
    ink_box = mask.getbbox()
    if ink_box is None:
        return None
    return img.crop((0, ink_box[1], img.width, ink_box[3]))


def stack_parts(parts: list) -> Image.Image:
    """Apila en vertical las partes de un ejercicio, separadas por PARTS_GAP_PX."""
    height = sum(p.height for p in parts) + PARTS_GAP_PX * (len(parts) - 1)
    img = Image.new("RGB", (max(p.width for p in parts), height), "white")
    y = 0
    for part in parts:
        img.paste(part, (0, y))
        y += part.height + PARTS_GAP_PX
    return img


def add_footer(img: Image.Image, footer_text: str) -> Image.Image:
    """Añade una línea gris y el texto del pie debajo del ejercicio."""
    font = ImageFont.truetype(FONT_PATH, size=FOOTER_FONT_SIZE)
    # altura real del texto
    _, text_top, _, text_bottom = font.getbbox(footer_text)
    line_y = img.height + FOOTER_LINE_GAP
    total_height = line_y + FOOTER_TOP_PAD + (text_bottom - text_top) + FOOTER_BOTTOM_PAD
    with_footer = Image.new("RGB", (img.width, total_height), "white")
    with_footer.paste(img, (0, 0))
    draw = ImageDraw.Draw(with_footer)
    draw.line([(0, line_y), (img.width, line_y)], fill="#999", width=1)
    # - text_top: la caja del texto no empieza en 0 (ascendente de la fuente)
    draw.text((FOOTER_SIDE_PAD, line_y + FOOTER_TOP_PAD - text_top), footer_text, fill="black", font=font)
    return with_footer


def add_border(img: Image.Image) -> Image.Image:
    """Añade el aire blanco y el contorno negro con esquinas redondeadas."""
    # (izquierda/derecha, arriba/abajo) en píxeles
    img = ImageOps.expand(img, border=(0, PADDING_PX), fill="white")
    # margen extra para el contorno: el grosor del trazo más un tercio del
    # radio, para que la curva de las esquinas no pise el texto
    img = ImageOps.expand(img, border=BORDER_WIDTH + CORNER_RADIUS // 3, fill="white")
    # la caja termina en width-1 / height-1 porque los píxeles van de 0 a width-1
    ImageDraw.Draw(img).rounded_rectangle(
        (0, 0, img.width - 1, img.height - 1),
        radius=CORNER_RADIUS,
        outline="black",
        width=BORDER_WIDTH,
    )
    return img


def crop_exercise(pdf, exercise_start: dict, next_exercise: dict | None) -> Image.Image:
    """Imagen de un ejercicio, incluida su continuación en la página siguiente."""
    cut_pattern = re.compile("|".join(CUT_LINES))
    page = pdf.pages[exercise_start["page"]]
    bbox, ends_in_page = get_crop_bbox(page, exercise_start, next_exercise, cut_pattern)
    parts = [render_region(page, bbox)]

    next_page_index = exercise_start["page"] + 1
    if not ends_in_page and next_page_index < len(pdf.pages):
        next_page = pdf.pages[next_page_index]
        if next_exercise and next_exercise["page"] == next_page_index:
            bottom_limit = next_exercise["top"]
        else:
            bottom_limit = next_page.height
        continuation_pattern = re.compile("|".join(CUT_LINES + CONTINUATION_CUT_LINES))
        continuation_bbox = get_continuation_bbox(next_page, exercise_start["x0"],
                                                  bottom_limit, continuation_pattern)
        if continuation_bbox:
            parts.append(render_region(next_page, continuation_bbox))

    return stack_parts([p for p in parts if p is not None])


def crop_and_assign_into_df(file: Path, df: pd.DataFrame) -> int:
    """Recorta los ejercicios de un examen y anota en df (lo modifica) la ruta
    de cada imagen. Devuelve el número de imágenes generadas."""
    year, exam = get_exam_information(file)
    file_mask = df.file == relative(file)
    # temas de cada ejercicio unidos en un texto
    topics_by_exercise = (df[file_mask].groupby("exercise_number")["topic"]
                          .agg(lambda s: ", ".join(FOOTER_TOPIC_NAMES[t] for t in s)))

    exercise_numbers = sort_exercise_numbers(topics_by_exercise.index, year)
    positions = get_exercise_boxes(file, year)
    check_exercise_numbers(exercise_numbers, positions)

    # borrar las imágenes anteriores
    images_folder = file.parent / f"{file.stem}_exercise_images"
    if images_folder.exists():
        shutil.rmtree(images_folder)
    images_folder.mkdir()

    exam_name = exam.replace("_", " ").title()
    with pdfplumber.open(file) as pdf:
        for exercise_number, start, next_start in zip(exercise_numbers, positions, positions[1:] + [None]):
            footer_text = (f"Química - {year} - {exam_name}, ejercicio {exercise_number}, "
                           f"{topics_by_exercise[exercise_number]}")
            img = add_border(add_footer(crop_exercise(pdf, start, next_start), footer_text))

            img_path = images_folder / f"{file.stem}_ejercicio_{exercise_number}.png"
            img.save(img_path)
            df.loc[file_mask & (df.exercise_number == exercise_number), "img_path"] = relative(img_path)
    return len(positions)


def run_stage_4() -> None:
    print_stage(4, "Recortar las imágenes de los ejercicios")

    # 4.1) cargar los ejercicios clasificados
    df = pd.read_csv(CLASSIFIED_CSV, dtype={"exercise_number": str})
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
            log(f"[{index}/{len(exam_files)}] ERROR {file.name}: {e!r}")

    # 4.3) resumen
    log(f"Imágenes generadas: {images_count}. Exámenes con error: {len(failed_files)}")
    log(f"Filas sin imagen: {df.img_path.isna().sum()}")

    # 4.4) exportar
    df.to_csv(IMAGES_CSV, index=False, encoding="utf-8")
    log(f"Guardado {relative(IMAGES_CSV)} ({len(df)} filas)")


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
