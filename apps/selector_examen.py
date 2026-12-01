
import streamlit as st
from pathlib import Path
import pandas as pd

ROOT = Path("~/code/selector_examenes").expanduser()

@st.cache_data
def load_data(csv_file):
    return pd.read_csv(csv_file)

df = load_data(ROOT / "CSV/classified_exercises.csv")

years = list(df.year.unique())
convocatorias = ["Junio", "Reserva 1", "Reserva 2", "Reserva 3", "Reserva 4", "Septiembre", "Julio"]
convocatorias_dict = {c:index for index, c in enumerate(convocatorias)}

st.set_page_config(layout="wide", page_title="Clasificador ejercicios selectividad")

st.title("Ejercicios de Selectividad")

with st.container(horizontal=True):
    selected_year = st.selectbox(label = "Año",
                                options=years,
                                index = None,
                                placeholder="Elige un año"
                                )

    if selected_year:
        filtered_df = df[df.year == selected_year]
        selected_convocatoria = st.selectbox(label="Convocatoria",
                                    options = sorted(filtered_df.convocatoria.unique(), key=convocatorias_dict.get)
                                    )

        if selected_convocatoria:
            filtered_df = filtered_df[filtered_df.convocatoria == selected_convocatoria]

        selected_exercise = st.selectbox(label="Ejercicio",
                                            options = sorted(filtered_df.exercise_number.unique())
                                            )

if selected_year and selected_convocatoria:
    cols_to_show = ["year", "convocatoria", "exercise_number", "topic"]

    filtered_df = filtered_df.sort_values("exercise_number")
    st.dataframe(filtered_df.head(), hide_index=True,
                 column_order=cols_to_show)

    topics = sorted([i.replace("_", " ").capitalize() for i in df.topic.unique()])

    for idx, row in filtered_df.iterrows():
        st.markdown(f"#### {row.year} - {row.convocatoria} - {row.exercise_number} - {row.topic}")
        st.write(row.statement.strip())
        st.write("\n")

        with st.container(horizontal=True, vertical_alignment="center"):
            corrected_topic = st.multiselect(
                label="Temas asignados",
                placeholder="Elige verdadero tema",
                options=topics,
                format_func=lambda t: t.replace("_", " ").capitalize(),
                key=f"tema_{idx}",
                width=350,
                default=[row.topic.replace("_", " ").capitalize()]
            )
            if len(corrected_topic) >=2 and st.button("Guardar reasignación", key=f"guardar_{idx}",
                         disabled=len(corrected_topic) == 1,
                         width="content"):
                # guardar los valores de distintos temas
                formated_corrected_topic_list = [i.lower().replace(" ", "_") for i in corrected_topic]
                df["topic"] = df["topic"].astype("object")
                df.at[idx, "topic"] = formated_corrected_topic_list
                df = df.explode("topic")
                df.to_csv(ROOT / "CSV/classified_exercises.csv", index=False)
                load_data.clear()
                st.toast("Guardado")
                st.rerun()

        st.divider()