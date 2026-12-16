"""Daily nutrition dashboard."""

from typing import Any

import streamlit as st

from frontend.components.charts import render_intake_chart
from frontend.components.nutritions_summary import render_nutrition_summary
from frontend.database import get_daily_totals, get_meal_entries
from frontend.meal_labels import meal_label
from frontend.nutrition import get_daily_targets, local_today


def render(user: dict[str, Any], profile: dict[str, Any]) -> None:
    st.title("Ringkasan harian")
    st.caption(f"Halo, {user['display_name']}. Pantau asupan dan target nutrisi harianmu.")
    st.caption("Target nutrisi adalah perkiraan umum, bukan diagnosis atau nasihat medis.")

    selected_date = st.date_input("Tanggal", value=local_today(), max_value=local_today())
    totals = get_daily_totals(user["user_id"], selected_date)
    targets = get_daily_targets(profile)

    render_nutrition_summary(totals, targets)
    st.subheader("Asupan dibanding target")
    render_intake_chart(totals, targets)

    entries = get_meal_entries(user["user_id"], selected_date)
    st.subheader(f"Makanan tercatat ({len(entries)})")
    if not entries:
        st.info("Belum ada makanan yang dicatat untuk tanggal ini.")
        return

    st.dataframe(
        [
            {
                "Waktu makan": meal_label(entry["meal_type"]),
                "Makanan": entry["food_name"],
                "Porsi (g)": float(entry["portion_grams"]),
                "Energi (kcal)": float(entry["energy_kcal"]),
            }
            for entry in entries
        ],
        use_container_width=True,
        hide_index=True,
    )