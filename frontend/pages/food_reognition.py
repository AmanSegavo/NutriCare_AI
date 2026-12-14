"""Simple food-name search and manual meal logging."""

from typing import Any

import streamlit as st

from backend.app.services.portion_estimation.estimator import (
    NUTRIENT_COLUMNS,
    calculate_item_nutrition,
)
from frontend.components.food_card import render_food_card
from frontend.database import add_meal_entry, search_foods
from frontend.nutrition import local_today


MEAL_OPTIONS = {
    "Sarapan": "breakfast",
    "Camilan pagi": "morning_snack",
    "Makan siang": "lunch",
    "Camilan sore": "afternoon_snack",
    "Makan malam": "dinner",
}


def _food_label(food: dict[str, Any]) -> str:
    energy = food.get("energy_kcal")
    energy_text = "energi tidak tersedia" if energy is None else f"{float(energy):.0f} kcal"
    return f"{food['food_name']} · {energy_text} · {food['food_code']}"


def render(user: dict[str, Any], profile: dict[str, Any]) -> None:
    del profile
    st.title("Cari dan catat makanan")
    st.caption(
        "Pencarian saat ini memakai nama makanan sederhana dari database TKPI; "
        "belum menggunakan NLP atau model AI."
    )

    image = st.file_uploader(
        "Unggah foto makanan (opsional)",
        type=["jpg", "jpeg", "png"],
        help="Model pengenalan gambar belum terhubung. Foto hanya ditampilkan untuk referensi.",
    )
    if image is not None:
        st.image(image, caption="Foto referensi — belum dianalisis oleh AI.", use_container_width=True)

    with st.form("food_search_form"):
        query = st.text_input("Nama makanan", placeholder="Contoh: nasi, tempe, sayur")
        searched = st.form_submit_button("Cari", type="primary")
    if searched:
        st.session_state["food_search_results"] = search_foods(query) if query.strip() else []
        st.session_state["food_search_query"] = query.strip()

    results = st.session_state.get("food_search_results", [])
    if not results:
        if st.session_state.get("food_search_query"):
            st.info("Tidak ada hasil. Coba kata kunci yang lebih pendek.")
        else:
            st.info("Cari makanan berdasarkan namanya untuk mulai mencatat.")
        return

    st.caption(
        f"{len(results)} hasil untuk “{st.session_state['food_search_query']}”. "
        "Pencarian dibatasi hingga 50 hasil."
    )
    selected_label = st.selectbox("Pilih makanan", [_food_label(food) for food in results])
    selected_food = next(food for food in results if _food_label(food) == selected_label)
    render_food_card(selected_food)

    missing_nutrients = [
        column for column in NUTRIENT_COLUMNS if selected_food.get(column) is None
    ]
    if missing_nutrients:
        st.warning(
            "Data nutrisi makanan ini belum lengkap, jadi belum bisa dicatat: "
            + ", ".join(missing_nutrients)
        )
        return

    with st.form("meal_entry_form"):
        first, second = st.columns(2)
        portion_grams = first.number_input(
            "Porsi (gram)",
            min_value=1.0,
            max_value=5000.0,
            value=100.0,
            step=10.0,
        )
        meal_label = second.selectbox("Waktu makan", list(MEAL_OPTIONS))
        entry_date = st.date_input(
            "Tanggal konsumsi",
            value=local_today(),
            max_value=local_today(),
        )
        submitted = st.form_submit_button("Catat makanan", type="primary")

    try:
        preview = calculate_item_nutrition(selected_food, portion_grams)
    except (TypeError, ValueError) as error:
        st.error(f"Data makanan tidak dapat dihitung: {error}")
        return

    st.caption(
        f"Perkiraan untuk {portion_grams:g} g: "
        f"{preview['energy_kcal']:,.0f} kcal · "
        f"protein {preview['total_protein_g']:,.1f} g · "
        f"karbohidrat {preview['carbohydrate_g']:,.1f} g · "
        f"lemak {preview['fat_g']:,.1f} g"
    )
    if submitted:
        try:
            add_meal_entry(
                user["user_id"],
                entry_date,
                MEAL_OPTIONS[meal_label],
                selected_food,
                portion_grams,
            )
        except ValueError as error:
            st.error(str(error))
            return
        st.success(f"{selected_food['food_name']} berhasil dicatat.")
        st.rerun()