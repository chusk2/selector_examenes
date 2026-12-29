"""Extracción de ejercicios de los exámenes de Matemáticas Aplicadas a las CCSS.

Todos los exámenes (2010-2026) marcan cada ejercicio con una línea que empieza
por ``EJERCICIO n``. Lo que cambia entre periodos es la agrupación:

- 2010-2019: dos opciones (``OPCIÓN A`` / ``OPCIÓN B``) de 4 ejercicios cada una.
- 2020-2025: cuatro bloques (``BLOQUE A``-``D``). 8 ejercicios (2020-2024) o 7 (2025).
- 2026-:     4 ejercicios, sin opciones ni bloques (cada uno puede ofrecer apartados A) / B)).

Un ejercicio puede continuar en la página siguiente, por lo que se devuelve como
una lista de *segmentos* (página, top, bottom, x0) que sirven tanto para extraer
el texto como para recortar la imagen.
"""

import re
from pathlib import Path

import pdfplumber

ROOT = Path("~/code/selector_examenes").expanduser()

EXERCISE_START = re.compile(r"^EJERCICIO\s*(\d)")
SECTION_START = re.compile(r"^(OPCI.{1,10}?N|BLOQUE)\s*([A-D])\b")
# la tabla de la Normal que algunos exámenes (2026) traen tras el último ejercicio
TABLE_START = re.compile(r"^FUNCI.{1,3}N DE DISTRIBUCI.{1,3}N", re.I)
# la cabecera repetida en cada página termina en una de estas líneas
HEADER_END = re.compile(r"CURSO\s*\d{4}\s*[-–—]\s*\d{4}|Justifique las respuestas")
# la cabecera ocupa siempre la parte superior de la página
HEADER_MAX_TOP = 260

# Caracteres que pdfplumber devuelve mal en algunos PDFs (fuentes sin ToUnicode)
CID_SPECIAL = {28: "fi", 190: "¿"}
CHAR_FIXES = str.maketrans({"Ø": "é", "Æ": "á", "œ": "ú", "æ": "ñ", "\x00": ""})


def get_exam_year(filename: Path) -> int:
    return int(Path(filename).stem[:4])


def fix_text(text: str) -> str:
    """Arregla los ``(cid:N)`` y algunas letras acentuadas mal codificadas."""

    def cid(match):
        n = int(match.group(1))
        return CID_SPECIAL.get(n, chr(n) if 160 <= n <= 255 else "")

    return re.sub(r"\(cid:(\d+)\)", cid, text).translate(CHAR_FIXES)


def is_exam_file(file: Path) -> bool:
    """False si el PDF no se puede abrir (p. ej. archivos ``._`` de macOS) o si es
    un documento de criterios de corrección en lugar de un examen."""
    try:
        with pdfplumber.open(file) as pdf:
            first_page = (pdf.pages[0].extract_text() or "").upper()
    except Exception:
        return False
    return "CRITERIOS" not in first_page


def list_exam_files(exams_folder: Path = ROOT / "PDF/examenes_mates_ccss") -> list:
    """Lista de ``(archivo, año, modelo)`` con los exámenes válidos.

    El modelo se numera 1, 2, 3... por orden de archivo dentro de cada año,
    ignorando los PDFs que no son exámenes (así 2020 queda en "Modelo 1-6").
    """
    exams = []
    for folder in sorted(p for p in exams_folder.iterdir() if p.is_dir()):
        year = int(folder.name[:4])
        valid_files = [f for f in sorted(folder.glob("*.pdf")) if is_exam_file(f)]
        for index, file in enumerate(valid_files, start=1):
            exams.append((file, year, f"Modelo {index}"))
    return exams


def get_exercises(file: Path) -> list:
    """Devuelve los ejercicios de un examen en orden de aparición.

    Cada ejercicio es un dict con:
        number    -- número de ejercicio ("1", "2", ...)
        section   -- "Opción A", "Bloque C"... (None si el examen no las tiene)
        segments  -- lista de dicts (page, top, bottom, x0) donde está el ejercicio;
                     ``bottom`` llega hasta el siguiente ejercicio / sección de la
                     página (o el final de la página) para incluir gráficas
        statement -- texto del enunciado
    """
    exercises = []
    current = None
    section = None
    page_markers = {}  # página -> alturas (top) de las líneas que abren ejercicio/sección
    page_heights = {}

    with pdfplumber.open(file) as pdf:
        for page_index, page in enumerate(pdf.pages):
            page_heights[page_index] = page.height
            page_markers[page_index] = []
            lines = page.extract_text_lines()
            for line in lines:
                line["text"] = fix_text(line["text"]).strip()

            # en la primera página aún no hay ejercicio abierto, así que la
            # cabecera no molesta; en las demás hay que saltársela
            header_bottoms = [
                l["bottom"]
                for l in lines
                if l["top"] < HEADER_MAX_TOP and HEADER_END.search(l["text"])
            ]
            header_end = max(header_bottoms) if header_bottoms and page_index > 0 else 0

            for line in lines:
                if line["bottom"] <= header_end + 0.5:
                    continue
                text = line["text"]

                # algunos PDFs tienen un "." suelto delante de OPCIÓN / BLOQUE
                clean_text = text.lstrip(". ")
                section_match = SECTION_START.match(clean_text)
                start_match = EXERCISE_START.match(text)

                if TABLE_START.match(clean_text):
                    current = None
                    page_markers[page_index].append(line["top"])
                    continue

                if section_match:
                    kind = "Opción" if clean_text.startswith("OPCI") else "Bloque"
                    section = f"{kind} {section_match.group(2)}"
                    current = None
                    page_markers[page_index].append(line["top"])
                    continue

                if start_match:
                    current = {
                        "number": start_match.group(1),
                        "section": section,
                        "lines": [],
                    }
                    exercises.append(current)
                    page_markers[page_index].append(line["top"])
                    # el enunciado se guarda sin la cabecera "EJERCICIO n"
                    text = EXERCISE_START.sub("", text).strip()

                if current is None:
                    continue

                current["lines"].append(
                    (page_index, line["top"], line["bottom"], line["x0"], text)
                )

    result = []
    for ex in exercises:
        segments = []
        for page_index in sorted({l[0] for l in ex["lines"]}):
            page_lines = [l for l in ex["lines"] if l[0] == page_index]
            top = min(l[1] for l in page_lines)
            last_bottom = max(l[2] for l in page_lines)
            # el recorte llega hasta la siguiente marca de la página (o el final)
            next_markers = [m for m in page_markers[page_index] if m > last_bottom - 1]
            bottom = min(next_markers) - 1 if next_markers else page_heights[page_index]
            segments.append(
                {
                    "page": page_index,
                    "top": top,
                    "bottom": max(bottom, last_bottom),
                    "x0": min(l[3] for l in page_lines),
                }
            )
        statement = "\n".join(l[4] for l in ex["lines"] if l[4]).strip()
        result.append(
            {
                "number": ex["number"],
                "section": ex["section"],
                "segments": segments,
                "statement": statement,
            }
        )
    return result
