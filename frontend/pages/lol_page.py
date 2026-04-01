"""
League of Legends Draft Predictor page.
"""
import streamlit as st
import httpx

API_BASE_URL = "http://localhost:8000/api/v1"

st.set_page_config(page_title="LoL Draft Predictor", page_icon="🏆", layout="wide")
st.title("🏆 League of Legends - Draft Predictor")
st.markdown("Selecciona los picks y bans para obtener recomendaciones de draft en tiempo real.")
st.markdown("---")


@st.cache_data(ttl=300)
def fetch_champions():
    try:
        response = httpx.get(f"{API_BASE_URL}/lol/champions", timeout=10)
        if response.status_code == 200:
            return response.json()
    except Exception:
        pass
    return []


LOL_CHAMPIONS_FALLBACK = [
    "Aatrox", "Ahri", "Akali", "Akshan", "Alistar", "Amumu", "Anivia",
    "Annie", "Aphelios", "Ashe", "Aurelion Sol", "Azir", "Bard",
    "Bel'Veth", "Blitzcrank", "Brand", "Braum", "Briar", "Caitlyn",
    "Camille", "Cassiopeia", "Cho'Gath", "Corki", "Darius", "Diana",
    "Dr. Mundo", "Draven", "Ekko", "Elise", "Evelynn", "Ezreal",
    "Fiddlesticks", "Fiora", "Fizz", "Galio", "Gangplank", "Garen",
    "Gnar", "Gragas", "Graves", "Gwen", "Hecarim", "Heimerdinger",
    "Hwei", "Illaoi", "Irelia", "Ivern", "Janna", "Jarvan IV", "Jax",
    "Jayce", "Jhin", "Jinx", "K'Sante", "Kai'Sa", "Kalista", "Karma",
    "Karthus", "Kassadin", "Katarina", "Kayle", "Kayn", "Kennen",
    "Kha'Zix", "Kindred", "Kled", "Kog'Maw", "LeBlanc", "Lee Sin",
    "Leona", "Lillia", "Lissandra", "Lucian", "Lulu", "Lux",
    "Malphite", "Malzahar", "Maokai", "Master Yi", "Milio",
    "Miss Fortune", "Mordekaiser", "Morgana", "Naafiri", "Nami",
    "Nasus", "Nautilus", "Neeko", "Nidalee", "Nilah", "Nocturne",
    "Nunu & Willump", "Olaf", "Orianna", "Ornn", "Pantheon", "Poppy",
    "Pyke", "Qiyana", "Quinn", "Rakan", "Rammus", "Rek'Sai", "Rell",
    "Renata Glasc", "Renekton", "Rengar", "Riven", "Rumble", "Ryze",
    "Samira", "Sejuani", "Senna", "Seraphine", "Sett", "Shaco",
    "Shen", "Shyvana", "Singed", "Sion", "Sivir", "Skarner", "Smolder",
    "Sona", "Soraka", "Swain", "Sylas", "Syndra", "Tahm Kench",
    "Taliyah", "Talon", "Taric", "Teemo", "Thresh", "Tristana",
    "Trundle", "Tryndamere", "Twisted Fate", "Twitch", "Udyr", "Urgot",
    "Varus", "Vayne", "Veigar", "Vel'Koz", "Vex", "Vi", "Viego",
    "Viktor", "Vladimir", "Volibear", "Warwick", "Wukong", "Xayah",
    "Xerath", "Xin Zhao", "Yasuo", "Yone", "Yorick", "Yuumi", "Zac",
    "Zed", "Zeri", "Ziggs", "Zilean", "Zoe", "Zyra",
]


def get_champion_list():
    champs = fetch_champions()
    if champs:
        return sorted([c["name"] for c in champs])
    return LOL_CHAMPIONS_FALLBACK


champions = get_champion_list()

col_blue, col_mid, col_red = st.columns([2, 1, 2])

with col_blue:
    st.markdown("### 🔵 Equipo Azul (Blue Side)")
    blue_picks = []
    for i in range(5):
        pick = st.selectbox(
            f"Pick {i+1} (Blue)",
            options=["-- Seleccionar --"] + champions,
            key=f"blue_pick_{i}",
        )
        if pick != "-- Seleccionar --":
            blue_picks.append(pick)

