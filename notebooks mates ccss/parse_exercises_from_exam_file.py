import re
from pathlib import Path
from math import ceil
import pdfplumber
import pandas as pd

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
        start_string = r"(BLOQUE\s*[A-D])"
    else:
        start_string = r"(EJERCICIO\s*[1-7])"
    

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



def extract_pdf_text(file):
    with pdfplumber.open(file) as pdf:
        exam_text = ""
        for idx, page in enumerate(pdf.pages, start=1):
            # page_text = extract_text_from_page(page)
            page_text = page.extract_text()

            exam_text += f"pagina {idx}\n\n{page_text}\n\n"
    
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
        pattern = r"EJERCICIO\s*\d{1}"  # EJERCICIO 1.
    
        # extract exercise numbers
        exercise_numbers = re.findall(pattern, exam_text, flags=re.MULTILINE)

        # añadir opción si es examen 2010-2019
        if exam_year <= 2019:
            exercise_numbers_integer = [int(re.sub(r"EJERCICIO\s*", "", i, flags=re.IGNORECASE)) for i in exercise_numbers]
            exercise_numbers = [
                f"{n}A" if idx <= 3 else f"{n}B"
                for idx, n in enumerate(exercise_numbers_integer)
            ]

        else:
            # limpiar cadena Ejercicio
            exercise_numbers = [re.sub(r"ejercicio\s*|BLOQUE[A-D]", "", i, flags=re.IGNORECASE)
                                for i in exercise_numbers]

        # split exam_text using exercise number pattern
        exercises = re.split(pattern, exam_text, flags=re.MULTILINE)

        # concatenate exercise number and exercise statement
        # exercises start from index 1
        exercises_list = [
            f"{ex_number}. {exercise.strip()}"
            for ex_number, exercise in zip(exercise_numbers, exercises[1:])
        ]
        
    else:
        # split exam_text using block number pattern
        # con paréntesis, re.split conserva el separador:
        # [preámbulo, "BLOQUE A", texto A, "BLOQUE B", texto B, ...]
        blocks = re.split(r"(BLOQUE\s*[A-D])", exam_text)
        exercises_list = []
        # cadena "BLOQUE A" comienza en 2do elemento de blocks
        # son 2 ejercicios por bloque, así que la siguiente
        # cadena "BLOQUE B" es tras 2 elementos
        # los enunciados aparecen en pares unidos empiezan en la posición 2 (0,1,2)
        for block_header, block_text in zip(blocks[1::2], blocks[2::2]):
            block_letter = block_header.replace("BLOQUE", "").strip()
            # separar los dos enunciados bajo cada BLOQUE y limpiar \n
            parts = [p for p in re.split(r"(EJERCICIO\s+\d)", block_text) if p !="\n"]
            for ex_header, ex_text in zip(parts[::2], parts[1::2]):
                exercise_number = ex_header.replace("EJERCICIO ", "")
                exercises_list.append(f"{exercise_number}{block_letter}. {ex_text.strip()}")

    return exercises_list


def get_exam_information(file: Path) -> tuple:
    # year
    year_match = re.search(r"\d{4}", file.name)
    if year_match:
        year = int(year_match[0])
    
    subject_match = re.search(r"mates_ccss|quimica|fisica|mates_II", file.name)
    if subject_match:
        subject = subject_match[0]

    modelo_match = re.search(r"modelo_\d{1}", file.name)
    if modelo_match:
        modelo = modelo_match[0]
    return year, subject, modelo


def get_exercise_number(st, year):
    if year <= 2019:
        return st[:2]
    elif year <= 2024:
        return st[0]
    elif year == 2025:
        return st[:2]
    else:
        return st[0]


def create_dataframe_from_exam(file: Path) -> pd.DataFrame:
    year, subject, exam = get_exam_information(file)
    exam_text = extract_exercises_from_pdf(file)
    exercises_list = []
    for ex in split_exercises(exam_text, year):
        exercise_number = get_exercise_number(ex, year)
        statement = ex.replace(exercise_number, "").replace(".", "").strip()
        exercises_list.append({
            "year": year,
            "subject" : subject,
            "exam": exam,
            "exercise_number": exercise_number,
            "statement": statement,
            "exam_file_path" : Path.relative_to(file, ROOT)
        })
            
    return pd.DataFrame(exercises_list).sort_values(["year", "exam", "exercise_number"])