"""Single-page food logging flow with optional image category suggestions."""

from typing import Any

import streamlit as st

from frontend.components.nutritions_summary import render_nutrition_summary
from frontend.database import (
    add_meal_entry,
    delete_meal_entry,
    get_food_categories,
    get_daily_totals,
    get_meal_entries,
    search_foods,
    search_foods_by_category,
)
from frontend.cloudflare_ai import (
    CloudflareAIError,
    correct_food_search_query,
    identify_food_image,
    is_cloudflare_configured,
)
from frontend.food_images import FoodImageSearchError, search_openverse_food_image
from frontend.meal_labels import MEAL_LABELS, meal_label
from frontend.nutrition import get_daily_targets, local_today
from frontend.pages.nutrition_consultation import (
    answer_question_with_ai,
    food_image_for_question,
    render_chat_messages,
)
from frontend.vision import predict_food_categories


MEAL_TYPES = {label: meal_type for meal_type, label in MEAL_LABELS.items()}
CATEGORY_RESULT_LIMIT = 200


def _food_label(food: dict[str, Any]) -> str:
    energy = food.get("energy_kcal")
    energy_label = (
        "nutrisi tidak lengkap"
        if energy is None
        else f"{float(energy):.0f} kcal/100 g"
    )
    return f"{food['food_name']} · {energy_label}"


def _find_main_dish_matches(main_food: str) -> tuple[str, list[dict[str, Any]]]:
    """Search TKPI for the full dish name, then for shorter leading phrases.

    "nasi goreng telur" is not in TKPI, but "nasi goreng" is. Shortening stops
    at two words so a single generic word never replaces the dish.
    """
    words = main_food.split()
    for size in range(len(words), 1, -1):
        phrase = " ".join(words[:size])
        foods = search_foods(phrase, limit=10)
        if foods:
            foods.sort(
                key=lambda food: (
                    str(food.get("food_name", "")).casefold() != phrase.casefold(),
                    str(food.get("food_name", "")).casefold(),
                )
            )
            return phrase, foods
    foods = search_foods(main_food, limit=10)
    foods.sort(
        key=lambda food: (
            str(food.get("food_name", "")).casefold() != main_food.casefold(),
            str(food.get("food_name", "")).casefold(),
        )
    )
    return main_food, foods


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


def _render_identified_food(
    user: dict[str, Any], identification: dict[str, Any]
) -> None:
    """Show the identified main dish and search TKPI by its name."""
    if not identification.get("is_food"):
        st.info("Gambar ini tidak teridentifikasi sebagai makanan. Coba foto lain.")
        return

    main_food = identification.get("main_food")
    if not main_food:
        st.warning(
            "Makanan terlihat, tetapi nama hidangan belum dapat dipastikan. "
            "Silakan cari nama makanan melalui tab Cari / input manual."
        )
        return

    st.markdown(f"**Hidangan utama teridentifikasi:** {main_food}")

    components = identification.get("components", [])
    if components:
        st.caption("Komponen yang terlihat: " + ", ".join(components))

    other_foods = identification.get("other_foods", [])
    if other_foods:
        st.caption("Hidangan lain yang terlihat: " + ", ".join(other_foods))

    category_candidates = identification.get("category_candidates", [])
    if category_candidates:
        st.caption("Kategori pendukung: " + ", ".join(category_candidates))

    # Cari berdasarkan nama hidangan, bukan salah satu bahan atau kategorinya.
    matched_name, foods = _find_main_dish_matches(main_food)

    if not foods:
        st.warning(
            f'"{main_food}" belum ditemukan di database TKPI. '
            "AI tidak akan mengganti hidangan utama dengan salah satu komponennya."
        )
        st.info("Coba cari nama hidangan secara manual di tab Cari / input manual.")
        return

    if matched_name.casefold() != main_food.casefold():
        st.caption(
            f'"{main_food}" tidak ada persis di database. '
            f'Menampilkan hasil untuk "{matched_name}".'
        )
    selected_food = st.selectbox(
        "Konfirmasi makanan dari database",
        foods,
        format_func=_food_label,
        key="food_photo_main_dish_result",
    )
    _render_log_form(user, selected_food, "photo_main_dish")


