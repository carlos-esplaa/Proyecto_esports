"""
Reusable component for displaying prediction results in Streamlit.
"""
import streamlit as st


def render_win_probability(win_prob: float, label: str = "Tu Equipo"):
    col1, col2 = st.columns(2)
    with col1:
        st.metric(f"Victoria {label}", f"{win_prob:.1%}")
    with col2:
        st.progress(win_prob)


def render_champion_recommendations(recommendations: list[dict]):
    if not recommendations:
        st.warning("No hay recomendaciones disponibles.")
        return

    st.markdown("#### Recomendaciones")
    cols = st.columns(min(len(recommendations), 5))
    for i, rec in enumerate(recommendations[:5]):
        with cols[i]:
            name = rec.get("champion") or rec.get("agent", "?")
            confidence = rec.get("confidence", 0)
            st.markdown(f"**{name}**")
            st.progress(confidence)
            st.caption(f"{confidence:.1%}")

            if rec.get("expected_win_rate"):
                st.caption(f"WR: {rec['expected_win_rate']:.1%}")


def render_build_recommendation(build: dict | None):
    if not build:
        return

    st.markdown("#### Build Recomendada")

    items = build.get("items", [])
    if items:
        st.write(f"**Items:** {' → '.join(str(i) for i in items)}")

    runes = build.get("runes", {})
    if runes:
        for category, rune_list in runes.items():
            if isinstance(rune_list, list):
                st.write(f"**{category}:** {', '.join(str(r) for r in rune_list)}")

    wr = build.get("win_rate")
    if wr is not None:
        st.write(f"**Win Rate:** {wr:.1%}")
