from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path("~/code/selector_examenes").expanduser()


@st.cache_data
def load_data(csv_file, mtime):
    return pd.read_csv(csv_file)


def beautify_topic(topic):
    return topic.replace("_", " ").capitalize()


# TEMAS = {
#     "programacion_lineal": "programación lineal",
#     "matrices": "matrices",
#     "sistemas_ecuaciones": "sistemas de ecuaciones",
#     "derivadas": "derivadas y rectas tangentes",
#     "continuidad_derivabilidad": "continuidad y derivabilidad",
#     "monotonia_curvatura": "monotonía, extremos y curvatura",
#     "asintotas_representacion": "asíntotas y representación",
#     "integrales": "integrales y áreas",
#     "probabilidad_sucesos": "probabilidad y sucesos",
#     "probabilidad_condicionada": "probabilidad condicionada y total",
#     "distribuciones": "distribución binomial y normal",
#     "intervalo_confianza_media": "intervalo de confianza (media)",
#     "intervalo_confianza_proporcion": "intervalo de confianza (proporción)",
#     "contraste_hipotesis": "contraste de hipótesis",
#     "muestreo": "muestreo y distribución muestral",
# }

TEMAS = {
    "programacion_lineal": "programación lineal",
    "matrices": "matrices",
    "sistemas_ecuaciones": "sistemas de ecuaciones",
    "funciones" : "funciones",
    # "derivadas": "derivadas y rectas tangentes",
    # "continuidad_derivabilidad": "continuidad y derivabilidad",
    # "monotonia_curvatura": "monotonía, extremos y curvatura",
    # "asintotas_representacion": "asíntotas y representación",
    # "integrales": "integrales y áreas",
    # "probabilidad_sucesos": "probabilidad y sucesos",
    # "probabilidad_condicionada": "probabilidad condicionada y total",
    "distribucion_binomial": "distribución binomial",
    "distribucion_normal" : "distribucion normal",
    # "intervalo_confianza_media": "intervalo de confianza (media)",
    # "intervalo_confianza_proporcion": "intervalo de confianza (proporción)",
    "probabilidad" : "probabilidad",
    "inferencia_estadistica" : "inferencia estadística",
    "contraste_hipotesis": "contraste de hipótesis",
    "muestreo": "muestreo y distribución muestral",
}


def encode_topic(topic):
    return topic.replace(" ", "_").lower()


CSV_PATH = ROOT / "CSV/mates_ccss/mates_ccss_all_classified_exercises.csv"
df = load_data(CSV_PATH, CSV_PATH.stat().st_mtime)

# años de exámenes
years = sorted(df.year.unique(), reverse=True)

# temas
available_topics = sorted(df.topic.dropna().unique())

# inicializar la máscara
mask = pd.Series(True, index=df.index)

st.set_page_config(layout="wide", page_title="Selector ejercicios PAU")

st.title("Ejercicios de Matemáticas CCSS - PAU Andalucía")

selected_topic = None
selected_exercise = None

with st.container(horizontal=True):
    # seleccionar un ejercicio en particular
    years = sorted(df.year.unique(), reverse=True)
    selected_year = st.selectbox(
        label="Año",
        options=years,
        index=None,
        placeholder="Elige un año",
        width="stretch",
    )

    # con año seleccionado, añadir la máscara y habilitar widget de convocatoria
    if selected_year:
        mask &= df.year == selected_year

    # CONVOCATORIA
    modelos_selected_year = sorted(
        df.loc[mask, "exam"].unique())

    selected_exam = st.selectbox(
        label="Examen",
        placeholder="Selecciona un examen",
        options=modelos_selected_year,
        index=None,
        disabled=not selected_year,
    )

    # con convocatoria seleccionada, añadir la máscara y habilitar widget de ejercicio
    if selected_exam:
        mask &= df.exam == selected_exam

    # TEMA
    available_topics = sorted(df.loc[mask, "topic"].dropna().unique())

    selected_topic = st.selectbox(
        label="Tema",
        placeholder="Selecciona tema",
        options=available_topics,
        format_func=lambda x: TEMAS[x].capitalize(),
        index=None
    )

    # con ejercicio seleccionado, añadir la máscara
    if selected_topic:
        mask &= df.topic == selected_topic

    # EJERCICIO
    available_exercises = sorted(df.loc[mask, "exercise_number"].unique())

    selected_exercise = st.selectbox(
        label="Ejercicio",
        placeholder="Ejercicio",
        options=available_exercises,
        index=None,
        disabled=not selected_exam,
    )

    # con ejercicio seleccionado, añadir la máscara
    if selected_exercise:
        mask &= df.exercise_number == selected_exercise


# un ejercicio con varios temas aparece una vez por tema: mostrarlo solo una vez
filtered_df = (
    df[mask]
    .drop_duplicates(["year", "exam", "exercise_number"])
    .sort_values(["year", "exam", "exercise_number"], ascending=[False, True, True])
)

# mostrar los ejercicios del examen o ejercicio específico
if selected_year or selected_topic:
    modelo_string = selected_exam if selected_exam else "todos los exámenes"
    topic_string = (
        TEMAS[selected_topic] if selected_topic else "todos los temas"
    )

    st.markdown(f"#### {selected_year} - {modelo_string}, {topic_string}")

    for idx, row in filtered_df.iterrows():
        exercise_name = (
            f"{row.year} - examen {row.exam.replace("_", " ")}, ejercicio {row.exercise_number}"
        )
        st.markdown(exercise_name)
        #st.text(row.statement)
        img_path = ROOT / row.img_path
        if img_path.exists():
            st.image(str(img_path))
        else:
            st.warning(f"No se encuentra la imagen: {img_path}")

        st.divider()
