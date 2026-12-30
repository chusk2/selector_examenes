"""Pipeline completo de los exámenes de mates II (antes, notebooks 01 a 04).

Etapas:
  1 / 4  Extraer los PDF de los ZIP y renombrarlos (año_mates_II_modelo_i.pdf)
  2 / 4  Extraer el texto de los ejercicios      -> CSV/mates_II/mates_II_statements.csv
  3 / 4  Clasificar los ejercicios por tema      -> CSV/mates_II/mates_II_classified.csv
  4 / 4  Recortar la imagen de cada ejercicio    -> CSV/mates_II/mates_II_classified_images.csv

Uso:
  python notebooks_mates_II/mates_II_pipeline.py

OJO: la etapa 1 borra PDF/examenes_mates_II y la crea de nuevo, y cada etapa
sobrescribe su CSV.

Requisito: tesseract instalado en el sistema (pytesseract solo lo llama). Los PDF
de 2009 son escaneos sin capa de texto y la etapa 4 lo usa para localizar sus
ejercicios.
"""

import json
import re
import shutil
import time
import unicodedata
from pathlib import Path
from zipfile import ZipFile

import mates_II_parser as parser  # notebooks_mates_II/mates_II_parser.py
import numpy as np
import pandas as pd
import pdfplumber
import pytesseract
from PIL import Image, ImageDraw, ImageFont, ImageOps

# =============================================================================
# CONFIGURACIÓN
# =============================================================================

# raíz del proyecto: la carpeta que contiene notebooks_mates_II
ROOT = Path(__file__).resolve().parent.parent

# entradas
ZIP_FOLDER = ROOT / "ZIP/mates_II_zip_files"
# PDF de 2008 (modelos 2 y 3) con capa de texto añadida por OCR, y .txt con el
# texto de los exámenes de 2009, cuyos PDF son imágenes escaneadas
OVERWRITE_FOLDER = ROOT / "PDF/mates_II_overwrite_exception_files"
KEYWORDS_JSON = ROOT / "JSON/mates_II_keywords.json"
FONT_PATH = ROOT / "fonts/DejaVuSans-Bold.ttf"  # licencia en fonts/DejaVu-LICENSE.txt

# salidas
EXAMS_PATH = ROOT / "PDF/examenes_mates_II"
CSV_FOLDER = ROOT / "CSV/mates_II"
PATHS_CSV = CSV_FOLDER / "mates_II_original_paths.csv"
STATEMENTS_CSV = CSV_FOLDER / "mates_II_statements.csv"
CLASSIFIED_CSV = CSV_FOLDER / "mates_II_classified.csv"
IMAGES_CSV = CSV_FOLDER / "mates_II_classified_images.csv"

YEARS = range(2008, 2027)
TOTAL_STAGES = 4

# archivos que no son exámenes: criterios de corrección y tablas de la normal
NOT_EXAM_PATTERN = r"criterio|-cr\.|_c_|^tabla"
# en 2008 los criterios vienen en el mismo PDF que el examen: no se borra ninguno
YEAR_WITH_CRITERIA_INSIDE = 2008
# exámenes escaneados: se recortan con OCR (ver etapa 4)
SCANNED_YEAR = 2009

# --- Clasificación (etapa 3) ---
# glifos mal extraídos de algunos PDF, que aparecen como (cid:N)
CID_MAP = {
    **dict.fromkeys(["243", "23", "24", "43"], "o"),
    **dict.fromkeys(["237", "37", "27"], "i"),
    **dict.fromkeys(["28", "2", "8"], "fi"),
    "29": "fl",
    **dict.fromkeys(["190", "90"], "¿"),
}

# acentos agudo, grave, circunflejo y diéresis (NO la virgulilla U+0303 de la ñ)
ACCENTS = {"\u0301", "\u0300", "\u0302", "\u0308"}

