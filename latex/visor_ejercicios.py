from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path("~/code/selector_examenes").expanduser()
CSV_PATH = ROOT / "CSV/all_classified_exercises.csv"

# orden en el que se muestran las convocatorias (no alfabético)
CONVOCATORIAS = ["Junio", "Reserva 1", "Reserva 2", "Reserva 3", "Reserva 4", "Septiembre", "Julio"]


def beautify_topic(topic):
    return topic.replace("_", " ").capitalize()


def image_path(row):
    """Ruta de la imagen recortada, siguiendo la convención del notebook 04:
    PDF/examenes_quimica/2010_quimica/quimica_2010_junio/
        quimica_2010_junio_exercise_images/quimica_2010_junio_ejercicio_1A.png
    """
    pdf = Path(row.relative_file_path)
    stem = pdf.stem  # nombre del pdf sin ".pdf"
    return ROOT / pdf.parent / stem / f"{stem}_exercise_images" / f"{stem}_ejercicio_{row.exercise_number}.png"


@st.cache_data
def load_data(csv_file, mtime):
    df = pd.read_csv(csv_file)

    # un ejercicio con varios temas ocupa varias filas: lo dejo en una sola fila
    # con la lista de sus temas, para no mostrar la misma imagen dos veces
    df = (df.groupby(["year", "convocatoria", "exercise_number", "relative_file_path"], as_index=False)
            .agg(topics=("topic", lambda t: sorted(set(t)))))

    df["img_path"] = df.apply(image_path, axis=1)

    # columna auxiliar para ordenar las convocatorias según CONVOCATORIAS
    df["conv_order"] = df.convocatoria.map({c: i for i, c in enumerate(CONVOCATORIAS)})
    return df.sort_values(["year", "conv_order", "exercise_number"], ascending=[False, True, True])


st.set_page_config(layout="wide", page_title="Ejercicios de Selectividad · Química")
st.title("Ejercicios de Selectividad · Química")

# el mtime hace que la caché se invalide cuando cambia el CSV
df = load_data(CSV_PATH, CSV_PATH.stat().st_mtime)

# ---------- filtros ----------
# cada selectbox empieza vacío (index=None), que significa "sin filtrar".
# las opciones de cada uno dependen de lo elegido en los anteriores
with st.container(horizontal=True):
    year = st.selectbox("Año", sorted(df.year.unique(), reverse=True),
                        index=None, placeholder="Todos")
    filtered = df if year is None else df[df.year == year]

    convocatorias = [c for c in CONVOCATORIAS if c in filtered.convocatoria.unique()]
    convocatoria = st.selectbox("Convocatoria", convocatorias,
                                index=None, placeholder="Todas")
    if convocatoria is not None:
        filtered = filtered[filtered.convocatoria == convocatoria]

    available_topics = sorted({t for topics in filtered.topics for t in topics})
    topic = st.selectbox("Tema", available_topics, format_func=beautify_topic,
                         index=None, placeholder="Todos")
    if topic is not None:
        filtered = filtered[filtered.topics.apply(lambda topics: topic in topics)]

# sin ningún filtro serían más de mil imágenes: pido al menos uno
if year is None and convocatoria is None and topic is None:
    st.info("Elige al menos un año, una convocatoria o un tema.")
    st.stop()

st.caption(f"{len(filtered)} ejercicios")

# si hay versión LaTeX (generada por latex_piloto.py), mostrarla junto al recorte
compare_latex = st.toggle("Comparar con LaTeX")


def latex_png(row):
    """PNG compilado por latex_piloto.py: LATEX/<examen>/ejercicio_<n>.png"""
    stem = Path(row.relative_file_path).stem
    return ROOT / "LATEX" / stem / f"ejercicio_{row.exercise_number}.png"

# ---------- imágenes ----------
# agrupo por examen para poner un encabezado por cada uno
for (exam_year, exam_conv), exam in filtered.groupby(["year", "convocatoria"], sort=False):
    st.subheader(f"{exam_year} · {exam_conv}")
    for row in exam.itertuples():
        st.markdown(f"**Ejercicio {row.exercise_number}** · "
                    + ", ".join(beautify_topic(t) for t in row.topics))
        if not row.img_path.exists():
            st.warning(f"No encuentro la imagen: `{row.img_path.relative_to(ROOT)}`")
        elif compare_latex and latex_png(row).exists():
            # recorte original y versión LaTeX lado a lado
            original_col, latex_col = st.columns(2)
            original_col.image(str(row.img_path), caption="Original")
            latex_col.image(str(latex_png(row)), caption="LaTeX")
        else:
            st.image(str(row.img_path))
    st.divider()
