
import streamlit as st
from pathlib import Path
import pandas as pd

ROOT = Path("~/code/selector_examenes").expanduser()

@st.cache_data
def load_data(csv_file):
    return pd.read_csv(csv_file)

df = load_data(ROOT / "CSV/classified_exercises.csv")

years = list(df.year.unique())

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
                                    options = list(filtered_df.convocatoria.unique())
                                    )

        if selected_convocatoria:
            filtered_df = filtered_df[filtered_df.convocatoria == selected_convocatoria]

        selected_exercise = st.selectbox(label="Ejercicio",
                                            options = sorted(filtered_df.exercise_number.unique())
                                            )

        topics = sorted(
            [i.replace("_", " ").capitalize() for i in df.topic.unique()]
        )
    
        corrected_topic = st.selectbox(label="Tema corregido",
                                    options = topics,
                                    index=None )

if selected_year and selected_convocatoria:
    cols_to_show = ["year", "convocatoria", "exercise_number", "topic"]

    if corrected_topic:
        if st.button("Guardar cambios"):
            mask = (df.year == selected_year) & (df.convocatoria == selected_convocatoria) & (df.exercise_number == selected_exercise) 
            df.loc[mask, "topic"] = corrected_topic
    filtered_df = filtered_df.sort_values("exercise_number")
    st.dataframe(filtered_df.head(), hide_index=True,
                 column_order=cols_to_show)

    for _, row in filtered_df.iterrows():
        st.markdown(f"#### {row.year}, {row.convocatoria}. Ejercicio {row.exercise_number}")
        st.write(row.statement.strip())
        st.write("\n")




