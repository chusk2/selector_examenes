from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path("~/code/selector_examenes").expanduser()


@st.cache_data
def load_data(csv_file, mtime):
    return pd.read_csv(csv_file)


def beautify_topic(topic):
    return topic.replace("_", " ").capitalize()


TEMAS = {
    "acido_base": "Ácido-base",
    "equilibrio_quimico": "Equilibrio químico",
    "termoquimica": "Termoquímica",
    "redox": "Redox",
    "formulacion": "Formulación",
    "cantidad_quimica": "Cantidad química",
    "enlace_quimico": "Enlace químico",
    "reactividad_organica": "Reactividad orgánica",
    "propiedades_periodicas": "Propiedades periódicas",
    "configuracion_electronica": "Configuración electrónica",
    "solubilidad": "Solubilidad",
    "cinetica": "Cinética",
}


def encode_topic(topic):
    return topic.replace(" ", "_").lower()


CSV_PATH = ROOT / "CSV/all_classified_exercises.csv"
df = load_data(CSV_PATH, CSV_PATH.stat().st_mtime)

# años de exámenes
years = sorted(df.year.unique(), reverse=True)

# convocatorias con orden personalizado
convocatorias = [
    "Junio",
    "Reserva 1",
    "Reserva 2",
    "Reserva 3",
    "Reserva 4",
    "Septiembre",
    "Julio",
]
convocatorias_dict = {c: index for index, c in enumerate(convocatorias)}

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
    )

    # con año seleccionado, añadir la máscara y habilitar widget de convocatoria
    if selected_year:
        mask &= df.year == selected_year

    # CONVOCATORIA
    convocatorias_selected_year = sorted(
        df.loc[mask, "convocatoria"].unique(), key=convocatorias_dict.get
    )

    selected_conv = st.selectbox(
        label="Convocatoria",
        placeholder="Selecciona convocatoria",
        options=convocatorias_selected_year,
        index=None,
        disabled=not selected_year,
    )

    # con convocatoria seleccionada, añadir la máscara y habilitar widget de ejercicio
    if selected_conv:
        mask &= df.convocatoria == selected_conv

    # TEMA
    available_topics = sorted(df.loc[mask, "topic"].unique())

    selected_topic = st.selectbox(
        label="Tema",
        placeholder="Selecciona tema",
        options=available_topics,
        format_func=lambda x: TEMAS[x],
        index=None,
        disabled=not selected_year,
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
        disabled=not selected_conv,
    )

    # con ejercicio seleccionado, añadir la máscara
    if selected_exercise:
        mask &= df.exercise_number == selected_exercise


filtered_df = df[mask].sort_values(
    ["convocatoria", "exercise_number"],
    key=lambda s: s.map(convocatorias_dict) if s.name == "convocatoria" else s,
)

# mostrar los ejercicios del examen o ejercicio específico
if selected_year:
    conv_string = selected_conv if selected_conv else "todas las convocatorias"
    topic_string = (
        TEMAS[selected_topic].lower() if selected_topic else "todos los temas"
    )

    st.markdown(f"#### {selected_year} - {conv_string}, {topic_string}")

    for idx, row in filtered_df.iterrows():
        exercise_name = (
            f"{row.year} - {row.convocatoria}, ejercicio {row.exercise_number}"
        )
        st.markdown(exercise_name)
        st.image(row.img_path)

        st.divider()