# nombre de cada tema para mostrar
TOPIC_NAMES = {
    "funciones": "Funciones",
    "integrales": "Integrales",
    "algebra": "Álgebra",
    "geometría": "Geometría",
    "distribucion_normal_binomial": "Distribución normal y binomial",
    "probabilidad": "Probabilidad",
}

# Hasta 2024 el tema depende solo del número de ejercicio:
# {último año del periodo: {tema: números de ejercicio}}
TOPICS_BY_EXERCISE_NUMBER = {
    2019: {"funciones": ("A1", "B1"), "integrales": ("A2", "B2"),
           "algebra": ("A3", "B3"), "geometría": ("A4", "B4")},
    2020: {"funciones": ("1", "5"), "integrales": ("2", "6"),
           "algebra": ("3", "7"), "geometría": ("4", "8")},
    2023: {"funciones": ("A1", "A2"), "integrales": ("A3", "A4"),
           "algebra": ("B5", "B6"), "geometría": ("B7", "B8")},
    2024: {"funciones": ("A1", "A2"), "integrales": ("B3", "B4"),
           "algebra": ("C5", "C6"), "geometría": ("D7", "D8")},
}

# --- Parámetros del recorte (etapa 4) ---
SIDE_MARGIN = 10         # puntos de aire a la izquierda del número de ejercicio
TOP_MARGIN = 8           # puntos de aire por encima (si no hay texto encima)
BOTTOM_TRIM = 0          # puntos que se recortan por abajo (0: no se corta el texto)
RESOLUTION = 300         # dpi del PNG
PADDING_PX = 25          # aire blanco final, arriba y abajo, en píxeles
INK_THRESHOLD = 250      # en gris (0-255), más oscuro que esto cuenta como texto
# las fórmulas (matrices, integrales, sistemas...) no salen en extract_words():
# por debajo de la última palabra se sigue bajando mientras haya tinta, y se
# para al encontrar un hueco en blanco de más de estos puntos
MAX_INK_GAP = 6
INK_MARGIN = 2           # puntos añadidos bajo la última tinta encontrada
INK_SCAN_RESOLUTION = 144  # dpi con los que se busca esa tinta
# borde negro con esquinas redondeadas (en píxeles)
BORDER_WIDTH = 6
CORNER_RADIUS = 20
# pie de la imagen (en píxeles)
FOOTER_FONT_SIZE = 32
FOOTER_SIDE_PAD = 12     # a la izquierda del texto
FOOTER_LINE_GAP = 25     # entre el enunciado y la línea gris
FOOTER_TOP_PAD = 30      # entre la línea gris y el texto
FOOTER_BOTTOM_PAD = 30   # entre el texto y el final del pie

# líneas que marcan el final de un ejercicio aunque no empiecen otro
# (cabeceras de pregunta de 2025+, encabezados/pies de página y, en 2026,
# la cabecera "EJERCICIO n" de un ejercicio con apartados A)/B), que no es
# inicio de recorte). Son expresiones regulares (se buscan con re.search).
# En 2014 (modelos 1 y 2) "OPCIÓN B" está al final de la 1ª página.
# En 2020-2021 pdfplumber lee "BLOQUEB", sin espacio: de ahí el \s*
CUT_LINES = ("PREGUNTA", "PRUEBA DE ACCESO", r"^EJERCICIO\s*\d", r"BLOQUE\s*[A-D]",
             r"^OPCI[OÓ]N\s*[AB]")

# --- Recorte de los exámenes escaneados de 2009 (etapa 4) ---
OCR_DPI = 300            # resolución a la que se renderiza la página para tesseract
OCR_MIN_CONFIDENCE = 50  # confianza mínima (0-100) de una palabra: descarta motas del escaneo
# tesseract a veces pierde la "E" inicial ("jercicio 4.-"); los "ejercicios" de las
# instrucciones quedan fuera por la "s" y por estar lejos del margen izquierdo
OCR_EXERCISE_PATTERN = r"^E?jercicio\b(?!s)"
OCR_LEFT_MARGIN = 120    # puntos: "Ejercicio n.-" empieza en el margen izquierdo de la página
# una fila con un trazo continuo más largo que esto es una línea separadora
# entre ejercicios (ninguna línea de texto ni raya de fracción es tan larga)
MIN_SEPARATOR_LENGTH = 150  # puntos
MIN_ROW_PIXELS = 3       # menos píxeles negros en una fila: motas del escaneo
MIN_BLOCK_PIXELS = 40    # bloques de tinta con menos píxeles: motas, se ignoran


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

