"""Daily and historical meal tracking."""

from typing import Any

import streamlit as st

from frontend.components.nutritions_summary import render_nutrition_summary
from frontend.database import (
    delete_meal_entry,
    get_daily_totals,
    get_meal_entries,
)
from frontend.meal_labels import meal_label
from frontend.nutrition import get_daily_targets, local_today


def render(user: dict[str, Any], profile: dict[str, Any]) -> None:
    st.title("Riwayat asupan")
    selected_date = st.date_input(
        "Pilih tanggal",
        value=local_today(),
        max_value=local_today(),
        key="tracking_date",
    )
    totals = get_daily_totals(user["user_id"], selected_date)
    targets = get_daily_targets(profile)
    render_nutrition_summary(totals, targets)

    entries = get_meal_entries(user["user_id"], selected_date)
    if not entries:
        st.info("Tidak ada catatan makanan pada tanggal ini.")
        return

    st.subheader("Daftar makanan")
    for entry in entries:
        label = (
            f"{meal_label(entry['meal_type'])} · "
            f"{entry['food_name']} · {float(entry['portion_grams']):g} g · "
            f"{float(entry['energy_kcal']):,.0f} kcal"
        )
        item, action = st.columns([5, 1])
        item.write(label)
        if action.button("Hapus", key=f"delete-meal-{entry['entry_id']}"):
            if delete_meal_entry(user["user_id"], entry["entry_id"]):
                st.success("Catatan makanan dihapus.")
                st.rerun()
            st.error("Catatan tidak ditemukan atau sudah dihapus.")