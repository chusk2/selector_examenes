import re
from pathlib import Path

import pandas as pd
import pdfplumber

ROOT = Path("~/code/selector_examenes").expanduser()

# normalizar enunciados
import unicodedata

CID_MAP = {
    **dict.fromkeys(["243", "23", "24", "43"], "o"),
    **dict.fromkeys(["237", "37", "27"], "i"),
    **dict.fromkeys(["28", "2", "8"], "fi"),
    "29": "fl",
    **dict.fromkeys(["190", "90"], "¿"),
}

# acentos agudo, grave, circunflejo y diéresis (NO la virgulilla U+0303 de la ñ)
ACCENTS = {"\u0301", "\u0300", "\u0302", "\u0308"}


def strip_accents_keep_enie(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    kept = "".join(c for c in decomposed if c not in ACCENTS)
    # NFKC: además convierte letras/dígitos matemáticos (𝑵, 𝟎) y µ a su forma normal
    return unicodedata.normalize("NFKC", kept)


# caracteres del área de uso privado de la fuente Symbol con equivalente real
PRIVATE_USE_MAP = {"\uf0a5": "∞", "\uf020": " "}
# resto del área de uso privado (U+E000–U+F8FF): trozos de paréntesis de matrices
# y llaves de sistemas/funciones a trozos, sin significado como texto
PRIVATE_USE = r"[\ue000-\uf8ff]"


def normalize_text(text: str) -> str:
    # glifos mal extraídos de algunos PDFs: (cid:N) y caracteres sustituidos (æ es una ñ)
    text = re.sub(r"\(cid:(\d+)\)", lambda m: CID_MAP.get(m.group(1), " "), text)
    text = text.translate(str.maketrans("ÆØœæ", "aeuñ"))

    # área de uso privado: traducir los conocidos, borrar las líneas que solo tienen
    # estos glifos y después los que quedan sueltos dentro de una línea
    text = text.translate(str.maketrans(PRIVATE_USE_MAP))
    text = re.sub(rf"^[ \t]*(?:{PRIVATE_USE}[ \t]*)+\n", "", text, flags=re.MULTILINE)
    text = re.sub(PRIVATE_USE, "", text)

    # i sin punto (ı) de las í extraídas como "´ı"; ñ extraída como "n˜" o "˜n"
    text = text.replace("ı", "i")
    text = re.sub(r"n˜|˜n", "ñ", text)

    # ≠ extraído como barra combinante + "=" (x ̸= 1); flecha de vector combinante (⃗u)
    # en otros PDFs la barra sale como un "6" pegado al "=" (x 6= 1)
    text = re.sub(r"\u0338\s*=|=\u0338|(?<= )6=(?= )", "≠", text)
    text = text.replace("\u20d7", "")

    # coma decimal extraída como apóstrofo en exámenes antiguos: [2’5 puntos] -> [2,5 puntos]
    text = re.sub(r"(?<=\d)[’'](?=\d)", ",", text)

    # acentos extraídos como carácter suelto antes o después de la vocal (´a, o´n, ¨u)
    text = re.sub(r"[´¨](?=[aeiouAEIOU])|(?<=[aeiouAEIOU])[´¨]", "", text)

    # colapsar espacios y tabs repetidos, conservando los saltos de línea
    text = re.sub(r"[ \t]+", " ", text)

    # quitar tildes y diéresis, conservando la ñ
    return strip_accents_keep_enie(text)


def extract_pdf_text(file):
    with pdfplumber.open(file) as pdf:
        exam_text = ""
        for idx, page in enumerate(pdf.pages, start=1):
            # mates II exercises need a wider tolerance
            page_text = page.extract_text(x_tolerance=1)

            exam_text += f"pagina {idx}\n\n{page_text}\n\n"

    return exam_text


def split_exercises_2019(exam_text: str) -> list:
    """Divide el texto del examen en ejercicios."""

    exam_text = normalize_text(exam_text)

    # separar por página: página 1 = opción A, página 2 = opción B; las
    # siguientes (criterios de corrección) se descartan
    page_statements = re.split(r"^pagina \d+$", exam_text, flags=re.MULTILINE)[1:3]

    # extraer ejercicios de cada trozo de opción
    exercises_list = []
    # patrón para reconocer el ejercicio
    exercise_pattern = r"Ejercicio\s*(\d{1})\.-"
    # en cada página, extraer sus ejercicios
    # página 1: opción A, página 2: opción B
    for exam_option, page_text in zip(["A", "B"], page_statements):
        # lo anterior al primer ejercicio (cabecera e instrucciones) queda en [0]
        exercise_splits = re.split(exercise_pattern, page_text, flags=re.MULTILINE)[1:]
        exercise_numbers = exercise_splits[::2]
        exercise_statements = exercise_splits[1::2]
        for num, st in zip(exercise_numbers, exercise_statements):
            # limpiar puntuación del ejercicio
            clean_st = re.sub(r"\s*\(\d+(?:,\d{1,2})? puntos?\)", "", st)
            exercises_list.append(f"{exam_option}{num}. {clean_st.strip()}")

    return exercises_list


def split_exercises_2009_txt(exam_text: str) -> list:
    """Divide en ejercicios el .txt de 2009 (OCR rehecho, sin marcas de página)."""

    # quedarse con los enunciados: después vienen los criterios de corrección
    exam_text = normalize_text(exam_text.split("CRITERIOS GENERALES")[0])

    # "Ejercicio N.-" al principio de línea; tolera la "E" partida en la línea
    # anterior por el OCR ("Ej . . q 5]\njercicio 4.-")
    exercise_pattern = r"^(?:Ej[^\n]*\n)?E?jercicio\s*(\d{1})\.-"
    exercise_splits = re.split(exercise_pattern, exam_text, flags=re.MULTILINE)[1:]
    exercise_numbers = exercise_splits[::2]
    exercise_statements = exercise_splits[1::2]

    exercises_list = []
    exam_option, previous_num = "A", 0
    for num, st in zip(exercise_numbers, exercise_statements):
        # cuando la numeración vuelve a empezar, empieza la opción B
        if int(num) <= previous_num:
            exam_option = "B"
        previous_num = int(num)
        # quitar la cabecera de la página siguiente que arrastra el último ejercicio
        st = st.split("UNIVERSIDADES DE ANDALUCIA")[0]
        clean_st = re.sub(r"\s*\(\d+(?:,\d{1,2})? puntos?\)", "", st)
        exercises_list.append(f"{exam_option}{num}. {clean_st.strip()}")

    return exercises_list


def split_exercises_2020(exam_text: str) -> list:
    """Divide el texto del examen en ejercicios."""
    
    exam_text = normalize_text(exam_text)
    # separar por página u opción al principio de línea
    option_pattern = r"^BLOQUE\s(?:[A-D])|pagina [12]"
    option_statements = re.split(option_pattern, exam_text, flags=re.MULTILINE)
    # limpiar fragmentos extraidos
    #option_statements = [i.strip() for i in option_statements[1:] if not "UNIVERSIDAD" in i]

    # extraer ejercicios de cada trozo de opción
    exercises_list = []
    # patrón para reconocer el ejercicio
    exercise_pattern = r"EJERCICIO\s*(\d{1})\.?"
    # en cada página, extraer sus ejercicios
    # página 1: opción A, página 2: opción B
    for option_text in option_statements[1:]:
        exercise_splits = re.split(exercise_pattern, option_text, flags=re.MULTILINE)[1:]  # 1er elemento es ""
        exercise_numbers = exercise_splits[::2]
        exercise_statements = exercise_splits[1::2]
        for num, st in zip(exercise_numbers, exercise_statements):
            # limpiar puntuación del ejercicio
            clean_st = re.sub(r"\s*[\[\(]\d+(?:[,\.]\d{1,2})? puntos?[\)\]]", "", st)
            exercises_list.append(f"{num}. {clean_st.strip()}")

    return exercises_list


def split_exercises_2024(exam_text: str) -> list:
    """Divide el texto del examen en ejercicios."""

    exam_text = normalize_text(exam_text)

    # separar por página u opción al principio de línea
    option_pattern = r"^BLOQUE\s(?:[A-D])|pagina [12]"
    option_statements = re.split(option_pattern, exam_text, flags=re.MULTILINE)
    # limpiar fragmentos extraidos
    option_statements = [i.strip() for i in option_statements[1:] if not "UNIVERSIDAD" in i]

    # extraer ejercicios de cada trozo de opción
    exercises_list = []
    # patrón para reconocer el ejercicio
    exercise_pattern = r"EJERCICIO\s*(\d{1})\.?"
    # en cada página, extraer sus ejercicios
    # página 1: opción A, página 2: opción B
    for exam_option, option_text in zip(["A", "B", "C", "D"], option_statements):
        exercise_splits = re.split(exercise_pattern, option_text, flags=re.MULTILINE)[1:]
        exercise_numbers = exercise_splits[::2]
        exercise_statements = exercise_splits[1::2]
        for num, st in zip(exercise_numbers, exercise_statements):
            # limpiar puntuación del ejercicio
            clean_st = re.sub(r"\s*\(\d+(?:,\d{1,2})? puntos?\)", "", st)
            exercises_list.append(f"{exam_option}{num}. {clean_st.strip()}")

    return exercises_list


def split_exercises_2025(exam_text: str) -> list:
    
    exam_text = normalize_text(exam_text)

    # patrones de corte de bloque o página nueva
    block_options = [
        # PARTE OBLIGATORIA para modelo 2026
        "^PARTE OBLIGATORIA. Resuelve los dos ejercicios siguientes:",
        "^BLOQUE OBLIGATORIO\\. Resuelve el siguiente ejercicio:",
        "^BLOQUE CON OPTATIVIDAD \\d{1}\\. Resuelve solo uno de los siguientes ejercicios:",
        # modelo 2026 incluye una 3a página con tabla distribución normal
        "^pagina [123]"
        ]
    
    block_pattern = r"|".join(block_options)
    block_statements = re.split(block_pattern, exam_text, flags=re.MULTILINE)

    # limpiar fragmentos extraidos
    block_statements = [i.strip() for i in block_statements[1:] if not "UNIVERSIDAD" in i]

    # extraer ejercicios de cada bloque
    exercise_pattern = r"EJERCICIO\s*(\d{1}\.\d{1}|\d{1})\.?"
    exercises_list = []

    for block, exercises_text in zip("ABCD", block_statements):
        # ejercicios del bloque
        exercises = re.split(exercise_pattern, exercises_text, flags=re.MULTILINE)
        # eliminar elementos vacíos
        exercises = [i for i in exercises if i]
        # guardar los ejercicios con su bloque y número
        exercise_numbers = exercises[::2]
        exercise_statements = exercises[1::2]
        for num, st in zip(exercise_numbers, exercise_statements):
            # limpiar puntuación del ejercicio
            clean_st = re.sub(r"\s*\(\d+(?:,\d{1,2})? puntos?\)", "", st)
            exercises_list.append(f"{block}{num} - {clean_st.strip()}")

    return exercises_list


def get_exam_information(file: Path) -> tuple:
    # year
    year_match = re.search(r"\d{4}", file.name)
    if year_match:
        year = int(year_match[0])

    subject_match = re.search(r"mates_ccss|quimica|fisica|mates_II", file.name)
    if subject_match:
        subject = subject_match[0]

    exam_match = re.search(r"modelo_\d{1}", file.name)
    if exam_match:
        exam = exam_match[0]
    return year, subject, exam


def get_exercise_number(st, year):
    if year == 2020:
        return st[0]
    elif year <= 2025:
        return st[:2]
    else:
        # 2026: A1, A2, B3.1, B3.2
        return st[:4].replace("-", "").strip()


def parse_exam_into_df(file: Path) -> pd.DataFrame:
    year, subject, exam = get_exam_information(file)
    exercises_list = []
    # 2009: los PDF son escaneos con un OCR que rompe algunos títulos de ejercicio;
    # se usa el .txt con el OCR rehecho que está junto a cada PDF
    txt_file = file.with_suffix(".txt")
    if year == 2009 and txt_file.exists():
        split_list = split_exercises_2009_txt(txt_file.read_text(encoding="utf-8"))
    else:
        exam_text = extract_pdf_text(file)
        if year <= 2019:
            split_list = split_exercises_2019(exam_text)
        elif year == 2020:
            split_list = split_exercises_2020(exam_text)
        elif year <= 2024:
            split_list = split_exercises_2024(exam_text)
        else:
            split_list = split_exercises_2025(exam_text)

    for ex in split_list:
        exercise_number = get_exercise_number(ex, year)
        statement = re.sub(rf"^{re.escape(exercise_number)}[-.\s]*", "", ex).strip()
        exercises_list.append(
            {
                "year": year,
                "subject": subject,
                "exam": exam,
                "exercise_number": exercise_number,
                "statement": statement,
                "file": str(Path.relative_to(file, ROOT)),
            }
        )

    return pd.DataFrame(exercises_list).sort_values(["year", "exam", "exercise_number"])


def get_exercise_name_pattern(year):
    if year < 2020: 
        pattern = r"^Ejercicio\s?\d{1}\.-"  # Ejercicio 1.-
    elif year == 2020:
        pattern = r"^EJERCICIO\s?\d{1}" # A.1    
    else:
        pattern = r"EJERCICIO\s?\d{1}"

    return pattern