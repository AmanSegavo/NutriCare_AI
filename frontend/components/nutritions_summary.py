"""Daily nutrition target summary components."""

import streamlit as st

from backend.app.services.portion_estimation.estimator import NUTRIENT_COLUMNS


DISPLAY_NAMES = {
    "energy_kcal": ("Energi", "kcal"),
    "total_protein_g": ("Protein", "g"),
    "fat_g": ("Lemak", "g"),
    "carbohydrate_g": ("Karbohidrat", "g"),
    "fiber_g": ("Serat", "g"),
}


def render_nutrition_summary(
    totals: dict[str, float],
    targets: dict[str, float],
) -> None:
    columns = st.columns(len(NUTRIENT_COLUMNS))
    for column, nutrient in zip(columns, NUTRIENT_COLUMNS):
        label, unit = DISPLAY_NAMES[nutrient]
        consumed = float(totals.get(nutrient, 0) or 0)
        target = float(targets.get(nutrient, 0) or 0)
        column.metric(
            label,
            f"{consumed:,.0f} {unit}",
            help=f"Target perkiraan: {target:,.0f} {unit}",
        )
        if target > 0:
            column.progress(min(consumed / target, 1.0))