def _render_local_category_predictions(
    user: dict[str, Any],
    predictions: list[dict[str, Any]] | None,
) -> None:
    """Fallback for the local CNN, which currently predicts categories only."""
    if predictions is None:
        st.info(
            "Model gambar belum dikonfigurasi. Kamu tetap bisa mencari makanan "
            "secara manual di tab Cari / input manual."
        )
        return
    if not predictions:
        st.info(
            "Model lokal belum menemukan kandidat kategori. "
            "Coba foto lain atau cari makanan secara manual."
        )
        return

    st.caption(
        "Model lokal saat ini hanya menyarankan kategori, belum mengenali nama "
        "hidangan secara langsung. Pastikan pilihan makanan sebelum mencatat."
    )

    scores = {str(item["label"]): item["score"] for item in predictions}
    categories = list(scores)

    def _category_label(category: str) -> str:
        score = scores[category]
        return category if score is None else f"{category} ({float(score):.0%})"

    selected_category = st.radio(
        "Kategori yang paling sesuai dengan foto",
        categories,
        format_func=_category_label,
        horizontal=True,
        key="food_local_category_choice",
    )
    keyword = st.text_input(
        f"Cari makanan di kategori {selected_category}",
        placeholder="Contoh: nasi goreng",
        max_chars=120,
        key="food_local_category_query",
    )
    foods = search_foods_by_category(
        selected_category,
        limit=CATEGORY_RESULT_LIMIT + 1,
        query=keyword,
    )
    truncated = len(foods) > CATEGORY_RESULT_LIMIT
    foods = foods[:CATEGORY_RESULT_LIMIT]
    if not foods:
        if keyword.strip():
            st.warning(
                f'"{keyword.strip()}" tidak ditemukan di kategori {selected_category}. '
                "Coba kata kunci lain atau cari di tab Cari / input manual."
            )
        else:
            st.warning(
                "Belum ada makanan di database untuk kategori ini. "
                "Cari nama makanan di tab Cari / input manual."
            )
        return
    if truncated:
        st.caption(
            f"Menampilkan {CATEGORY_RESULT_LIMIT} makanan pertama. "
            "Ketik nama makanan di kolom cari untuk mempersempit."
        )

    selected_food = st.selectbox(
        "Pilih makanan yang benar",
        foods,
        format_func=_food_label,
        index=None,
        placeholder="Pilih makanan dari hasil",
        key="food_local_category_result",
    )
    if selected_food is None:
        return
    _render_log_form(user, selected_food, "photo_local_category")


def _render_photo_flow(user: dict[str, Any]) -> None:
    st.subheader("Kenali makanan dari foto")
    if is_cloudflare_configured():
        st.caption(
            "Foto dikirim ke Cloudflare Workers AI untuk mengenali hidangan utama "
            "dan komponennya. Foto tidak disimpan oleh aplikasi. Periksa hasil "
            "identifikasi sebelum mencatat makanan."
        )
    else:
        st.caption(
            "Foto diproses oleh model lokal jika tersedia. Model lokal saat ini "
            "hanya memberikan saran kategori. Foto tidak disimpan oleh aplikasi."
        )

    uploaded_image = _select_photo_input()
    if not uploaded_image:
        return
    if uploaded_image.size > 10 * 1024 * 1024:
        st.error("Ukuran foto maksimal 10 MB.")
        return

    image_bytes = uploaded_image.getvalue()
    st.image(image_bytes, caption="Foto yang dipilih", use_container_width=True)

    try:
        categories = get_food_categories()
        if is_cloudflare_configured():
            identification = identify_food_image(
                image_bytes,
                uploaded_image.type,
                categories,
            )
            _render_identified_food(user, identification)
        else:
            predictions = predict_food_categories(
                image_bytes,
                uploaded_image.type,
                categories,
            )
            _render_local_category_predictions(user, predictions)
    except (
        CloudflareAIError,
        FileNotFoundError,
        ImportError,
        OSError,
        RuntimeError,
        ValueError,
    ) as error:
        st.error(f"Pengenalan gambar tidak dapat digunakan: {error}")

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


def _render_today_entries(
    user: dict[str, Any],
    entries: list[dict[str, Any]],
) -> None:
    """List today's meals grouped by meal time, with a delete button per entry."""
    if not entries:
        st.caption(
            "Belum ada makanan yang dicatat hari ini. "
            "Mulai dari foto atau pencarian di bawah."
        )
        return

    by_meal: dict[str, list[dict[str, Any]]] = {}
    for entry in entries:
        by_meal.setdefault(entry["meal_type"], []).append(entry)
    ordered = [*MEAL_LABELS, *(key for key in by_meal if key not in MEAL_LABELS)]

    for meal_type in ordered:
        group = by_meal.get(meal_type)
        if not group:
            continue
        subtotal = sum(float(entry["energy_kcal"]) for entry in group)
        st.markdown(f"**{meal_label(meal_type)}** · {subtotal:,.0f} kcal")
        for entry in group:
            item, action = st.columns([6, 1], vertical_alignment="center")
            item.write(
                f"{entry['food_name']} · {float(entry['portion_grams']):g} g · "
                f"{float(entry['energy_kcal']):,.0f} kcal"
            )
            if action.button("Hapus", key=f"home-delete-meal-{entry['entry_id']}"):
                if delete_meal_entry(user["user_id"], entry["entry_id"]):
                    st.rerun()
                st.error("Catatan tidak ditemukan atau sudah dihapus.")


def render(user: dict[str, Any], profile: dict[str, Any]) -> None:
    today = local_today()
    totals = get_daily_totals(user["user_id"], today)
    targets = get_daily_targets(profile)

    st.title("NutriCare")
    st.caption("Catat makanan dan pantau asupan harianmu dalam satu tempat.")
    render_nutrition_summary(totals, targets)

    with st.container(border=True):
        st.subheader("Konsumsi hari ini")
        _render_today_entries(user, get_meal_entries(user["user_id"], today))

    photo_tab, search_tab, assistant_tab = st.tabs(
        ["📷 Foto makanan", "🔎 Cari / input manual", "💬 Tanya asisten"]
    )
    with photo_tab:
        _render_photo_flow(user)
    with search_tab:
        _render_manual_flow(user)
    with assistant_tab:
        _render_assistant(user, totals, targets)