def is_not_exam(file: Path, year: int) -> bool:
    """True para los criterios de corrección y las tablas de la normal."""
    return (year != YEAR_WITH_CRITERIA_INSIDE
            and re.search(NOT_EXAM_PATTERN, file.name, flags=re.IGNORECASE) is not None)


def extract_files_from_zip(zip_path: Path, year: int) -> int:
    """Extrae un ZIP en su carpeta, borra los PDF que no son exámenes y devuelve
    el número de PDF que quedan."""
    extract_path = EXAMS_PATH / zip_path.stem
    with ZipFile(zip_path, "r", metadata_encoding="cp850") as file:
        file.extractall(extract_path)
    for f in list(extract_path.rglob("*.pdf")):
        if is_not_exam(f, year):
            f.unlink()
    return len(list(extract_path.rglob("*.pdf")))


def flatten_exam_folders() -> dict:
    """Mueve los PDF de las subcarpetas a la carpeta de su año.
    Devuelve un diccionario {ruta nueva: ruta original}, relativas a ROOT."""
    original_paths = {}
    for folder in sorted(EXAMS_PATH.iterdir()):
        for f in sorted(folder.rglob("*.pdf")):
            dest = folder / f.name
            # 2019: varios exámenes se llaman igual en subcarpetas distintas;
            # se antepone el nombre de la subcarpeta para que no se pisen.
            # (No se antepone siempre: cambiaría el orden y, con él, el número
            # de modelo de cada examen)
            if dest.exists() and dest != f:
                dest = folder / f"{f.parent.name}_{f.name}"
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

    # 1.1) comprobar que está todo lo necesario ANTES de borrar nada
    zip_files = {year: ZIP_FOLDER / f"{year}_mates_II.zip" for year in YEARS}
    missing = [z.name for z in zip_files.values() if not z.exists()]
    if missing:
        raise FileNotFoundError(f"Faltan archivos en {ZIP_FOLDER}: {', '.join(missing)}")
    if not OVERWRITE_FOLDER.exists():
        raise FileNotFoundError(f"Falta la carpeta {OVERWRITE_FOLDER}")
    if shutil.which("tesseract") is None:
        raise RuntimeError(f"Falta tesseract, necesario para recortar los exámenes de {SCANNED_YEAR}")
    log(f"ZIP encontrados: {len(zip_files)}")

    # 1.2) borrar la versión anterior de examenes_mates_II y crearla de nuevo
    if EXAMS_PATH.exists():
        log(f"Borrando la versión anterior de {EXAMS_PATH.relative_to(ROOT)}")
        shutil.rmtree(EXAMS_PATH)
    EXAMS_PATH.mkdir(parents=True)

    # 1.3) extraer los PDF de cada año
    for index, (year, zip_path) in enumerate(zip_files.items(), start=1):
        pdf_count = extract_files_from_zip(zip_path, year)
        log(f"[{index}/{len(zip_files)}] {zip_path.name}: {pdf_count} PDF")

    # 1.4) sacar los PDF de las subcarpetas, guardando su ruta original
    original_paths = flatten_exam_folders()
    log(f"PDF movidos a la carpeta de su año: {len(original_paths)}")

    # 1.5) nombre definitivo: año_mates_II_modelo_i.pdf
    for folder in sorted(EXAMS_PATH.iterdir()):
        for index, file in enumerate(sorted(folder.glob("*.pdf")), start=1):
            rename_and_track(file, folder / f"{folder.name}_modelo_{index}.pdf", original_paths)
    log(f"PDF renombrados: {len(original_paths)}")

    # 1.6) exportar el CSV de rutas
    df_paths = (pd.DataFrame(original_paths.items(), columns=["renamed_path", "original_path"])
                .sort_values("renamed_path"))
    CSV_FOLDER.mkdir(parents=True, exist_ok=True)
    df_paths.to_csv(PATHS_CSV, index=False)
    log(f"Guardado {PATHS_CSV.relative_to(ROOT)} ({len(df_paths)} filas)")

    # 1.7) sobrescribir los PDF de 2008 sin texto y añadir los .txt de 2009
    shutil.copytree(OVERWRITE_FOLDER, EXAMS_PATH, dirs_exist_ok=True)
    for file in sorted(f for f in OVERWRITE_FOLDER.rglob("*") if f.suffix in (".pdf", ".txt")):
        log(f"{'Sobrescrito' if file.suffix == '.pdf' else 'Añadido'}: {file.name}")


