from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path("~/code/selector_examenes").expanduser()

TOPICS = {
    'quimica': {
        'Formulación': 'Formulación',
        'configuracion_electronica': 'Configuración electrónica',
        'redox': 'Redox',
        'reactividad_organica': 'Reactividad orgánica',
        'termoquimica': 'Termoquímica',
        'solubilidad': 'Solubilidad',
        'acido_base': 'Ácido base',
        'cantidad_quimica': 'Cantidad química',
        'enlace_quimico': 'Enlace químico',
        'equilibrio_quimico': 'Equilibrio químico',
        'cinetica': 'Cinética',
        'propiedades_periodicas': 'Propiedades periódicas'
    },
    'mates_II': {
        'funciones': 'Funciones',
        'integrales': 'Integrales',
        'algebra': 'Álgebra',
        'geometría': 'Geometría',
        'distribucion_normal_binomial': 'Distribución normal binomial',
        'probabilidad': 'Probabilidad',
    },
    'mates_ccss': {
        'programacion_lineal': 'Programación lineal',
        'matrices': 'Matrices',
        'funciones': 'Funciones',
        'probabilidad': 'Probabilidad',
        'inferencia_estadistica': 'Inferencia estadística',
        'contraste_hipotesis': 'Contraste hipótesis',
        'muestreo': 'Muestreo',
        'distribucion_normal': 'Distribución normal',
        'distribucion_binomial': 'Distribución binomial',
        'sistemas_ecuaciones': 'Sistemas ecuaciones'
    },
    'fisica': {
        'campo_gravitatorio': 'Campo gravitatorio',
        'optica_fisica': 'Óptica física',
        'induccion_magnetica': 'Inducción magnética',
        'fisica_moderna': 'Física moderna',
        'campo_electrico': 'Campo eléctrico',
        'fisica_nuclear': 'Física nuclear',
        'plano_inclinado': 'Plano inclinado',
        'movimiento_ondulatorio': 'Movimiento ondulatorio',
        'movimiento_armonico_simple': 'Movimiento armónico simple',
        'campo_magnetico': 'Campo magnético',
        'optica_geometrica': 'Óptica geométrica'
    }
}


@st.cache_data
def load_data(csv_file, mtime):
    return pd.read_csv(csv_file)


def save_topic(idx, new_topic_key):
    """Callback del botón: guarda el tema en el CSV y reinicia los widgets."""
    new_topics = st.session_state[new_topic_key]
    if not new_topics:
        return

    # cargar los datos
    data = pd.read_csv(CSV_PATH)
    # copiar los datos de la fila a modificar
    base_row = data.loc[idx]
    # crear máscara de filas a modificar
    mask = (data.year == base_row.year) & (
        data.exam == base_row.exam) & (
            data.exercise_number == base_row.exercise_number
            ) 
    # excluir filas de la máscara
    data = data[~mask]
    
    new_rows = pd.DataFrame([{**base_row.to_dict(), "topic": t, "reviewed" : True} for t in new_topics])
    data = pd.concat([data, new_rows], ignore_index=True)
    data.to_csv(CSV_PATH, index=False)

    # disable toggle
    st.session_state[f"reassign_toggle_{idx}"] = False


def encode_topic(topic):
    return topic.replace(" ", "_").lower()


def beautify_topic(topic):
    return topic.replace("_", " ").capitalize()

CSV_PATH = ROOT / "CSV/classified_exercises_reviewed_global.csv"
df = load_data(CSV_PATH, CSV_PATH.stat().st_mtime)

# años de exámenes
years = sorted(df.year.unique(), reverse=True)

# temas
available_topics = sorted(df.topic.dropna().unique())

# inicializar la máscara
mask = pd.Series(True, index=df.index)

st.set_page_config(layout="wide", page_title="Selector ejercicios PAU")

st.title("Ejercicios de PAU Andalucía")

for key in ["selected_year_key", "selected_subject_key", "selected_topic_key"]:
    if key not in st.session_state:
        st.session_state[key] = None

selected_exercise = None

