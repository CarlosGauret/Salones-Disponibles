import os
from typing import List, Optional, Tuple

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Dashboard de Salones", page_icon="🏫", layout="wide")

DAY_ORDER = ["Lun", "Mar", "Mie", "Jue", "Vie", "Sab", "Dom"]


@st.cache_data
def load_data(uploaded_file, local_path: str) -> pd.DataFrame:
    if uploaded_file is not None:
        df = pd.read_excel(uploaded_file)
    elif local_path and os.path.exists(local_path):
        df = pd.read_excel(local_path)
    else:
        return pd.DataFrame()

    required_cols = ["AMBIENTE", "DIA", "Hora Inicio Clase", "Hora Fin Clase", "NOMBRE DEL CURSO", "DOCENTE", "SECCIÓN"]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Faltan columnas requeridas en el Excel: {missing}")

    df = df.copy()
    df["AMBIENTE"] = df["AMBIENTE"].astype(str).str.strip()
    df["DIA"] = df["DIA"].astype(str).str.strip().str[:3].str.title()
    df = df[df["DIA"].isin(DAY_ORDER)]

    df["inicio_min"] = df["Hora Inicio Clase"].apply(to_minutes)
    df["fin_min"] = df["Hora Fin Clase"].apply(to_minutes)
    df = df.dropna(subset=["inicio_min", "fin_min", "AMBIENTE", "DIA"])

    return df


def to_minutes(value) -> Optional[int]:
    if pd.isna(value):
        return None

    if isinstance(value, pd.Timedelta):
        return int(value.total_seconds() // 60)

    if hasattr(value, "hour") and hasattr(value, "minute"):
        return int(value.hour * 60 + value.minute)

    text = str(value).strip()
    if "days" in text:
        try:
            td = pd.to_timedelta(text)
            return int(td.total_seconds() // 60)
        except Exception:
            return None

    parsed = pd.to_datetime(text, format="%H:%M", errors="coerce")
    if pd.isna(parsed):
        parsed = pd.to_datetime(text, errors="coerce")
    if pd.isna(parsed):
        return None
    return int(parsed.hour * 60 + parsed.minute)


def min_to_hhmm(minutes: int) -> str:
    h = minutes // 60
    m = minutes % 60
    return f"{h:02d}:{m:02d}"


def overlap(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    return max(a_start, b_start) < min(a_end, b_end)


def filter_by_slot(df: pd.DataFrame, day: str, slot_start: int, slot_end: int) -> Tuple[pd.DataFrame, pd.DataFrame]:
    day_df = df[df["DIA"] == day].copy()
    occ_mask = day_df.apply(
        lambda r: overlap(int(r["inicio_min"]), int(r["fin_min"]), slot_start, slot_end), axis=1
    )
    occupied = day_df[occ_mask].copy()

    all_rooms = sorted(df["AMBIENTE"].dropna().unique().tolist())
    occ_rooms = set(occupied["AMBIENTE"].tolist())
    free_rooms = [r for r in all_rooms if r not in occ_rooms]

    free_df = pd.DataFrame({"AMBIENTE": free_rooms})
    return free_df, occupied


def occupancy_matrix(df: pd.DataFrame, day: str, step_min: int = 60) -> pd.DataFrame:
    rooms = sorted(df["AMBIENTE"].dropna().unique().tolist())
    start_min = int(df["inicio_min"].min())
    end_min = int(df["fin_min"].max())

    bins = list(range((start_min // step_min) * step_min, ((end_min + step_min - 1) // step_min) * step_min + step_min, step_min))
    labels = [f"{min_to_hhmm(b)}-{min_to_hhmm(b + step_min)}" for b in bins[:-1]]

    matrix = pd.DataFrame(0, index=rooms, columns=labels)
    day_df = df[df["DIA"] == day]

    for _, row in day_df.iterrows():
        room = row["AMBIENTE"]
        c_start = int(row["inicio_min"])
        c_end = int(row["fin_min"])
        for i, b_start in enumerate(bins[:-1]):
            b_end = bins[i + 1]
            if overlap(c_start, c_end, b_start, b_end):
                matrix.iat[matrix.index.get_loc(room), i] = 1

    return matrix


st.title("Disponibilidad de Salones")
st.caption("Consulta salones libres y ocupados por día y horario - Carlos Gauret")

with st.sidebar:
    st.header("Datos")
    uploaded = st.file_uploader("Sube el Excel de horarios", type=["xlsx"])
    default_path = r"c:\Users\USER\Downloads\libres_salones.xlsx"
    file_path = st.text_input("Ruta local del Excel (opcional)", value=default_path)

try:
    df = load_data(uploaded, file_path)
except Exception as e:
    st.error(f"Error al leer el archivo: {e}")
    st.stop()

if df.empty:
    st.warning("No se encontró un archivo válido. Sube un Excel o verifica la ruta local.")
    st.stop()

col1, col2, col3 = st.columns(3)
col1.metric("Total de registros", f"{len(df):,}")
col2.metric("Salones únicos", f"{df['AMBIENTE'].nunique():,}")
col3.metric("Cursos únicos", f"{df['NOMBRE DEL CURSO'].nunique():,}")

st.divider()

filter_col1, filter_col2, filter_col3 = st.columns([1, 1, 1])
with filter_col1:
    selected_day = st.selectbox("Día", DAY_ORDER, index=0)
with filter_col2:
    slot_start = st.time_input("Hora inicio consulta", value=pd.to_datetime("08:00").time(), step=1800)
with filter_col3:
    slot_end = st.time_input("Hora fin consulta", value=pd.to_datetime("10:00").time(), step=1800)

start_min = slot_start.hour * 60 + slot_start.minute
end_min = slot_end.hour * 60 + slot_end.minute

if end_min <= start_min:
    st.error("La hora fin debe ser mayor que la hora inicio.")
    st.stop()

free_df, occupied_df = filter_by_slot(df, selected_day, start_min, end_min)


tab1, tab2, tab3 = st.tabs(["Salones libres", "Salones ocupados", "Mapa de ocupación"])

with tab1:
    st.subheader(f"Salones libres: {selected_day} | {min_to_hhmm(start_min)}-{min_to_hhmm(end_min)}")
    st.metric("Cantidad de salones libres", len(free_df))
    st.dataframe(free_df, use_container_width=True, hide_index=True)

with tab2:
    st.subheader(f"Salones con clases: {selected_day} | {min_to_hhmm(start_min)}-{min_to_hhmm(end_min)}")
    st.metric("Cantidad de salones ocupados", occupied_df["AMBIENTE"].nunique())

    if occupied_df.empty:
        st.info("No hay clases en ese horario.")
    else:
        out = occupied_df[["AMBIENTE", "NOMBRE DEL CURSO", "DOCENTE", "SECCIÓN", "inicio_min", "fin_min"]].copy()
        out["Hora inicio"] = out["inicio_min"].astype(int).apply(min_to_hhmm)
        out["Hora fin"] = out["fin_min"].astype(int).apply(min_to_hhmm)
        out = out.drop(columns=["inicio_min", "fin_min"]).sort_values(["AMBIENTE", "Hora inicio"])
        st.dataframe(out, use_container_width=True, hide_index=True)

with tab3:
    st.subheader(f"Mapa de ocupación por bloques de 1 hora ({selected_day})")
    matrix = occupancy_matrix(df, selected_day, step_min=60)
    st.caption("1 = ocupado, 0 = libre")
    st.dataframe(matrix, use_container_width=True)
