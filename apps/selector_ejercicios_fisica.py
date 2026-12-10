from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path("~/code/selector_examenes").expanduser()


@st.cache_data
def load_data(csv_file, mtime):
    return pd.read_csv(csv_file)

for key in ["year_key", "modelo_key", "topic_key", "exercise_number_key"]:
    if key not in st.session_state:
        st.session_state[key] = None


TEMAS = {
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

st.title("Ejercicios de PAU Andalucía")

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
    modelos_selected_year = sorted(
        df.loc[mask, "modelo"].unique())

    selected_modelo = st.selectbox(
        label="Examen",
        placeholder="Selecciona un examen",
        options=modelos_selected_year,
        index=None,
        disabled=not selected_year,
        key="modelo_key"
    )

    # con convocatoria seleccionada, añadir la máscara y habilitar widget de ejercicio
    if selected_modelo:
        mask &= df.modelo == selected_modelo

    # TEMA
    available_topics = sorted(df.loc[mask, "topic"].unique())

    selected_topic = st.selectbox(
        label="Tema",
        placeholder="Selecciona tema",
        options=available_topics,
        format_func=lambda x: TEMAS[x].title(),
        index=None,
        #disabled=not selected_year,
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
        index=None,
        disabled=not selected_modelo,
        key="exercise_number_key"
    )

    # con ejercicio seleccionado, añadir la máscara
    if selected_exercise:
        mask &= df.exercise_number == selected_exercise


filtered_df = df[mask].sort_values(["modelo", "exercise_number"])

# mostrar los ejercicios del examen o ejercicio específico
if selected_year or selected_topic:
    modelo_string = selected_modelo if selected_modelo else "todos los exámenes"
    topic_string = (
        TEMAS[selected_topic].lower() if selected_topic else "todos los temas"
    )

    st.markdown(f"#### {selected_year} - {modelo_string}, {topic_string}")

    for idx, row in filtered_df.iterrows():
        exercise_name = (
            f"{row.year} - {row.modelo}, ejercicio {row.exercise_number}"
        )
        st.markdown(exercise_name)
        st.image(row.img_path)

        st.divider()
