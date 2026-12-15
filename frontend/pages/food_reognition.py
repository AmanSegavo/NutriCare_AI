"""Single-page food logging flow with optional image category suggestions."""

from typing import Any

import streamlit as st

from frontend.components.nutritions_summary import render_nutrition_summary
from frontend.database import (
    add_meal_entry,
    get_food_categories,
    get_daily_totals,
    get_meal_entries,
    search_foods,
    search_foods_by_category,
)
from frontend.cloudflare_ai import (
    CloudflareAIError,
    correct_food_search_query,
    is_cloudflare_configured,
)
from frontend.food_images import FoodImageSearchError, search_openverse_food_image
from frontend.nutrition import get_daily_targets, local_today
from frontend.pages.nutrition_consultation import (
    answer_question_with_ai,
    food_image_for_question,
    render_chat_messages,
)
from frontend.vision import predict_food_categories


MEAL_TYPES = {
    "Sarapan": "breakfast",
    "Makan siang": "lunch",
    "Makan malam": "dinner",
    "Camilan": "snack",
}


def _food_label(food: dict[str, Any]) -> str:
    energy = food.get("energy_kcal")
    energy_label = (
        "nutrisi tidak lengkap"
        if energy is None
        else f"{float(energy):.0f} kcal/100 g"
    )
    return f"{food['food_name']} · {energy_label}"


def _render_log_form(user: dict[str, Any], food: dict[str, Any], key: str) -> None:
    st.markdown(f"#### Catat: {food['food_name']}")
    with st.form(f"meal_entry_{key}"):
        first, second = st.columns(2)
        meal_label = first.selectbox(
            "Waktu makan",
            list(MEAL_TYPES),
            key=f"{key}_meal",
        )
        portion_grams = second.number_input(
            "Porsi (gram)",
            min_value=1.0,
            max_value=5000.0,
            value=100.0,
            step=10.0,
            key=f"{key}_portion",
        )
        submitted = st.form_submit_button("Catat makanan", type="primary")

    if not submitted:
        return

    try:
        add_meal_entry(
            user["user_id"],
            local_today(),
            MEAL_TYPES[meal_label],
            food,
            float(portion_grams),
        )
    except ValueError as error:
        st.error(str(error))
        return
    st.success("Makanan tercatat.")
    st.rerun()


def _select_photo_input() -> Any:
    source = st.radio(
        "Sumber foto",
        ["Ambil foto dengan kamera", "Unggah dari perangkat"],
        horizontal=True,
        key="food_photo_source",
    )
    if source == "Ambil foto dengan kamera":
        return st.camera_input("Ambil foto makanan", key="food_camera_input")
    return st.file_uploader(
        "Unggah foto makanan",
        type=["jpg", "jpeg", "png", "webp"],
        key="food_image_upload",
    )


def _render_photo_flow(user: dict[str, Any]) -> None:
    st.subheader("Kenali kategori dari foto")
    if is_cloudflare_configured():
        st.caption(
            "Foto dikirim ke Cloudflare Workers AI untuk dianalisis; aplikasi tidak "
            "menyimpannya. "
            "Prediksi hanya saran—pastikan makanan benar sebelum mencatat."
        )
    else:
        st.caption(
            "Foto diproses oleh model pada server aplikasi dan tidak disimpan. "
            "CNN tidak memiliki kategori 'bukan makanan'; gambar nonmakanan tetap "
            "bisa mendapat kandidat. Prediksi hanya saran—pastikan makanan benar "
            "sebelum mencatat."
        )
    uploaded_image = _select_photo_input()
    if not uploaded_image:
        return
    if uploaded_image.size > 10 * 1024 * 1024:
        st.error("Ukuran foto maksimal 10 MB.")
        return

    image_bytes = uploaded_image.getvalue()
    try:
        predictions = predict_food_categories(
            image_bytes,
            uploaded_image.type,
            get_food_categories(),
        )
    except (FileNotFoundError, ImportError, OSError, RuntimeError, ValueError) as error:
        st.error(f"Model gambar tidak dapat digunakan: {error}")
        return
    st.image(image_bytes, caption="Foto yang dipilih", use_container_width=True)

    if predictions is None:
        st.info(
            "Model belum dikonfigurasi. Tetap bisa mencari makanan secara manual "
            "di tab Cari / input manual."
        )
        return
    if not predictions:
        st.info(
            "Tidak ada kategori makanan yang dapat dikenali dari gambar ini. "
            "Coba foto lain atau cari makanan secara manual."
        )
        return

    if any(item["score"] is None for item in predictions):
        st.write("Kategori yang disarankan AI (urut dari yang paling sesuai):")
        st.dataframe(
            [{"Kategori": item["label"]} for item in predictions],
            hide_index=True,
            use_container_width=True,
        )
    else:
        st.write("Kandidat kategori (skor model, bukan probabilitas terkalibrasi):")
        rows = []
        for item in predictions:
            row = {"Kategori": item["label"]}
            score = item["score"]
            if score is not None:
                row["Skor"] = f"{float(score):.1%}"
            rows.append(row)
        st.dataframe(rows, hide_index=True, use_container_width=True)
    categories = [str(item["label"]) for item in predictions]
    selected_category = st.selectbox(
        "Pilih kategori yang paling sesuai",
        categories,
        key="food_category_choice",
    )
    foods = search_foods_by_category(selected_category)
    if not foods:
        st.warning(
            "Tidak ada makanan di database untuk kategori ini. "
            "Cari nama makanan secara manual."
        )
        return

    selected_food = st.selectbox(
        "Pilih makanan yang benar dari database",
        foods,
        format_func=_food_label,
        key="food_category_result",
    )
    _render_log_form(user, selected_food, "photo")


