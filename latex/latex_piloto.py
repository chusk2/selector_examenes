"""Piloto: pasar a LaTeX los ejercicios de UN examen.

Para cada ejercicio manda a Claude la imagen recortada + el texto extraído del PDF,
guarda el LaTeX, lo compila con tectonic, genera un PNG para compararlo con el
recorte y comprueba que no se ha perdido ningún número por el camino.

Uso:
    export ANTHROPIC_API_KEY=...
    python notebooks/scripts/latex_piloto.py quimica_2026_junio

Resultado en LATEX/quimica_2026_junio/:
    ejercicio_1A.tex / .pdf / .png   (uno por ejercicio)
    resultado.csv                    (compila, números que faltan, LaTeX)
"""

import base64
import re
import subprocess
import sys
from pathlib import Path

import anthropic
import pandas as pd
import pdfplumber

ROOT = Path("~/code/selector_examenes").expanduser()
CSV_PATH = ROOT / "CSV/all_classified_exercises.csv"
OUTPUT_ROOT = ROOT / "LATEX"

MODEL = "claude-sonnet-5-5"
RESOLUCION = 200  # dpi del PNG de revisión (el mismo que los recortes)


# ---------------------------------------------------------------------------
# Prompt y plantilla
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = r"""Eres un transcriptor de enunciados de exámenes de Química de Selectividad (Andalucía) a LaTeX.

Recibes la imagen de UN ejercicio y el texto que se extrajo de su PDF. Usa la imagen para la
estructura (apartados, tablas, reacciones) y el texto como referencia de los caracteres exactos:
no cambies ni inventes ningún número, fórmula o palabra.

Reglas:
- Devuelve SOLO el cuerpo del ejercicio, sin \documentclass, sin preámbulo, sin ```.
- NO incluyas el número del ejercicio (1A., B2., 3.-...): se añade aparte.
- Fórmulas y reacciones químicas siempre con mhchem: \ce{H2SO4}, \ce{SO4^2-}, \ce{Fe^3+},
  \ce{N2(g) + 3H2(g) <=> 2NH3(g)}, \ce{->}. Nunca subíndices a mano.
- Cantidades con unidades con siunitx: \qty{0,1}{mol.L^{-1}}, \qty{25}{\celsius}, \qty{1,5}{atm}.
  Mantén la coma decimal tal como aparece en el original.
- Magnitudes y expresiones matemáticas en modo matemático: $K_c$, $K_p$, $\Delta H^\circ$.
  El pH y el pOH van en texto normal, sin $...$ (en química no se escriben en cursiva).
- Los apartados a), b), c)... van en un entorno enumerate sin etiquetas personalizadas
  (\begin{enumerate} \item ... \end{enumerate}); el preámbulo ya les da el formato.
- Los datos finales ("Datos: Masas atómicas...") van en un párrafo aparte que empiece con \textbf{Datos:}.
- Tablas con tabular y booktabs (\toprule, \midrule, \bottomrule).
- Si hay una figura o gráfica que no se puede transcribir, pon \fbox{[Figura: breve descripción]}.
- No añadas nada que no esté en el enunciado (ni soluciones, ni comentarios)."""

LATEX_TEMPLATE = r"""\documentclass[varwidth=17cm,border=12pt]{standalone}
\usepackage[spanish,es-noshorthands]{babel}
\usepackage{amsmath}
\usepackage[version=4]{mhchem}
\usepackage{siunitx}
\sisetup{output-decimal-marker={,}}
\usepackage{booktabs}
\usepackage{enumitem}
\setlist[enumerate]{label=\textbf{\alph*)}, leftmargin=*, itemsep=2pt, topsep=4pt}
\setlength{\parindent}{0pt}
\begin{document}
\textbf{<<NUMERO>>.}\ <<CUERPO>>
\end{document}
"""


# ---------------------------------------------------------------------------
# Funciones
# ---------------------------------------------------------------------------

def image_path(relative_file_path: str, exercise_number: str) -> Path:
    """Ruta del recorte, con la misma convención que el notebook 04 y el visor."""
    pdf = Path(relative_file_path)
    stem = pdf.stem
    return ROOT / pdf.parent / stem / f"{stem}_exercise_images" / f"{stem}_ejercicio_{exercise_number}.png"


def exam_exercises(exam_stem: str) -> pd.DataFrame:
    """Ejercicios del examen, una fila por ejercicio (aunque tenga varios temas)."""
    df = pd.read_csv(CSV_PATH)
    df = df[df.relative_file_path.apply(lambda p: Path(p).stem) == exam_stem]
    if df.empty:
        sys.exit(f"No hay ejercicios en el CSV para el examen '{exam_stem}'")
    return (df.drop_duplicates(subset="exercise_number")
              .sort_values("exercise_number")
              .reset_index(drop=True))


