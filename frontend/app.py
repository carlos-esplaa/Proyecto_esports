"""
Esports Predictor - Streamlit Frontend
Main entry point. Run with: streamlit run frontend/app.py
"""
import streamlit as st

st.set_page_config(
    page_title="Esports Predictor",
    page_icon="🎮",
    layout="wide",
    initial_sidebar_state="expanded",
)

API_BASE_URL = "http://localhost:8000/api/v1"

st.sidebar.title("Esports Predictor")
st.sidebar.markdown("Prediccion y recomendacion para esports competitivos")
st.sidebar.markdown("---")

st.sidebar.markdown(
    """
    **Instrucciones:**
    1. Selecciona el juego en las pestanas
    2. Introduce los equipos / composiciones
    3. Obtén recomendaciones en tiempo real

    **Requisitos:**
    - Backend FastAPI corriendo en `localhost:8000`
    - Modelos ML entrenados
    """
)

st.title("🎮 Esports Predictor")
st.markdown("### Sistema de prediccion y recomendacion para League of Legends y Valorant")
st.markdown("---")

tab_lol, tab_val = st.tabs(["🏆 League of Legends", "🔫 Valorant"])

with tab_lol:
    st.markdown("#### Selecciona la pagina de League of Legends en el menu lateral")
    st.info("Navega a **League of Legends** en el sidebar para usar el draft predictor.")

with tab_val:
    st.markdown("#### Selecciona la pagina de Valorant en el menu lateral")
    st.info("Navega a **Valorant** en el sidebar para usar el composition predictor.")

st.markdown("---")
st.markdown(
    "<div style='text-align: center; color: gray;'>"
    "Esports Predictor v0.1.0 | Powered by Riot Games API + Machine Learning"
    "</div>",
    unsafe_allow_html=True,
)
