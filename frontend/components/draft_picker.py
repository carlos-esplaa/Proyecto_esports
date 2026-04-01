"""
Reusable Streamlit draft picker component.
Can be used in both LoL and Valorant pages for character selection.
"""
import streamlit as st


def render_draft_picker(
    available_options: list[str],
    n_slots: int,
    team_label: str,
    key_prefix: str,
    color: str = "blue",
) -> list[str]:
    """
    Renders a draft picker with n_slots selectboxes.
    Returns the list of selected options (non-empty).
    """
    emoji = "🔵" if color == "blue" else "🔴" if color == "red" else "⛔"
    st.markdown(f"### {emoji} {team_label}")

    selected = []
    for i in range(n_slots):
        already_selected = set(selected)
        remaining = [o for o in available_options if o not in already_selected]

        choice = st.selectbox(
            f"Slot {i+1}",
            options=["-- Seleccionar --"] + remaining,
            key=f"{key_prefix}_{i}",
        )
        if choice != "-- Seleccionar --":
            selected.append(choice)

    return selected


def render_ban_picker(
    available_options: list[str],
    n_bans: int,
    key_prefix: str = "ban",
) -> list[str]:
    st.markdown("### ⛔ Bans")
    bans = []
    for i in range(n_bans):
        already_banned = set(bans)
        remaining = [o for o in available_options if o not in already_banned]

        ban = st.selectbox(
            f"Ban {i+1}",
            options=["-- Seleccionar --"] + remaining,
            key=f"{key_prefix}_{i}",
        )
        if ban != "-- Seleccionar --":
            bans.append(ban)

    return bans