def _render_manual_flow(user: dict[str, Any]) -> None:
    results_key = f"manual_food_results_{user['user_id']}"
    correction_key = f"manual_food_correction_{user['user_id']}"
    correction_food_key = f"manual_food_correction_food_{user['user_id']}"
    st.subheader("Cari atau masukkan makanan")
    with st.form("food_search_form"):
        query = st.text_input(
            "Nama makanan",
            placeholder="Contoh: nasi goreng",
            max_chars=120,
        )
        searched = st.form_submit_button("Cari makanan")
    if searched and not query.strip():
        st.warning("Masukkan nama makanan untuk memulai pencarian.")
        st.session_state.pop(results_key, None)
        st.session_state.pop(correction_key, None)
        st.session_state.pop(correction_food_key, None)
    elif searched:
        results = search_foods(query, limit=10)
        st.session_state.pop(correction_key, None)
        st.session_state.pop(correction_food_key, None)
        if not results and is_cloudflare_configured():
            try:
                corrected_query = correct_food_search_query(query)
            except CloudflareAIError as error:
                st.warning(f"Koreksi ejaan AI tidak tersedia: {error}")
            else:
                if corrected_query:
                    corrected_results = search_foods(corrected_query, limit=10)
                    if corrected_results:
                        results = corrected_results
                        st.session_state[correction_key] = corrected_query
                        st.session_state[correction_food_key] = corrected_results[0][
                            "food_code"
                        ]
        st.session_state[results_key] = results

    results = st.session_state.get(results_key, [])
    if not results:
        if searched:
            st.info("Tidak ada hasil. Coba kata kunci lain.")
        return

    correction = st.session_state.get(correction_key)
    if correction:
        st.info(f'Maksud Anda **"{correction}"**? Berikut hasil yang cocok.')

    selected_food = st.selectbox(
        "Pilih makanan",
        results,
        format_func=_food_label,
        key="manual_food_result",
    )
    image_query = (
        correction
        if correction
        and selected_food["food_code"]
        == st.session_state.get(correction_food_key)
        else selected_food["food_name"]
    )
    try:
        image = search_openverse_food_image(image_query)
    except FoodImageSearchError as error:
        st.warning(f"Gambar makanan tidak tersedia saat ini: {error}")
    else:
        if image:
            st.image(
                image["image_url"],
                caption=selected_food["food_name"],
                use_container_width=True,
            )
            st.caption(image["attribution"])
            st.markdown(
                f"[Lihat sumber]({image['source_url']}) · "
                f"[Lisensi {image['license']}]({image['license_url']})"
            )
        else:
            st.caption(
                "Belum ditemukan gambar berlisensi untuk makanan ini."
            )
    _render_log_form(user, selected_food, "manual")


def _render_assistant(
    user: dict[str, Any],
    totals: dict[str, float],
    targets: dict[str, float],
) -> None:
    st.subheader("Asisten nutrisi")
    if is_cloudflare_configured():
        st.info(
            "Asisten menggunakan Cloudflare Workers AI dan ringkasan asupan hari ini. "
            "Jika pertanyaan menyebut makanan, namanya juga digunakan untuk "
            "mencari gambar berlisensi di Openverse. "
            "Jawaban bersifat informasi umum, bukan diagnosis medis."
        )
    else:
        st.info(
            "Asisten berbasis aturan sederhana. Konfigurasikan token Cloudflare "
            "Workers AI untuk mengaktifkan jawaban AI."
        )
    messages = st.session_state.setdefault(
        f"home_assistant_messages_{user['user_id']}", []
    )
    render_chat_messages(messages)

    question = st.chat_input(
        "Tanyakan tentang asupan hari ini",
        key="home_assistant_input",
        max_chars=2000,
    )
    if question:
        try:
            response = answer_question_with_ai(question, totals, targets)
        except CloudflareAIError as error:
            st.error(f"Asisten AI tidak dapat menjawab: {error}")
            return
        image, image_notice = food_image_for_question(question)
        assistant_message = {"role": "assistant", "content": response}
        if image:
            assistant_message["food_image"] = image
        if image_notice:
            assistant_message["food_image_notice"] = image_notice
        messages.extend(
            [
                {"role": "user", "content": question},
                assistant_message,
            ]
        )
        st.rerun()


def render(user: dict[str, Any], profile: dict[str, Any]) -> None:
    today = local_today()
    totals = get_daily_totals(user["user_id"], today)
    targets = get_daily_targets(profile)

    st.title("NutriCare")
    st.caption("Catat makanan dan pantau asupan harianmu dalam satu tempat.")
    render_nutrition_summary(totals, targets)

    with st.container(border=True):
        st.subheader("Konsumsi hari ini")
        entries = get_meal_entries(user["user_id"], today)
        if entries:
            for entry in entries:
                st.write(
                    f"**{entry['food_name']}** · "
                    f"{entry['meal_type'].replace('_', ' ').title()} · "
                    f"{float(entry['portion_grams']):g} g · "
                    f"{float(entry['energy_kcal']):,.0f} kcal"
                )
        else:
            st.caption("Belum ada makanan yang dicatat hari ini.")

    photo_tab, search_tab, assistant_tab = st.tabs(
        ["📷 Foto makanan", "🔎 Cari / input manual", "💬 Tanya asisten"]
    )
    with photo_tab:
        _render_photo_flow(user)
    with search_tab:
        _render_manual_flow(user)
    with assistant_tab:
        _render_assistant(user, totals, targets)
