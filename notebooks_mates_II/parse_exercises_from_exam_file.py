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

# def extract_exercises_from_pdf(file: Path) -> str:
#     match_year = re.search(r"\d{4}", file.stem)
#     if match_year:
#         year = int(match_year.group(0))

#     # inserto cabecera con nombre del archivo
#     exam_text = f"{file.stem}\n" + "-" * len(file.stem) + "\n"

#     # string donde comienzan los ejercicios en cada página
#     if year <= 2019:
#         start_string = "OPCIÓN"
#     elif 2020 <= year <= 2025:
#         start_string = r"(BLOQUE\s*[A-D])"
#     else:
#         start_string = r"(EJERCICIO\s*[1-7])"

#     with pdfplumber.open(file) as pdf:
#         for page in pdf.pages:
#             # page_text = extract_text_from_page(page)
#             page_text = page.extract_text()

#             match = re.search(start_string, page_text)
#             # páginas que continúan ejercicios sin cabecera propia (p. ej. 2014
#             # modelos 1 y 2: "OPCIÓN B" queda al final de la 1ª página y la 2ª
#             # empieza directamente por "EJERCICIO 1"): cortar desde el ejercicio
#             if not match:
#                 match = re.search(r"EJERCICIO\s*\d", page_text)

#             # recortar líneas iniciales hasta start_string
#             if match:
#                 page_text = page_text[match.start() :]

#                 exam_text += f"{page_text}\n"

#     return exam_text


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

    # separar por página u opción al principio de línea
    option_pattern = r"^Opci\s?on\s[AB]|pagina [12]"
    option_statements = re.split(option_pattern, exam_text, flags=re.M)
    # limpiar fragmentos extraidos
    option_statements = [i.strip() for i in option_statements[1:] if not "UNIVERSIDADES" in i]

    # extraer ejercicios de cada trozo de opción
    exercises_list = []
    # patrón para reconocer el ejercicio
    exercise_pattern = r"Ejercicio\s*(\d{1})\.-"
    # en cada página, extraer sus ejercicios
    # página 1: opción A, página 2: opción B
    for exam_option, option_text in zip(["A", "B"], option_statements):
        exercise_splits = re.split(exercise_pattern, option_text, flags=re.M)[1:]
        exercise_numbers = exercise_splits[::2]
        exercise_statements = exercise_splits[1::2]
        for num, st in zip(exercise_numbers, exercise_statements):
            # limpiar puntuación del ejercicio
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
    for exam_option, option_text in zip(["A", "B"], option_statements[1:]):
        exercise_splits = re.split(exercise_pattern, option_text, flags=re.MULTILINE)[1:]  # 1er elemento es ""
        exercise_numbers = exercise_splits[::2]
        exercise_statements = exercise_splits[1::2]
        for num, st in zip(exercise_numbers, exercise_statements):
            # limpiar puntuación del ejercicio
            clean_st = re.sub(r"\s*[\[\(]\d+(?:[,\.]\d{1,2})? puntos?[\)\]]", "", st)
            exercises_list.append(f"{exam_option}{num}. {clean_st.strip()}")

    return exercises_list


def split_exercises_2024(exam_text: str) -> list:
    """Divide el texto del examen en ejercicios."""

    exam_text = normalize_text(exam_text)

    # separar por página u opción al principio de línea
    option_pattern = r"^BLOQUE\s(?:[A-D])|pagina [12]"
    option_statements = re.split(option_pattern, exam_text, flags=re.M)
    # limpiar fragmentos extraidos
    option_statements = [i.strip() for i in option_statements[1:] if not "UNIVERSIDAD" in i]

    # extraer ejercicios de cada trozo de opción
    exercises_list = []
    # patrón para reconocer el ejercicio
    exercise_pattern = r"EJERCICIO\s*(\d{1})\.?"
    # en cada página, extraer sus ejercicios
    # página 1: opción A, página 2: opción B
    for exam_option, option_text in zip(["A", "B", "C", "D"], option_statements):
        exercise_splits = re.split(exercise_pattern, option_text, flags=re.M)[1:]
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
    block_statements = re.split(block_pattern, exam_text, flags=re.M)

    # limpiar fragmentos extraidos
    block_statements = [i.strip() for i in block_statements[1:] if not "UNIVERSIDAD" in i]

    # extraer ejercicios de cada bloque
    exercise_pattern = r"EJERCICIO\s*(\d{1}\.\d{1}|\d{1})\.?"
    exercises_list = []

    for block, exercises_text in zip("ABCD", block_statements):
        # ejercicios del bloque
        exercises = re.split(exercise_pattern, exercises_text, flags=re.M)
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
    if year <= 2025:
        return st[:2]
    else:
        # 2026: A1, A2, B3.1, B3.2
        return st[:4].replace("-", "").strip()


def create_dataframe_from_exam(file: Path) -> pd.DataFrame:
    year, subject, exam = get_exam_information(file)
    exam_text = extract_pdf_text(file)
    exercises_list = []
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
        statement = ex.replace(exercise_number, "").replace(".", "").strip()
        exercises_list.append(
            {
                "year": year,
                "subject": subject,
                "exam": exam,
                "exercise_number": exercise_number,
                "statement": statement,
                "exam_file_path": Path.relative_to(file, ROOT),
            }
        )

    return pd.DataFrame(exercises_list).sort_values(["year", "exam", "exercise_number"])