with st.container(horizontal=True, vertical_alignment="center"):

    # seleccionar una asignatura
    subjects = sorted(df.subject.unique())
    subjects_formatted = {
        "fisica" : "Física",
        "mates_II" : "Matemáticas II",
        "mates_ccss" : "Matemáticas CCSS",
        "quimica" : "Química"
    }

    selected_subject = st.selectbox(
        label="Asignatura",
        options=subjects,
        format_func=lambda x: subjects_formatted[x],
        index=None,
        placeholder="Elige una asignatura",
        key="selected_subject_key"
    )

    # con año seleccionado, añadir la máscara y habilitar widget de convocatoria
    if selected_subject:
        mask &= (df.subject == selected_subject)
    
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
        mask &= (df.year == selected_year)

    # EXAMEN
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
        mask &= (df.exam == selected_exam)

    # TEMA
    available_topics = sorted(df.loc[mask, "topic"].dropna().unique())

    if selected_subject:
        selected_topic = st.selectbox(
            label="Tema",
            placeholder="Selecciona tema",
            options=available_topics,
            format_func=lambda x: TOPICS[selected_subject][x],
            index=None,
            disabled=not selected_subject
        )

        # con ejercicio seleccionado, añadir la máscara
        if selected_topic:
            mask &= (df.topic == selected_topic)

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
        mask &= (df.exercise_number == selected_exercise)

# show only not reviewed
if st.toggle("Not Reviewed?"):
    mask &= (~df.reviewed)

# lista de ejercicios multitema
multitopic_rows = (df
                   .dropna(subset=["topic"])
                   .groupby(["year", "subject", "exam", "exercise_number"])["topic"]
                   .agg(lambda x: sorted(x.unique()))
)

filtered_df = (df[mask]
               .drop_duplicates(["year", "exam", "exercise_number"])
               .sort_values(["year", "exam", "exercise_number"],
                            ascending=[False, True, True])
)
# un ejercicio con varios temas aparece una vez por tema: mostrarlo solo una vez
# y al mismo tiempo, mostrar la lista de temas que tiene asignados

# mostrar los ejercicios del examen o ejercicio específico
if selected_year or selected_subject:
    modelo_string = selected_exam if selected_exam else "todos los exámenes"
    topic_string = (
        beautify_topic(selected_topic) if selected_topic else "todos los temas"
    )

    st.markdown(f"#### {selected_year} - {modelo_string}, {topic_string}")

    for idx, row in filtered_df.dropna(subset=["topic"]).iterrows():

        # obtener lista de temas asociados al ejercicio
        exercise_topics = multitopic_rows.get(
            (row.year, row.exam, row.exercise_number), [row.topic])
        topics_string = ", ".join(TOPICS[selected_subject][t].lower() for t in exercise_topics)
        # preparar el string del nombre del ejercicio
        exercise_name = (
            f"{row.year} - examen {row.exam.replace('_', ' ')}, "
            f"ejercicio {row.exercise_number}, temas: **{topics_string}**."
        )

        st.markdown(exercise_name)
        #st.text(row.statement)
        # asignar nuevo tema si está activado el modo edición
        if st.toggle(label="Reasignar tema",
                     key=f"reassign_toggle_{idx}"):
            # clave estable: identidad del ejercicio + temas actuales
            # (idx cambia al reescribir el CSV, y si los temas cambian el
            # widget se reinicia con el nuevo default)
            exercise_id = f"{row.year}_{row.exam}_{row.exercise_number}"
            nt_key = (f"reassigned_topic_selection_key_{exercise_id}_"
                      f"{'-'.join(exercise_topics)}")
            available_topics = sorted(df[df.subject == selected_subject].topic.unique())
            st.multiselect(label="Nuevo tema",
                         options=available_topics,
                         format_func=beautify_topic,
                         default=exercise_topics,
                         key=nt_key)
            st.button("Guardar", key=f"save_topic_key_{exercise_id}",
                      on_click=save_topic, args=(idx, nt_key))

        img_path = ROOT / row.img_path
        if img_path.exists():
            st.image(str(img_path))
        else:
            st.warning(f"No se encuentra la imagen: {img_path}")

        st.divider()
    if st.button("Mark all as reviewed"):
        df.loc[mask, "reviewed"] = True
        df.to_csv(CSV_PATH, index=False, encoding="utf-8")
        st.toast("Todos los ejercicios han sido marcados como revisados.")
        st.rerun()
