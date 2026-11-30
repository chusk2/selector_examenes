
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
                                    options = ["Todas"] + list(filtered_df.convocatoria.unique())
                                    )

        if selected_convocatoria != "Todas":
            filtered_df = filtered_df[filtered_df.convocatoria == selected_convocatoria]

        topics = sorted(
            [i.replace("_", " ").capitalize() for i in filtered_df.topic.unique()]
        )
    
        selected_topic = st.selectbox(label="Tema",
                                    options = ["Todos"] + topics
                                    )

        if selected_topic != "Todos":
            reformated_topic = selected_topic.replace(" ", "_").lower()
            filtered_df = filtered_df[filtered_df.topic == reformated_topic]

if selected_year:
    if selected_topic != "Todos":
        cols_to_show = ["convocatoria", "exercise_number"]
    else:
        cols_to_show = ["convocatoria", "exercise_number", "topic"]

    output_df = filtered_df.sort_values(["year", "convocatoria", "exercise_number"], ascending=[False, True, True])
    
    st.dataframe(output_df.head(), hide_index=True,
                 column_order=cols_to_show)

    for _, row in output_df.iterrows():
        st.markdown(f"#### {row.year}, {row.convocatoria}. Ejercicio {row.exercise_number}")
        st.write(row.statement.strip())
        st.write("\n")