# =============================================================================
# ETAPA 2 / 4: EXTRAER EL TEXTO DE LOS EJERCICIOS
# =============================================================================

def run_stage_2() -> None:
    print_stage(2, "Extraer el texto de los ejercicios")

    # 2.1) extraer el texto de cada examen y dividirlo en ejercicios;
    #      si un examen falla, se avisa y se sigue
    exam_dfs = []
    exam_files = sorted(EXAMS_PATH.rglob("*.pdf"))
    for index, file in enumerate(exam_files, start=1):
        try:
            exam_df = parser.parse_exam_into_df(file)
            exam_dfs.append(exam_df)
            log(f"[{index}/{len(exam_files)}] {file.name}: {len(exam_df)} ejercicios")
        except Exception as e:
            log(f"[{index}/{len(exam_files)}] ERROR {file.name}: {e}")
    df = pd.concat(exam_dfs)

    # 2.2) exportar
    CSV_FOLDER.mkdir(parents=True, exist_ok=True)
    df.to_csv(STATEMENTS_CSV, index=False, encoding="utf-8")
    log(f"Guardado {STATEMENTS_CSV.relative_to(ROOT)} ({len(df)} ejercicios)")


# =============================================================================
# ETAPA 3 / 4: CLASIFICAR LOS EJERCICIOS POR TEMA
# =============================================================================

def load_json(json_file: Path) -> dict:
    with open(json_file, encoding="utf-8") as file:
        return json.load(file)


