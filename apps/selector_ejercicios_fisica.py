from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path("~/code/selector_examenes").expanduser()

TEMAS_FISICA = {
    "campo_gravitatorio": "campo gravitatorio",
    "plano_inclinado": "plano inclinado",
    "campo_electrico": "campo eléctrico",
    "campo_magnetico": "campo magnético",
    "induccion_magnetica": "inducción magnética",
    "movimiento_ondulatorio": "movimiento ondulatorio",
    "movimiento_armonico_simple": "movimiento armónico simple",
    "optica_fisica": "óptica física",
    "optica_geometrica": "óptica geométrica",
    "fisica_nuclear": "física nuclear",
    "fisica_moderna": "física moderna",
}

@st.cache_data
def load_data(csv_file, mtime):
    return pd.read_csv(csv_file)


def beautify_topic(topic):
    return TEMAS_FISICA[topic]


def beautify_exam(exam):
    return exam.replace("_", " ").title()


for key in ["year_key", "exam_model_key", "topic_key", "exercise_number_key"]:
    if key not in st.session_state:
        st.session_state[key] = None

def encode_topic(topic):
    return topic.replace(" ", "_").lower()


CSV_PATH = ROOT / "CSV/fisica/fisica_all_classified_exercises.csv"
df = load_data(CSV_PATH, CSV_PATH.stat().st_mtime)

# años de exámenes
years = sorted(df.year.unique(), reverse=True)

# temas
available_topics = sorted(df.topic.dropna().unique())

# inicializar la máscara
mask = pd.Series(True, index=df.index)

st.set_page_config(layout="wide", page_title="Selector ejercicios PAU")

st.title("Ejercicios de Física - PAU Andalucía")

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
        key="year_key"
    )

    # con año seleccionado, añadir la máscara y habilitar widget de convocatoria
    if selected_year:
        mask &= df.year == selected_year

    # CONVOCATORIA
    exams_selected_year = sorted(
        df.loc[mask, "exam"].unique())

    selected_exam = st.selectbox(
        label="Examen",
        placeholder="Selecciona un examen",
        options=exams_selected_year,
        index=None,
        disabled=not selected_year,
        key="exam_model_key"
    )

    # con convocatoria seleccionada, añadir la máscara y habilitar widget de ejercicio
    if selected_exam:
        mask &= df.exam == selected_exam

    # TEMA
    available_topics = sorted(df.loc[mask, "topic"].unique())

    selected_topic = st.selectbox(
        label="Tema",
        placeholder="Selecciona tema",
        options=available_topics,
        format_func=lambda x: TEMAS_FISICA[x].title(),
        index=None,
        key="topic_key"
    )

    # con ejercicio seleccionado, añadir la máscara
    if selected_topic:
        mask &= df.topic == selected_topic

    # EJERCICIO
    available_exercises = sorted(df.loc[mask, "exercise_number"].unique())

    selected_exercise = st.selectbox(
        label="Ejercicio",
        placeholder="Número de ejercicio",
        options=available_exercises,
        index=None,\
        key="exercise_number_key"
    )

    # con ejercicio seleccionado, añadir la máscara
    if selected_exercise:
        mask &= df.exercise_number == selected_exercise

filtered_df = (df[mask]
               .drop_duplicates(subset=["year", "exam", "exercise_number"])
               .sort_values(["exam", "exercise_number"])
               .reset_index(drop=True)
)

# mostrar los ejercicios del examen o ejercicio específico
if selected_year or selected_topic:
    year_string = selected_year if selected_year else "Todos los años"
    exam_string = beautify_exam(selected_exam).lower() if selected_exam else "todos los exámenes"
    topic_string = f"tema: {TEMAS_FISICA[selected_topic].lower()}" if selected_topic else "todos los temas"

    st.markdown(f"#### {year_string} - {exam_string}, {topic_string}")

    previous_exam = None
    for _, row in filtered_df.iterrows():
        # si no hay tema seleccionado ni examen
        if not selected_exam and not selected_topic and row.exam != previous_exam:
            # si es el primer ejercicio o es un ejercicio del siguiente examen
            exam_string = beautify_exam(row.exam)
            st.markdown(f"## {selected_year} - {exam_string}")
            previous_exam = row.exam

        exercise_name = (
            f"{row.year} - {beautify_exam(row.exam).lower()}, ejercicio {row.exercise_number} ({beautify_topic(row.topic).lower()})"
        )
        st.markdown(exercise_name)
        if Path(row.img_path).exists():
            st.image(row.img_path)
        else:
            st.warning(f"No encuentro la imagen: `{Path(row.img_path).relative_to(ROOT)}`")
    
    st.divider()
