#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WebApp: Calculadora de Macros — Streamlit (Python 3)
Autor: ChatGPT

Cómo ejecutar localmente:
  pip install streamlit
  streamlit run app.py

Lógica:
 - BMR: Mifflin–St Jeor (H: +5, M: -161)
 - Mantenimiento = BMR * multiplicador (1.35, 1.50, 1.70, 2.00)
 - Objetivo: déficit -20%, mantenimiento 0%, superávit +20%
 - %GC → categoría (ACE, por género) ⇒ grasa: 20/25/35 % de kcal (bajo/moderado/alto)
 - LBM (lb) = peso_kg * ((100-%GC)/100) * 2.2 ⇒ proteína = LBM * (1.6/1.4/1.2)
 - Carbohidratos = kcal_obj - (kcal_prote + kcal_grasa) / 4, ajustado a ≥ 0
 - Alertas clínicas (Potter 2025): H ≥25 sobrepeso, ≥30 obesidad; M ≥36 sobrepeso, ≥42 obesidad

Despliegue fácil:
 - Streamlit Community Cloud (gratuito) o HuggingFace Spaces (gradio/streamlit)
 - Render/Fly.io: ejecutar `streamlit run app.py` con web dyno
"""
from __future__ import annotations
import math
from dataclasses import dataclass
import pandas as pd
import streamlit as st

# -----------------------------
# Configuración de página
# -----------------------------
st.set_page_config(
    page_title="Calculadora de Macros",
    page_icon="🍽️",
    layout="centered",
)

# -----------------------------
# Utilidades
# -----------------------------
ACTIVITY_LEVELS = {
    "Sedentario (entreno 3–6 d/sem) — 1.35": 1.35,
    "Ligeramente activo (entreno 3–6 d/sem) — 1.50": 1.50,
    "Moderadamente activo (entreno 3–6 d/sem) — 1.70": 1.70,
    "Altamente activo (entreno 3–6 d/sem) — 2.00": 2.00,
}

GOALS = {
    "Déficit (-20%)": -0.20,
    "Mantenimiento (0%)": 0.0,
    "Superávit (+20%)": 0.20,
}

@dataclass
class Inputs:
    nombre: str
    sexo: str  # "H" | "M"
    peso_kg: float
    estatura_cm: float
    edad: int
    gc: float  # % grasa corporal
    actividad_mult: float
    objetivo_factor: float


def mifflin_st_jeor(kg: float, cm: float, edad: int, sexo: str) -> float:
    base = 10 * kg + 6.25 * cm - 5 * edad
    return base + 5 if sexo == "H" else base - 161


def categoria_grasa(gc: float, sexo: str) -> str:
    """Categorías por ACE.
    Hombres: <18 bajo; 18–24 moderado; ≥25 alto
    Mujeres: <25 bajo; 25–31 moderado; ≥32 alto
    """
    if sexo == "H":
        if gc < 18.0:
            return "bajo"
        elif gc <= 24.0:
            return "moderado"
        return "alto"
    else:
        if gc < 25.0:
            return "bajo"
        elif gc <= 31.0:
            return "moderado"
        return "alto"


def fat_share_from_category(cat: str) -> float:
    return {"bajo": 0.20, "moderado": 0.25, "alto": 0.35}[cat]


def protein_factor_from_category(cat: str) -> float:
    return {"alto": 1.2, "moderado": 1.4, "bajo": 1.6}[cat]


def clinical_alerts(gc: float, sexo: str) -> list[str]:
    alerts = []
    if sexo == "H":
        if gc >= 30.0:
            alerts.append("Obesidad por %GC (≥30% en hombres; Potter 2025).")
        elif gc >= 25.0:
            alerts.append("Sobrepeso por %GC (≥25% en hombres; Potter 2025).")
    else:
        if gc >= 42.0:
            alerts.append("Obesidad por %GC (≥42% en mujeres; Potter 2025).")
        elif gc >= 36.0:
            alerts.append("Sobrepeso por %GC (≥36% en mujeres; Potter 2025).")
    return alerts


def calcular(inputs: Inputs):
    bmr = mifflin_st_jeor(inputs.peso_kg, inputs.estatura_cm, inputs.edad, inputs.sexo)
    mantenimiento = bmr * inputs.actividad_mult
    kcal_obj = mantenimiento * (1 + inputs.objetivo_factor)

    cat = categoria_grasa(inputs.gc, inputs.sexo)
    # Grasa
    pct_fat = fat_share_from_category(cat)
    kcal_fat = pct_fat * kcal_obj
    g_fat = kcal_fat / 9.0

    # Proteína
    lbm_lb = inputs.peso_kg * ((100 - inputs.gc) / 100.0) * 2.2
    prot_factor = protein_factor_from_category(cat)
    g_prot = lbm_lb * prot_factor
    kcal_prot = g_prot * 4.0

    # Carbohidratos
    kcal_rest = kcal_obj - (kcal_prot + kcal_fat)
    g_carb = max(0.0, kcal_rest / 4.0)

    # Redondeos
    out = {
        "calorias_obj": int(round(kcal_obj)),
        "prote_g": int(round(g_prot)),
        "grasa_g": int(round(g_fat)),
        "carbs_g": int(round(g_carb)),
        "bmr": int(round(bmr)),
        "mant": int(round(mantenimiento)),
        "cat": cat,
        "lbm_lb": round(lbm_lb, 1),
        "kcal_prot": int(round(kcal_prot)),
        "kcal_fat": int(round(kcal_fat)),
        "kcal_rest": int(round(kcal_rest)),
    }
    alerts = clinical_alerts(inputs.gc, inputs.sexo)
    return out, alerts


# -----------------------------
# UI
# -----------------------------
st.title("Calculadora de Macros")
st.caption("Mifflin–St Jeor • ACE • Potter 2025")

with st.sidebar:
    st.header("Datos")
    nombre = st.text_input("Nombre", value="Usuario")
    sexo = st.radio("Género", options=["Hombre", "Mujer"], horizontal=True)
    sexo_code = "H" if sexo == "Hombre" else "M"

    col1, col2 = st.columns(2)
    with col1:
        peso_kg = st.number_input("Peso (kg)", min_value=30.0, max_value=300.0, value=75.0, step=0.5)
        edad = st.number_input("Edad (años)", min_value=13, max_value=90, value=29, step=1)
    with col2:
        estatura_cm = st.number_input("Altura (cm)", min_value=120.0, max_value=230.0, value=175.0, step=0.5)
        gc = st.number_input("% de grasa corporal", min_value=3.0, max_value=65.0, value=20.0, step=0.5)

    actividad_key = st.selectbox("Actividad (3–6 d/sem)", options=list(ACTIVITY_LEVELS.keys()))
    objetivo_key = st.radio("Objetivo", options=list(GOALS.keys()))

    st.divider()
    st.caption("Los valores por defecto son razonables. Ajusta según tu realidad.")

inputs = Inputs(
    nombre=nombre,
    sexo=sexo_code,
    peso_kg=peso_kg,
    estatura_cm=estatura_cm,
    edad=int(edad),
    gc=gc,
    actividad_mult=ACTIVITY_LEVELS[actividad_key],
    objetivo_factor=GOALS[objetivo_key],
)

if st.button("Calcular", type="primary"):
    out, alerts = calcular(inputs)

    st.subheader("Resultados")
    c1, c2, c3 = st.columns(3)
    c1.metric("Calorías objetivo", f"{out['calorias_obj']} kcal")
    c2.metric("Proteína", f"{out['prote_g']} g")
    c3.metric("Grasa", f"{out['grasa_g']} g")
    st.metric("Carbohidratos", f"{out['carbs_g']} g")

    with st.expander("Detalles"):
        st.write(
            f"**BMR:** {out['bmr']} kcal | **Mantenimiento:** {out['mant']} kcal (x{ACTIVITY_LEVELS[actividad_key]:.2f})\n\n"
            f"**Sexo:** {'hombre' if inputs.sexo=='H' else 'mujer'} | **%GC:** {inputs.gc:.1f}% → **categoría:** {out['cat']}\n\n"
            f"**LBM:** {out['lbm_lb']} lb | **Proteína:** ~{out['kcal_prot']} kcal | **Grasa:** ~{out['kcal_fat']} kcal"
        )
        if out["kcal_rest"] < 0:
            st.warning("El reparto de macros excede las calorías objetivo. Carbohidratos ajustados a 0 g.")

    for a in alerts:
        st.error(a)

    # Descarga CSV/JSON
    df = pd.DataFrame([
        {
            "nombre": inputs.nombre,
            "sexo": "H" if inputs.sexo=="H" else "M",
            "peso_kg": inputs.peso_kg,
            "estatura_cm": inputs.estatura_cm,
            "edad": inputs.edad,
            "%gc": inputs.gc,
            "actividad_mult": inputs.actividad_mult,
            "objetivo_factor": inputs.objetivo_factor,
            "calorias_obj": out['calorias_obj'],
            "prote_g": out['prote_g'],
            "grasa_g": out['grasa_g'],
            "carbs_g": out['carbs_g'],
            "bmr": out['bmr'],
            "mant": out['mant'],
            "lbm_lb": out['lbm_lb'],
            "cat": out['cat'],
        }
    ])

    st.download_button(
        label="Descargar CSV",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name="macros.csv",
        mime="text/csv",
    )
    st.download_button(
        label="Descargar JSON",
        data=df.to_json(orient="records", force_ascii=False).encode("utf-8"),
        file_name="macros.json",
        mime="application/json",
    )

else:
    st.info("Completa tus datos y pulsa **Calcular**.")