def to_latex(client: anthropic.Anthropic, png: Path, statement: str) -> tuple[str, int, int]:
    """Manda imagen + texto a Claude. Devuelve (latex, tokens de entrada, tokens de salida)."""
    image_b64 = base64.standard_b64encode(png.read_bytes()).decode("utf-8")

    response = client.messages.create(
        model=MODEL,
        max_tokens=2000,
        system=SYSTEM_PROMPT,
        messages=[{
            "role": "user",
            "content": [
                {"type": "image",
                 "source": {"type": "base64", "media_type": "image/png", "data": image_b64}},
                {"type": "text",
                 "text": ("Texto extraído del PDF (los caracteres son fiables, el formato no):\n"
                          f"<texto>\n{statement}\n</texto>\n\n"
                          "Transcribe el ejercicio a LaTeX siguiendo las reglas.")},
            ],
        }],
    )
    latex = response.content[0].text.strip()

    # por si a pesar de las instrucciones viene envuelto en ```latex ... ```
    latex = re.sub(r"^```(?:latex|tex)?\s*|\s*```$", "", latex)

    return latex, response.usage.input_tokens, response.usage.output_tokens


def numbers(text: str) -> set[str]:
    """Números de un texto, normalizados con coma decimal.

    \\d solo encuentra dígitos normales: los subíndices y superíndices Unicode del
    texto extraído (H₂, 10⁻⁵) no cuentan, así que no se comparan los de las fórmulas.
    """
    text = text.replace("{,}", ",").replace("{.}", ".")
    return {n.replace(".", ",") for n in re.findall(r"\d+(?:[.,]\d+)?", text)}


def missing_numbers(statement: str, latex: str) -> list[str]:
    """Números del texto original que no aparecen en el LaTeX.

    Solo en ese sentido: el LaTeX tiene números de más (los de \\ce{H2SO4}) y eso no es error.
    """
    return sorted(numbers(statement) - numbers(latex))


def compile_latex(tex_file: Path) -> tuple[bool, str]:
    """Compila con tectonic. Devuelve (ha compilado, últimas líneas del log si falla)."""
    result = subprocess.run(
        ["tectonic", "--outdir", str(tex_file.parent), str(tex_file)],
        capture_output=True, text=True,
    )
    if result.returncode == 0:
        return True, ""
    return False, "\n".join(result.stderr.strip().splitlines()[-15:])


def pdf_to_png(pdf_file: Path) -> Path:
    """Primera (y única) página del PDF compilado a PNG, para compararla con el recorte."""
    png = pdf_file.with_suffix(".png")
    with pdfplumber.open(pdf_file) as pdf:
        pdf.pages[0].to_image(resolution=RESOLUCION).save(png)
    return png


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------

def main(exam_stem: str) -> None:
    client = anthropic.Anthropic()  # lee ANTHROPIC_API_KEY del entorno
    out_dir = OUTPUT_ROOT / exam_stem
    out_dir.mkdir(parents=True, exist_ok=True)

    results = []
    total_in = total_out = 0

    for row in exam_exercises(exam_stem).itertuples():
        ex = row.exercise_number
        png = image_path(row.relative_file_path, ex)
        if not png.exists():
            print(f"{ex}: no encuentro el recorte {png}")
            continue

        print(f"{ex}: pidiendo LaTeX...", end=" ", flush=True)
        body, tokens_in, tokens_out = to_latex(client, png, row.statement)
        total_in += tokens_in
        total_out += tokens_out

        tex_file = out_dir / f"ejercicio_{ex}.tex"
        tex_file.write_text(
            LATEX_TEMPLATE.replace("<<NUMERO>>", ex).replace("<<CUERPO>>", body),
            encoding="utf-8",
        )

        compiles, log = compile_latex(tex_file)
        if compiles:
            pdf_to_png(tex_file.with_suffix(".pdf"))

        missing = missing_numbers(row.statement, body)
        status = "OK" if compiles and not missing else "REVISAR"
        print(f"{status}" + (f" · faltan números: {missing}" if missing else "")
              + ("" if compiles else " · NO COMPILA"))
        if log:
            print(log)

        results.append({
            "exercise_number": ex,
            "compila": compiles,
            "numeros_que_faltan": ", ".join(missing),
            "latex": body,
        })

    pd.DataFrame(results).to_csv(out_dir / "resultado.csv", index=False, encoding="utf-8")
    print(f"\nTokens: {total_in} de entrada, {total_out} de salida")
    print(f"Resultados en {out_dir}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Uso: python latex_piloto.py <nombre_examen>   (p. ej. quimica_2026_junio)")
    main(sys.argv[1])
