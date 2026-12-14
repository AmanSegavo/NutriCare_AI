"""Reusable food search result display."""

from typing import Any

import streamlit as st


def render_food_card(food: dict[str, Any]) -> None:
    energy = food.get("energy_kcal")
    energy_label = "Data tidak tersedia" if energy is None else f"{float(energy):,.0f} kcal"
    basis = food.get("basis_amount_g")
    if basis is None or float(basis) <= 0:
        basis_label = "basis data tidak valid"
    else:
        basis_label = f"per {float(basis):g} g"
    with st.container(border=True):
        st.markdown(f"**{food['food_name']}**")
        st.caption(f"{energy_label} {basis_label}")