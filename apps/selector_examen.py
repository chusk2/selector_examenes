from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path("~/code/selector_examenes").expanduser()


@st.cache_data
def load_data(csv_file, mtime):
    return pd.read_csv(csv_file)


def beautify_topic(topic):
    return topic.replace("_", " ").capitalize()


def encode_topic(topic):
    return topic.replace(" ", "_").lower()


CSV_PATH = ROOT / "CSV/classified_exercises_reviewed.csv"
df = load_data(CSV_PATH, CSV_PATH.stat().st_mtime)

# años de exámenes
years = sorted(df.loc[~df.revisado, "year"].unique(), reverse=True)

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
available_topics = sorted([beautify_topic(i) for i in df.topic.dropna().unique()])

# inicializar la máscara
mask = pd.Series(True, index=df.index)

st.set_page_config(layout="wide", page_title="Clasificador ejercicios selectividad")

st.title("Ejercicios de Selectividad")

if st.session_state.pop("just_saved", False):
    st.toast("Guardado", icon="✅")

if st.session_state.pop("classification_correct", False):
    st.toast("Clasificación correcta", icon="✅")

# el toggle se crea antes que los selectores para que su valor esté
# disponible en esta misma ejecución
st.toggle("Ejercicio específico", key="specific_exercise")

selected_topic = None
selected_exercise = None

with st.container(horizontal=True):
    # seleccionar un ejercicio en particular
    if st.session_state.specific_exercise:
        # elegir año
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

        # convocatorias del año seleccionado
        convocatorias_selected_year = sorted(
            df.loc[mask, "convocatoria"].unique(), key=convocatorias_dict.get
        )

        selected_conv = st.selectbox(
            label="Convocatoria",
            options=convocatorias_selected_year,
            index=None,
            disabled=not selected_year,
        )

        # con convocatoria seleccionada, añadir la máscara y habilitar widget de ejercicio
        if selected_conv:
            mask &= df.convocatoria == selected_conv

        # ejercicios de esa convocatoria
        available_exercises = sorted(df.loc[mask, "exercise_number"].unique())

        selected_exercise = st.selectbox(
            label="Ejercicio",
            options=available_exercises,
            index=None,
            disabled=not selected_conv,
        )

        # con ejercicio seleccionado, añadir la máscara
        if selected_exercise:
            mask &= df.exercise_number == selected_exercise

    else:
        # seleccionar año de los no clasificados por completo
        years = sorted(df[~df.revisado].year.unique(), reverse=True)

        selected_year = st.selectbox(
            label="Año",
            options=years,
            index=None,
            placeholder="Elige un año",
            width="stretch",
        )

        if selected_year:
            mask &= df.year == selected_year

        # año seleccionado, queda por elegir tema a revisar
        topics = sorted(df.loc[(mask) & (~df.revisado), "topic"].dropna().unique())
        selected_topic = st.selectbox(
            label="Tema",
            options=topics,
            index=None,
            # deshabilitado si se eligió un ejercicio específico
            disabled=not selected_year,
        )
        if selected_topic:
            mask &= df.topic == selected_topic

filtered_df = df[mask]
# mostrar los ejercicios del examen o ejercicio específico
if selected_year and (selected_topic or selected_exercise is not None):
    for idx, row in filtered_df.iterrows():
        st.markdown(
            f"#### {row.year} - {row.convocatoria} - {row.exercise_number} - {row.topic}"
        )
        st.write(row.statement.strip())
        st.write("\n")

        with st.container(horizontal=True, vertical_alignment="center"):
            corrected_topic = st.multiselect(
                label="Temas asignados",
                placeholder="Elige verdadero tema",
                options=available_topics,
                format_func=lambda t: t.replace("_", " ").capitalize(),
                key=f"tema_{idx}",
                width=350,
                default=beautify_topic(row.topic),
            )

        st.divider()

    # guardar las modificaciones de tema asignado
    # comprobación si algún tema asignado ha cambiado
    exam_exercises_topics = list(filtered_df.topic)
    indexes = list(filtered_df.index)
    # devuelve True si algún ejercicio tiene clasificación de tema
    # distinta a la original
    reassignment_check = any(
        [
            [t] != [encode_topic(i) for i in st.session_state[f"tema_{idx}"]]
            for t, idx in zip(exam_exercises_topics, indexes)
        ]
    )

    if st.button(
        "Guardar reasignación",
        key="guardar",
        disabled=not reassignment_check,  # se activa el botón si hay diferencias
        width="content",
    ):
        df["topic"] = df["topic"].astype("object")
        for idx in filtered_df.index:
            exercise_topics = st.session_state[f"tema_{idx}"]
            exercise_topics = [encode_topic(i) for i in exercise_topics]
            df.at[idx, "topic"] = exercise_topics

        # modo específico: se marca el ejercicio como revisado antes de
        # expandir, así todas sus filas (incluidos los temas nuevos) lo heredan
        if st.session_state.specific_exercise:
            df.loc[filtered_df.index, "revisado"] = True

        df = df.explode("topic", ignore_index=True)

        # modo por tema: se marcan como revisadas las filas del tema elegido
        if not st.session_state.specific_exercise:
            df.loc[
                (df.year == int(selected_year)) & (df.topic == selected_topic),
                "revisado",
            ] = True
        # eliminar duplicados (mismo ejercicio y tema), conservando la fila revisada
        df = (
            df.sort_values("revisado", ascending=False, kind="stable")
            .drop_duplicates(
                subset=["year", "convocatoria", "exercise_number", "topic"]
            )
            .sort_index()
            .reset_index(drop=True)
        )
        df.to_csv(CSV_PATH, index=False)
        load_data.clear()
        st.session_state["just_saved"] = True
        st.rerun()

    # marcar como revisado
    if st.button("Marcar como revisado", disabled=reassignment_check):
        # filtered_df contiene los ejercicios mostrados (por tema o el específico)
        df.loc[filtered_df.index, "revisado"] = True
        df.to_csv(CSV_PATH, index=False)
        load_data.clear()
        st.session_state["classification_correct"] = True
        st.rerun()
