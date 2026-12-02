
import streamlit as st
from pathlib import Path
import pandas as pd

ROOT = Path("~/code/selector_examenes").expanduser()

@st.cache_data
def load_data(csv_file, mtime):
    return pd.read_csv(csv_file)

CSV_PATH = ROOT / "CSV/classified_exercises.csv"
df = load_data(CSV_PATH, CSV_PATH.stat().st_mtime)

# años de exámenes
years = sorted(df.year.unique(), reverse=True)

# convocatorias con orden personalizado
convocatorias = ["Junio", "Reserva 1", "Reserva 2", "Reserva 3", "Reserva 4", "Septiembre", "Julio"]
convocatorias_dict = {c:index for index, c in enumerate(convocatorias)}

st.set_page_config(layout="wide", page_title="Clasificador ejercicios selectividad")

st.title("Ejercicios de Selectividad")

if st.session_state.pop("just_saved", False):
    st.toast("Guardado", icon="✅")

with st.container(horizontal=True):
    selected_year = st.selectbox(label = "Año",
                                options=years,
                                index = None,
                                placeholder="Elige un año",
                                width="stretch"
                                )

    # if selected_year and selected_year != "Todos":
    #     filtered_df = df[df.year == selected_year]
    #     selected_convocatoria = st.selectbox(
    #         label="Convocatoria",
    #         options = sorted(filtered_df.convocatoria.unique(), key=convocatorias_dict.get)
    #         )
    if selected_year:
        topics = sorted(df.loc[(df.year == selected_year) & (~df.revisado), "topic"].dropna().unique())
        selected_topic = st.selectbox(label="Tema", options=topics, index=None)
        if selected_topic:
            filtered_df = df[(df.year == selected_year) & (df.topic == selected_topic)]

        # if selected_convocatoria:
        #     filtered_df = filtered_df[filtered_df.convocatoria == selected_convocatoria]

        # selected_exercise = st.selectbox(label="Ejercicio",
        #                                  options = sorted(filtered_df.exercise_number.unique())
        #                                  )

# mostrar dataframe con ejercicios para el examen seleccionado
# if selected_year and selected_convocatoria:
#     cols_to_show = ["year", "convocatoria", "exercise_number", "topic"]

#     filtered_df = filtered_df.sort_values("exercise_number")
#     st.dataframe(data=filtered_df,
#                  hide_index=True,
#                  column_order=cols_to_show,
#                  column_config={"year" : st.column_config.NumberColumn("Año"),
#                                 "convocatoria" : st.column_config.TextColumn("Convocatoria"),
#                                 "exercise_number" : st.column_config.TextColumn("Ejercicio"),
#                                 "topic" : st.column_config.TextColumn("Tema")
#                                 }
#                                 )

def beautify_topic(topic):
    return topic.replace("_", " ").capitalize()

def encode_topic(topic):
    return topic.replace(" ", "_").lower()

available_topics = sorted([beautify_topic(i) for i in df.topic.dropna().unique()])

# mostrar los ejercicios del examen
if selected_topic:
    for idx, row in filtered_df.iterrows():
        st.markdown(f"#### {row.year} - {row.convocatoria} - {row.exercise_number} - {row.topic}")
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
                default=beautify_topic(row.topic)
            )                

        st.divider()

    # guardar las modificaciones de tema asignado
    # comprobación si algún tema asignado ha cambiado
    exam_exercises_topics = list(filtered_df.topic)
    indexes = list(filtered_df.index)
    reassignment_check = any([[t] != [encode_topic(i) for i in st.session_state[f"tema_{idx}"]]
                            for t,idx in zip(exam_exercises_topics, indexes)])

    if st.button("Guardar reasignación", key=f"guardar",
                        disabled=not reassignment_check,
                        width="content"):
        
        df["topic"] = df["topic"].astype("object")
        for idx in filtered_df.index:
            exercise_topics = st.session_state[f"tema_{idx}"]
            exercise_topics = [encode_topic(i) for i in exercise_topics]
            df.at[idx, "topic"] = exercise_topics

        df = df.explode("topic", ignore_index=True)
        # marcar como revisado
        df.loc[(df.year == int(selected_year)) & (df.topic == selected_topic), "revisado"] = True
        # eliminar duplicados (mismo ejercicio y tema), conservando la fila revisada
        df = (df.sort_values("revisado", ascending=False, kind="stable")
                .drop_duplicates(subset=["year", "convocatoria", "exercise_number", "topic"])
                .sort_index()
                .reset_index(drop=True))
        df.to_csv(ROOT / "CSV/classified_exercises.csv", index=False)
        load_data.clear()
        st.session_state["just_saved"] = True
        st.rerun()