with col_red:
    st.markdown("### 🔴 Equipo Rojo (Red Side)")
    red_picks = []
    for i in range(5):
        pick = st.selectbox(
            f"Pick {i+1} (Red)",
            options=["-- Seleccionar --"] + champions,
            key=f"red_pick_{i}",
        )
        if pick != "-- Seleccionar --":
            red_picks.append(pick)

with col_mid:
    st.markdown("### ⛔ Bans")
    bans = []
    for i in range(10):
        ban = st.selectbox(
            f"Ban {i+1}",
            options=["-- Seleccionar --"] + champions,
            key=f"ban_{i}",
        )
        if ban != "-- Seleccionar --":
            bans.append(ban)

st.markdown("---")

col_side, col_btn = st.columns([1, 1])
with col_side:
    team_side = st.radio("Tu equipo es:", ["blue", "red"], horizontal=True)
with col_btn:
    predict_btn = st.button("🔮 Predecir Draft", type="primary", use_container_width=True)

if predict_btn:
    with st.spinner("Calculando prediccion..."):
        try:
            response = httpx.post(
                f"{API_BASE_URL}/predict/lol/draft",
                json={
                    "blue_picks": blue_picks,
                    "red_picks": red_picks,
                    "bans": bans,
                    "team_side": team_side,
                    "pick_position": len(blue_picks) + len(red_picks),
                },
                timeout=30,
            )

            if response.status_code == 200:
                data = response.json()

                st.markdown("### 📊 Resultados de Prediccion")

                win_prob = data.get("win_probability", 0.5)
                col_wp1, col_wp2, col_wp3 = st.columns(3)
                with col_wp1:
                    st.metric("Probabilidad de Victoria", f"{win_prob:.1%}")
                with col_wp2:
                    st.metric("Picks Blue", len(blue_picks))
                with col_wp3:
                    st.metric("Picks Red", len(red_picks))

                st.markdown("#### 🏅 Campeones Recomendados")
                recs = data.get("recommended_champions", [])
                if recs:
                    rec_cols = st.columns(min(len(recs), 5))
                    for i, rec in enumerate(recs[:5]):
                        with rec_cols[i]:
                            st.markdown(f"**{rec['champion']}**")
                            st.progress(rec["confidence"])
                            st.caption(f"Confianza: {rec['confidence']:.1%}")
                else:
                    st.warning("No se obtuvieron recomendaciones.")

                if data.get("recommended_build"):
                    st.markdown("#### 🛠️ Build Recomendada")
                    build = data["recommended_build"]
                    st.write(f"**Items:** {', '.join(build.get('items', []))}")
                    if build.get("win_rate"):
                        st.write(f"**Win Rate del Build:** {build['win_rate']:.1%}")
            else:
                st.error(f"Error del servidor: {response.status_code}")
        except httpx.ConnectError:
            st.error(
                "No se pudo conectar al backend. "
                "Asegurate de que el servidor este corriendo: `uvicorn app.main:app --reload`"
            )
        except Exception as e:
            st.error(f"Error: {e}")

st.markdown("---")

predict_wr_btn = st.button("📈 Predecir Win Rate (composiciones completas)")

if predict_wr_btn and len(blue_picks) > 0 and len(red_picks) > 0:
    with st.spinner("Calculando win rate..."):
        try:
            response = httpx.post(
                f"{API_BASE_URL}/predict/lol/winrate",
                json={"blue_picks": blue_picks, "red_picks": red_picks},
                timeout=30,
            )
            if response.status_code == 200:
                data = response.json()
                col1, col2 = st.columns(2)
                with col1:
                    st.metric(
                        "🔵 Blue Win",
                        f"{data['blue_win_probability']:.1%}",
                    )
                with col2:
                    st.metric(
                        "🔴 Red Win",
                        f"{data['red_win_probability']:.1%}",
                    )
        except httpx.ConnectError:
            st.error("No se pudo conectar al backend.")
        except Exception as e:
            st.error(f"Error: {e}")
elif predict_wr_btn:
    st.warning("Selecciona al menos un campeon en cada equipo.")
