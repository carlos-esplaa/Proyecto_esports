"""
Valorant Composition Predictor page.
"""
import streamlit as st
import httpx

API_BASE_URL = "http://localhost:8000/api/v1"

st.set_page_config(page_title="Valorant Comp Predictor", page_icon="🔫", layout="wide")
st.title("🔫 Valorant - Composition Predictor")
st.markdown("Selecciona mapa, agentes aliados y enemigos para obtener recomendaciones.")
st.markdown("---")


@st.cache_data(ttl=300)
def fetch_agents():
    try:
        response = httpx.get(f"{API_BASE_URL}/val/agents", timeout=10)
        if response.status_code == 200:
            return response.json()
    except Exception:
        pass
    return []


@st.cache_data(ttl=300)
def fetch_maps():
    try:
        response = httpx.get(f"{API_BASE_URL}/val/maps", timeout=10)
        if response.status_code == 200:
            return response.json()
    except Exception:
        pass
    return []


AGENT_FALLBACK = [
    "Brimstone", "Viper", "Omen", "Astra", "Harbor", "Clove",
    "Jett", "Phoenix", "Raze", "Reyna", "Yoru", "Neon", "Iso", "Waylay",
    "Sova", "Breach", "Skye", "KAY/O", "Fade", "Gekko", "Tejo",
    "Cypher", "Killjoy", "Sage", "Chamber", "Deadlock", "Vyse",
]

MAP_FALLBACK = [
    "Ascent", "Bind", "Haven", "Split", "Icebox",
    "Breeze", "Fracture", "Pearl", "Lotus", "Sunset", "Abyss",
]


def get_agents():
    agents = fetch_agents()
    if agents:
        return sorted([a["name"] for a in agents])
    return AGENT_FALLBACK


def get_maps():
    maps_data = fetch_maps()
    if maps_data:
        return [m["name"] for m in maps_data]
    return MAP_FALLBACK


agents = get_agents()
maps = get_maps()

selected_map = st.selectbox("🗺️ Mapa", options=maps)

st.markdown("---")

col_ally, col_enemy = st.columns(2)

with col_ally:
    st.markdown("### 🟢 Equipo Aliado")
    ally_agents = []
    for i in range(5):
        agent = st.selectbox(
            f"Agente {i+1} (Aliado)",
            options=["-- Seleccionar --"] + agents,
            key=f"ally_{i}",
        )
        if agent != "-- Seleccionar --":
            ally_agents.append(agent)

with col_enemy:
    st.markdown("### 🔴 Equipo Enemigo")
    enemy_agents = []
    for i in range(5):
        agent = st.selectbox(
            f"Agente {i+1} (Enemigo)",
            options=["-- Seleccionar --"] + agents,
            key=f"enemy_{i}",
        )
        if agent != "-- Seleccionar --":
            enemy_agents.append(agent)

st.markdown("---")

col_side, col_btn = st.columns([1, 1])
with col_side:
    ally_side = st.radio("Tu lado es:", ["Blue (Atacante)", "Red (Defensor)"], horizontal=True)
    side_value = "Blue" if "Blue" in ally_side else "Red"
with col_btn:
    predict_btn = st.button(
        "🔮 Predecir Composicion", type="primary", use_container_width=True
    )

if predict_btn:
    with st.spinner("Calculando prediccion..."):
        try:
            response = httpx.post(
                f"{API_BASE_URL}/predict/val/composition",
                json={
                    "map_name": selected_map,
                    "ally_agents": ally_agents,
                    "enemy_agents": enemy_agents,
                    "ally_side": side_value,
                },
                timeout=30,
            )

            if response.status_code == 200:
                data = response.json()

                st.markdown("### 📊 Resultados")

                win_prob = data.get("win_probability", 0.5)
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Probabilidad de Victoria", f"{win_prob:.1%}")
                with col2:
                    st.metric("Mapa", selected_map)
                with col3:
                    st.metric("Agentes seleccionados", f"{len(ally_agents)}/5")

                st.markdown("#### 🏅 Agentes Recomendados")
                recs = data.get("recommended_agents", [])
                if recs:
                    rec_cols = st.columns(min(len(recs), 5))
                    for i, rec in enumerate(recs[:5]):
                        with rec_cols[i]:
                            st.markdown(f"**{rec['agent']}**")
                            st.progress(rec["confidence"])
                            st.caption(f"Confianza: {rec['confidence']:.1%}")
                else:
                    st.warning("No se obtuvieron recomendaciones.")
            else:
                st.error(f"Error del servidor: {response.status_code}")
        except httpx.ConnectError:
            st.error(
                "No se pudo conectar al backend. "
                "Asegurate de que el servidor este corriendo: `uvicorn app.main:app --reload`"
            )
        except Exception as e:
            st.error(f"Error: {e}")
