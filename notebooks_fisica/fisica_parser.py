import re
from pathlib import Path

import pandas as pd
import pdfplumber

ROOT = Path("~/code/selector_examenes").expanduser()


def extract_text(file: Path) -> str:
    match_year = re.search(r"\d{4}", file.stem)
    if match_year:
        year = int(match_year.group(0))

    # inserto cabecera con nombre del archivo
    exam_text = f"{file.stem}\n" + "-" * len(file.stem) + "\n"

    # string donde comienzan los ejercicios
    if year <= 2019:
        start_string = "OPCIÓN"
    else:
        start_string = r"[AB]\d{1}\."

    with pdfplumber.open(file) as pdf:
        for page in pdf.pages:
            # page_text = extract_text_from_page(page)
            page_text = page.extract_text()
            
            match = re.search(start_string, page_text)
            
            # recortar líneas iniciales hasta start_string
            if match:
                page_text = page_text[match.start():]
                    
            # salto de línea al final de cada página: sin él, la primera línea de la página
            # siguiente se pega a la última de esta ("...t = 1 s.B2. a)") y el patrón
            # de split_exercises, que exige inicio de línea (^), no detecta ese ejercicio
            # (p. ej. B2 en 2024 modelos 1, 3 y 6 quedaba dentro de B1)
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
    if exam_year <= 2020:
        pattern = r"(^\d{1})\."  # 1.
    elif exam_year == 2021:
        pattern = r"^[A-D]\.[1-2]" # A.1
    elif exam_year <= 2024:
        pattern = r"^[A-D][1-2]\.?" # A1.
    elif exam_year <= 2026:
        pattern = r"^[A-D]\)"

    # split exam_text using exercise number pattern
    exercises = re.split(pattern, exam_text, flags=re.MULTILINE)

    # extract exercise numbers
    exercise_numbers = re.findall(pattern, exam_text, flags=re.MULTILINE)

    # añadir opción si es examen 2010-2019
    if exam_year <= 2019:
        exercise_numbers_integer = [int(i) for i in exercise_numbers]
        exercise_numbers = [f"A{n}" if idx <= 3 else f"B{n}" for idx, n in enumerate(exercise_numbers_integer)]
        # concatenate exercise number and exercise statement
        # exercises start from index 2
        exercises_list = [f"{ex_number} - {exercise.strip()}" for ex_number, exercise in zip(exercise_numbers, exercises[2::2])]

    elif exam_year == 2020:
        exercises_list = [f"{ex_number} - {exercise.strip()}" for ex_number, exercise in zip(exercise_numbers, exercises[2::2])]

    else:
        # concatenate exercise number and exercise statement
        # exercises start from index 1
        exercises_list = [f"{ex_number.replace(".", "")} - {exercise.replace(".", "").strip()}" for ex_number, exercise in zip(exercise_numbers, exercises[1:])]

    return exercises_list


def clean_exercise_statement(st, year):
    # remove only the page header: the exercise may continue after it
    st = re.sub(r"^PRUEBA DE (?:ACCESO|EVALUACIÓN).*?CURSO ?\d{4}-\d{4}[ \t]*\n?",
                "", st, flags=re.MULTILINE | re.DOTALL)

    # remove the trailing "OPCIÓN B" and whatever follows it
    st = re.sub(r"^OPCI[ÓO]N [AB].*\Z", "", st, flags=re.MULTILINE | re.DOTALL)

    # remove the title of the next block: "C) ONDAS..."
    if year >= 2021:
        block_title = re.search(r"^[A-D]\)", st, flags=re.MULTILINE)
        if block_title:
            st = st[:block_title.start()]

    return st.strip()

## Extraer número de ejercicio a partir del texto del enunciado.
# Año 2010-19: A1, A2, A3, A4, B1, B2, B3, B4  
# Año 2020: 1, 2, 3, 4, 5, 6, 7, 8  
# Año 2021-24: A1, A2, B1, B2, C1, C2, D1, D2   
# Año 2025: A), B), C), D)

def get_exercise_number(row):
    
    if row.year <= 2019:
        exercise_number = row.statement[:2]  # 1A
        statement = row.statement[5:].strip()

    elif row.year == 2020:
        exercise_number = row.statement[0]  # 1. remove the dot
        statement = row.statement[4:].strip()

    elif row.year <= 2024:    
        exercise_number = row.statement[:2]
        statement = row.statement[5:].strip()
    
    else: 
        exercise_number = row.statement[:2]
        statement = row.statement[5:].strip()

    return exercise_number, statement


def get_exam_year(filename: Path) -> int:
    return int(filename.stem[:4])


def get_exam_info(file):
    filename = file.stem
    
    subject_match = re.search(r"quimica|química|mates_II|mates_ccss|fisica", filename)
    subject = subject_match[0] if subject_match else None
    
    year_match = re.search(r"\d{4}", filename)
    year = year_match[0] if year_match else None

    if year and subject:
        exam_match = re.search(r"modelo_\d{1}", filename)
        if exam_match:
            exam = exam_match[0]
        year = int(year)
    else:
        exam = None

    return subject, year, exam


def get_exercise_numbers(file, df):
    _, year, exam = get_exam_info(file)

    exercises = (df[(df.year == year) & (df.exam == exam)]
                 .exercise_number
                 .dropna()
                 .drop_duplicates()
    )

    # A1, A2... B4: alphabetical order matches the reading order of the exam
    return sorted(exercises)


def parse_exam_into_df(file: Path) -> pd.DataFrame:
    year, subject, exam = get_exam_info(file)
    exam_text = extract_text(file)
    exercises = split_exercises(exam_text, year)
    exercises_list = []
    for ex in exercises:
        exercise_number = get_exercise_number(ex, year)
        statement = ex.replace(exercise_number, "").replace(".", "").strip()
        exercises_list.append({
            "year": year,
            "subject" : subject,
            "exam": exam,
            "exercise_number": exercise_number,
            "statement": statement,
            "file" : Path.relative_to(file, ROOT)
        })
            
    return pd.DataFrame(exercises_list).sort_values(["year", "exam", "exercise_number"])