def strip_accents_keep_enie(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    kept = "".join(c for c in decomposed if c not in ACCENTS)
    return unicodedata.normalize("NFC", kept)


def normalize_statement(statement: str) -> str:
    # glifos mal extraídos de algunos PDF: (cid:N) y caracteres sustituidos (æ es una ñ)
    statement = re.sub(r"\(cid:(\d+)\)", lambda m: CID_MAP.get(m.group(1), " "), statement)
    statement = statement.translate(str.maketrans("ÆØœæ", "aeuñ"))

    # convertir saltos de línea (y espacios repetidos) en un solo espacio
    statement = re.sub(r"\s+", " ", statement)

    # quitar tildes y diéresis, conservando la ñ
    return strip_accents_keep_enie(statement)


def get_topic_by_number(exercise_number: str, year: int) -> str:
    """Tema de un ejercicio según su posición en el examen (hasta 2024)."""
    last_year = min(y for y in TOPICS_BY_EXERCISE_NUMBER if year <= y)
    for topic, exercise_numbers in TOPICS_BY_EXERCISE_NUMBER[last_year].items():
        if exercise_number in exercise_numbers:
            return topic
    raise ValueError(f"número de ejercicio inesperado: {exercise_number}")


def get_topics_by_keywords(statement: str, topic_keywords: dict) -> list:
    """Devuelve los temas con al menos la mitad de coincidencias de keywords que
    el mejor (un ejercicio puede tener apartados de varios temas), o una lista
    vacía si no hay ninguna."""
    statement = normalize_statement(statement)
    topic_scores = {}
    for topic, keywords in topic_keywords.items():
        # \s*: algunos PDF vienen con las palabras pegadas
        score = sum(
            bool(re.search(k.replace(" ", r"\s*"), statement, flags=re.IGNORECASE))
            for k in keywords
        )
        if score:
            topic_scores[topic] = score

    if not topic_scores:
        return []
    best = max(topic_scores.values())
    return [t for t, v in topic_scores.items() if v >= best / 2]


def classify_exercise(row, topic_keywords: dict) -> list:
    """Temas de un ejercicio: por su número hasta 2024 y, desde 2025 (los temas
    ya no siguen un orden fijo), por las keywords del enunciado."""
    if row.year <= max(TOPICS_BY_EXERCISE_NUMBER):
        return [get_topic_by_number(row.exercise_number, row.year)]
    return get_topics_by_keywords(row.statement, topic_keywords)


def run_stage_3() -> None:
    print_stage(3, "Clasificar los ejercicios por tema")

    # 3.1) cargar los enunciados y el JSON de keywords
    #      (exercise_number como texto: en 2020 es solo un número)
    df = pd.read_csv(STATEMENTS_CSV, dtype={"exercise_number": str})
    topic_keywords = load_json(KEYWORDS_JSON)
    log(f"Ejercicios cargados: {len(df)}")

    # 3.2) clasificar cada ejercicio (dtype object: cada celda guarda una lista)
    df["topic"] = pd.Series(index=df.index, dtype="object")
    for idx, row in df.iterrows():
        try:
            df.at[idx, "topic"] = classify_exercise(row, topic_keywords)
        except Exception as e:
            log(f"ERROR {row.year} - {row.exam} - {row.exercise_number}: {e}")

    # 3.3) una fila por tema: los ejercicios con varios temas se repiten
    exercises_count = len(df)
    df = df.explode("topic")
    log(f"Filas añadidas por ejercicios con varios temas: {len(df) - exercises_count}")

    # 3.4) añadir columna con el nombre del tema para mostrar
    df["topic_denormalized"] = df.topic.map(TOPIC_NAMES)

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

def get_exercise_boxes(file: Path) -> list:
    """Coordenadas de la línea con la que empieza cada ejercicio."""
    year, _, _ = parser.get_exam_information(file)
    pattern = parser.get_exercise_name_pattern(year)

    positions = []
    with pdfplumber.open(file) as pdf:
        for page_index, page in enumerate(pdf.pages[:2]):
            for line in page.extract_text_lines():
                if re.match(pattern, line["text"]):
                    positions.append({
                        "x0": line["x0"],
                        "top": line["top"],
                        "bottom": line["bottom"],
                        "page": page_index,
                    })
    return positions


def extend_bottom_with_ink(page, x0: float, top: float, limit: float) -> float:
    """Baja el borde inferior desde `top` mientras haya tinta en la página.

    Las fórmulas del PDF (matrices, fracciones, integrales...) no aparecen en
    extract_words(), así que una matriz al final del enunciado sobresale por
    debajo de la última palabra. Se renderiza la franja [top, limit] y se avanza
    fila a fila; se para al encontrar un hueco blanco de más de MAX_INK_GAP
    puntos (el aire que separa el ejercicio de lo que viene después).
    """
    if limit - top < 1:
        return top
    px_per_pt = INK_SCAN_RESOLUTION / 72
    strip = page.crop((x0, top, page.width - 2, limit)).to_image(resolution=INK_SCAN_RESOLUTION).original
    rows_with_ink = (np.asarray(strip.convert("L")) < INK_THRESHOLD).any(axis=1)

    last_ink_row, gap = -1, 0
    for row, has_ink in enumerate(rows_with_ink):
        if has_ink:
            last_ink_row, gap = row, 0
        else:
            gap += 1
            if gap > MAX_INK_GAP * px_per_pt:
                break
    if last_ink_row < 0:
        return top
    # +INK_MARGIN: a 144 dpi el borde suavizado de la tinta se queda fuera y,
    # al renderizar a 300 dpi, la última fila saldría cortada a ras. Ese margen
    # cae en blanco (se ha parado tras MAX_INK_GAP puntos sin tinta)
    return min(top + (last_ink_row + 1) / px_per_pt + INK_MARGIN, limit)


def get_crop_bbox(page, exercise_start: dict, next_exercise: dict | None, cut_pattern: re.Pattern) -> list:
    """Caja [izquierda, arriba, derecha, abajo] de un ejercicio, en puntos PDF
    (el origen está arriba a la izquierda y "top" crece hacia abajo)."""
    # 1) límite inferior: el inicio del siguiente ejercicio si está en la
    #    misma página; si no, el final de la página
    if next_exercise and next_exercise["page"] == exercise_start["page"]:
        bottom_limit = next_exercise["top"]
    else:
        bottom_limit = page.height

    # zona "bruta" del ejercicio: de su inicio al límite
    zone = page.crop((0, exercise_start["top"], page.width, bottom_limit))

    # 2) si antes del límite aparece una línea de corte, el ejercicio termina ahí.
    #    Se ignora la primera línea (+1 pt), porque el ejercicio empieza
    #    precisamente por "EJERCICIO 2"
    for line in zone.extract_text_lines():
        if line["top"] > exercise_start["top"] + 1 and cut_pattern.search(line["text"]):
            bottom_limit = line["top"]
            break

    # 3) borde inferior real: la palabra más baja por encima del límite
    #    (page.crop() incluye la primera línea de lo que viene después,
    #    con top == bottom_limit: la descartamos con el <)
    text_bottom = max(w["bottom"] for w in zone.extract_words() if w["top"] < bottom_limit)

    # 3b) las fórmulas no son palabras: si hay una matriz o una fracción
    #     al final, su tinta sigue por debajo de text_bottom
    left = max(exercise_start["x0"] - SIDE_MARGIN, 0)
    bottom = extend_bottom_with_ink(page, left, text_bottom, bottom_limit)

    # 4) que el borde superior no se meta en el texto que hay encima
    top = max(exercise_start["top"] - TOP_MARGIN, 0)
    bottoms_above = [w["bottom"] for w in page.extract_words() if w["bottom"] <= exercise_start["top"]]
    if bottoms_above:
        top = max(top, max(bottoms_above) + 0.5)

    return [left, top, page.width - 2, min(bottom - BOTTOM_TRIM, page.height)]


# --- Exámenes escaneados (2009) ---
# Sus PDF son imágenes, sin texto en el que buscar "Ejercicio n.-". El OCR se usa
# solo para saber dónde empieza cada ejercicio: sus cajas no son fiables para el
# final (a veces mezcla una línea con la fórmula de al lado). La altura de cada
# recorte sale de los bloques de tinta de la página.

def ocr_lines(page) -> list:
    """Líneas de texto de una página escaneada, como extract_text_lines(), en puntos PDF."""
    img = page.to_image(resolution=OCR_DPI).original.convert("L")
    # --psm 4: una sola columna de texto de tamaño variable
    data = pytesseract.image_to_data(
        img, lang="eng", config="--psm 4",
        output_type=pytesseract.Output.DATAFRAME,
        # una palabra como "NA" o "null" es texto, no un valor vacío
        pandas_config={"keep_default_na": False},
    )
    data = data[data.level == 5]   # nivel 5: palabra
    data = data.assign(text=data.text.astype(str).str.strip())
    data = data[(data.conf.astype(float) >= OCR_MIN_CONFIDENCE) & data.text.str.contains(r"\w")]

    pt_per_px = 72 / OCR_DPI
    lines = []
    for _, words in data.groupby(["block_num", "par_num", "line_num"]):
        words = words.sort_values("left")
        lines.append({
            "text": " ".join(words.text),
            "x0": words.left.min() * pt_per_px,
            "top": words.top.min() * pt_per_px,
            "bottom": (words.top + words.height).max() * pt_per_px,
        })
    return sorted(lines, key=lambda line: line["top"])


def get_scanned_exercise_boxes(file: Path) -> list:
    """Como get_exercise_boxes, pero buscando "Ejercicio" en el texto del OCR."""
    positions = []
    with pdfplumber.open(file) as pdf:
        for page_index, page in enumerate(pdf.pages[:2]):
            for line in ocr_lines(page):
                if re.match(OCR_EXERCISE_PATTERN, line["text"]) and line["x0"] < OCR_LEFT_MARGIN:
                    positions.append({
                        "x0": line["x0"],
                        "top": line["top"],
                        "bottom": line["bottom"],
                        "page": page_index,
                    })
    return positions


def get_ink_blocks(page, x0: float) -> tuple:
    """Bloques de tinta de una página escaneada, en puntos.

    Se renderiza la página desde x0 (sin el margen izquierdo, donde el escaneo
    tiene marcas) y se agrupan las filas con tinta separadas por huecos en blanco
    de menos de MAX_INK_GAP puntos. Antes se borran las líneas separadoras entre
    ejercicios, para que no se peguen a ningún bloque.

    Devuelve (blocks, separators): lista de (top, bottom) de cada bloque y lista
    con la altura de cada fila de las líneas separadoras borradas.
    """
    px_per_pt = INK_SCAN_RESOLUTION / 72
    img = page.crop((x0, 0, page.width - 2, page.height)).to_image(resolution=INK_SCAN_RESOLUTION).original
    ink = np.asarray(img.convert("L")) < INK_THRESHOLD

    # líneas separadoras: filas con un trazo horizontal continuo muy largo. Se
    # une cada fila con sus vecinas por si la línea está algo inclinada
    joined = ink.copy()
    joined[1:] |= ink[:-1]
    joined[:-1] |= ink[1:]
    separator_rows = []
    for row in range(joined.shape[0]):
        edges = np.diff(np.concatenate(([0], joined[row].astype(np.int8), [0])))
        runs = np.flatnonzero(edges == -1) - np.flatnonzero(edges == 1)
        if runs.size and runs.max() > MIN_SEPARATOR_LENGTH * px_per_pt:
            ink[max(row - 1, 0):row + 2] = False
            separator_rows.append(row - 1)

    pixels_per_row = ink.sum(axis=1)
    blocks, start, last, gap = [], None, None, 0
    for row, has_ink in enumerate(pixels_per_row >= MIN_ROW_PIXELS):
        if has_ink:
            if start is None:
                start = row
            last, gap = row, 0
        elif start is not None:
            gap += 1
            if gap > MAX_INK_GAP * px_per_pt:
                blocks.append((start, last))
                start = None
    if start is not None:
        blocks.append((start, last))

    blocks = [(top / px_per_pt, (bottom + 1) / px_per_pt) for top, bottom in blocks
              if pixels_per_row[top:bottom + 1].sum() >= MIN_BLOCK_PIXELS]
    return blocks, [row / px_per_pt for row in separator_rows]


def get_scanned_crop_bbox(page, exercise_start: dict, next_exercise: dict | None) -> list:
    """Como get_crop_bbox, para una página escaneada.

    El ejercicio empieza en el bloque de tinta que contiene su línea "Ejercicio
    n.-" (así entra entera una fórmula alta en esa línea, como una matriz) y
    termina en el último bloque antes del bloque del siguiente ejercicio, o en
    el último bloque de la página.
    """
    left = max(exercise_start["x0"] - SIDE_MARGIN, 0)
    blocks, separators = get_ink_blocks(page, left)

    def find_block(line: dict) -> int:
        # el bloque que solapa la línea; si no hay ninguno (no debería), el siguiente
        for i, (top, bottom) in enumerate(blocks):
            if top <= line["bottom"] and bottom >= line["top"]:
                return i
        return next((i for i, (top, _) in enumerate(blocks) if top >= line["top"]), len(blocks))

    first = find_block(exercise_start)
    if next_exercise and next_exercise["page"] == exercise_start["page"]:
        last = find_block(next_exercise) - 1
    else:
        last = len(blocks) - 1

    if first >= len(blocks) or last < first:
        # sin bloques reconocibles: del inicio al final de la página
        return [left, exercise_start["top"], page.width - 2, page.height]

    top = max(blocks[first][0] - 1, 0)
    bottom = min(blocks[last][1] + INK_MARGIN, page.height)
    # el margen no puede llegar a una línea separadora pegada al texto
    bottom = min([bottom] + [s for s in separators if s >= blocks[last][1]])
    top = max([top] + [s + 1 for s in separators if s < blocks[first][0]])
    return [left, top, page.width - 2, bottom]


# --- Composición de la imagen ---

def render_region(page, bbox: list) -> Image.Image:
    """Renderiza la zona bbox de la página y la ajusta en vertical a la tinta,
    para que el aire de arriba y de abajo lo decida solo PADDING_PX."""
    # .original es la imagen PIL que hay dentro del PageImage
    img = page.crop(bbox).to_image(resolution=RESOLUTION).original
    # la máscara vale 255 donde hay texto y 0 en el fondo; getbbox() da la caja
    # (izq, arriba, der, abajo) de lo que no es 0, o None si está en blanco
    mask = img.convert("L").point(lambda p: 255 if p < INK_THRESHOLD else 0)
    ink_box = mask.getbbox()
    if ink_box:
        img = img.crop((0, ink_box[1], img.width, ink_box[3]))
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


def crop_and_assign_into_df(file: Path, df: pd.DataFrame) -> int:
    """Recorta los ejercicios de un examen y anota en df (lo modifica) la ruta
    de cada imagen. Devuelve el número de imágenes generadas."""
    year, subject, exam = parser.get_exam_information(file)
    is_scanned = year == SCANNED_YEAR

    file_mask = df.file == str(file.relative_to(ROOT))
    # temas de cada ejercicio unidos en un texto; el índice (los números de
    # ejercicio) sale ordenado, igual que aparecen en el examen
    topics_by_exercise = (df[file_mask].groupby("exercise_number")["topic_denormalized"]
                          .agg(lambda s: ", ".join(s.dropna()).lower()))

    # orden de lectura del examen: por página y luego por altura
    positions = get_scanned_exercise_boxes(file) if is_scanned else get_exercise_boxes(file)
    positions = sorted(positions, key=lambda pos: (pos["page"], pos["top"]))
    # sin este control, cada imagen podría asignarse a un ejercicio equivocado
    if len(topics_by_exercise) != len(positions):
        raise ValueError(f"{len(topics_by_exercise)} ejercicios en el CSV, "
                         f"{len(positions)} detectados en el PDF")

    # borrar las imágenes anteriores
    images_folder = file.parent / f"{file.stem}_exercise_images"
    if images_folder.exists():
        shutil.rmtree(images_folder)
    images_folder.mkdir()

    subject_name = subject.replace("_", " ").title().replace("Ii", "II")
    exam_name = exam.replace("_", " ").title()
    cut_pattern = re.compile("|".join(CUT_LINES))

    with pdfplumber.open(file) as pdf:
        for (exercise_number, topics), start, next_start in zip(
                topics_by_exercise.items(), positions, positions[1:] + [None]):
            page = pdf.pages[start["page"]]
            if is_scanned:
                bbox = get_scanned_crop_bbox(page, start, next_start)
            else:
                bbox = get_crop_bbox(page, start, next_start, cut_pattern)
            img = render_region(page, bbox)

            footer_text = f"{subject_name} - {year} - {exam_name}, ejercicio {exercise_number}"
            if topics:
                footer_text += f", {topics}"
            img = add_border(add_footer(img, footer_text))

            img_path = images_folder / f"{file.stem}_ejercicio_{exercise_number}.png"
            img.save(img_path)
            df.loc[file_mask & (df.exercise_number == exercise_number), "img_path"] = str(img_path.relative_to(ROOT))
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
