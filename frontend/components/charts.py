"""Nutrition intake visualizations."""

import pandas as pd
import streamlit as st


def render_intake_chart(
    totals: dict[str, float],
    targets: dict[str, float],
) -> None:
    labels = {
        "energy_kcal": "Energi (kcal)",
        "total_protein_g": "Protein (g)",
        "fat_g": "Lemak (g)",
        "carbohydrate_g": "Karbohidrat (g)",
        "fiber_g": "Serat (g)",
    }
    completion = {}
    for key, label in labels.items():
        target = float(targets.get(key, 0) or 0)
        consumed = float(totals.get(key, 0) or 0)
        completion[label] = consumed / target * 100 if target > 0 else 0

    chart_data = pd.DataFrame.from_dict(
        completion,
        orient="index",
        columns=["Target terpenuhi (%)"],
    )
    st.bar_chart(chart_data, height=300)