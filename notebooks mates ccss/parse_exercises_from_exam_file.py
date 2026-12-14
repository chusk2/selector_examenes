import re
from pathlib import Path
from math import ceil
import pdfplumber

ROOT = Path("~/code/selector_examenes").expanduser()


def extract_exercises_from_pdf(file: Path) -> str:
    match_year = re.search(r"\d{4}", file.stem)
    if match_year:
        year = int(match_year.group(0))

    # inserto cabecera con nombre del archivo
    exam_text = f"{file.stem}\n" + "-" * len(file.stem) + "\n"

    # string donde comienzan los ejercicios en cada página
    if year <= 2019:
        start_string = "OPCIÓN"
    elif 2020 <= year <= 2025:
        start_string = r"(BLOQUE\s+[A-D])"
    else:
        start_string = r"(EJERCICIO\s+[1-7])"
    

    with pdfplumber.open(file) as pdf:
        for page in pdf.pages:
            # page_text = extract_text_from_page(page)
            page_text = page.extract_text()

            match = re.search(start_string, page_text)

            # recortar líneas iniciales hasta start_string
            if match:
                page_text = page_text[match.start() :]

                exam_text += f"{page_text}\n"

    return exam_text


def split_exercises(exam_text: str, exam_year: int) -> list:
    """Divide el texto del examen en ejercicios.
    El parámetro year_period ajusta el nombre de los ejercicios
    acorde al periodo del examen:
    - 2010 - 2019: year_period = 2010-2019
    - 2020 - 2024: year_period = 2020-2024
    - 2025 - : year_period = 2025+
    """

    # pattern to split exercises
    # depending on exercise year period
    if exam_year !=2025:
        pattern = r"EJERCICIO\s+\d{1}"  # EJERCICIO 1.
    
        # extract exercise numbers
        exercise_numbers = re.findall(pattern, exam_text, flags=re.MULTILINE)

        # añadir opción si es examen 2010-2019
        if exam_year <= 2019:
            exercise_numbers_integer = [int(i.replace("EJERCICIO ", "")) for i in exercise_numbers]
            exercise_numbers = [
                f"{n}A." if idx <= 3 else f"{n}B."
                for idx, n in enumerate(exercise_numbers_integer)
            ]

        # split exam_text using exercise number pattern
        exercises = re.split(pattern, exam_text, flags=re.MULTILINE)

        # concatenate exercise number and exercise statement
        # exercises start from index 1
        exercises_list = [
            f"{ex_number}{exercise}"
            for ex_number, exercise in zip(exercise_numbers, exercises[1:])
        ]
        
    else:
        # split exam_text using block number pattern
        # con paréntesis, re.split conserva el separador:
        # [preámbulo, "BLOQUE A", texto A, "BLOQUE B", texto B, ...]
        blocks = re.split(r"(BLOQUE\s+[A-D])", exam_text)
        exercises_list = []
        for block_header, block_text in zip(blocks[1::2], blocks[2::2]):
            block_letter = block_header[-1]
            parts = re.split(r"(EJERCICIO\s+\d)", block_text)
            for ex_header, ex_text in zip(parts[1::2], parts[2::2]):
                exercises_list.append(f"{ex_header}{block_letter} {ex_text}")

    return exercises_list


def clean_exercise_statement(st, year):
    if "PRUEBA DE EVALUACIÓN" in st:
        prueba_position = st.find("PRUEBA DE EVALUACIÓN")
        st = st[:prueba_position]

    # eliminar Opción A / B
    st = re.sub(r"Opci[oó]n [AB]", "", st)

    if year >= 2021:
        block_name_position = re.search(r"^[A-D]\)", st, flags=re.MULTILINE)
        if block_name_position:
            block_name_position = block_name_position.start()
            return st[:block_name_position].strip()
        else:
            return st.strip()
    else:
        return st.strip()

def get_exam_year(filename: Path) -> int:
    return int(filename.stem[:4])
