"""Rule-based nutrition help while no language model is connected."""

from typing import Any

import streamlit as st

from frontend.database import get_daily_totals
from frontend.cloudflare_ai import (
    CloudflareAIError,
    generate_nutrition_answer,
    is_cloudflare_configured,
)
from frontend.nutrition import get_daily_targets, local_today


def answer_question(
    question: str,
    totals: dict[str, float],
    targets: dict[str, float],
) -> str:
    text = question.casefold()
    if any(word in text for word in ("kalori", "energi", "kcal")):
        key, label, unit = "energy_kcal", "energi", "kcal"
    elif any(word in text for word in ("protein", "lemak", "karbo", "serat")):
        if "protein" in text:
            key, label, unit = "total_protein_g", "protein", "g"
        elif "lemak" in text:
            key, label, unit = "fat_g", "lemak", "g"
        elif "serat" in text:
            key, label, unit = "fiber_g", "serat", "g"
        else:
            key, label, unit = "carbohydrate_g", "karbohidrat", "g"
    else:
        return (
            "Saya masih menggunakan panduan sederhana, belum model AI/NLP. "
            "Coba tanyakan tentang kalori, protein, karbohidrat, lemak, atau serat hari ini."
        )

    consumed = float(totals.get(key, 0) or 0)
    target = float(targets.get(key, 0) or 0)
    remaining = max(target - consumed, 0)
    if consumed >= target:
        return (
            f"Asupan {label} tercatat {consumed:,.1f} {unit}, "
            f"melewati target perkiraan {target:,.1f} {unit}. "
            "Target ini hanya panduan umum, bukan diagnosis atau saran medis."
        )
    return (
        f"Asupan {label} tercatat {consumed:,.1f} {unit} dari target perkiraan "
        f"{target:,.1f} {unit}; tersisa sekitar {remaining:,.1f} {unit}. "
        "Angka ini mengikuti makanan yang sudah kamu catat."
    )


def answer_question_with_ai(
    question: str,
    totals: dict[str, float],
    targets: dict[str, float],
) -> str:
    if not is_cloudflare_configured():
        return answer_question(question, totals, targets)
    return generate_nutrition_answer(question, totals, targets)


def render(user: dict[str, Any], profile: dict[str, Any]) -> None:
    st.title("Asisten nutrisi")
    if is_cloudflare_configured():
        st.info(
            "Cloudflare Workers AI menjawab berdasarkan pertanyaan dan ringkasan "
            "asupan hari ini. "
            "Jawaban bersifat informasi umum, bukan diagnosis medis."
        )
    else:
        st.info(
            "Cloudflare Workers AI belum dikonfigurasi. Asisten menggunakan "
            "panduan sederhana berbasis aturan."
        )
    totals = get_daily_totals(user["user_id"], local_today())
    targets = get_daily_targets(profile)
    messages = st.session_state.setdefault(
        f"consultation_messages_{user['user_id']}", []
    )
    for message in messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])

    question = st.chat_input("Tanyakan tentang asupan hari ini")
    if question:
        try:
            response = answer_question_with_ai(question, totals, targets)
        except CloudflareAIError as error:
            st.error(f"Asisten AI tidak dapat menjawab: {error}")
            return
        messages.extend(
            [
                {"role": "user", "content": question},
                {"role": "assistant", "content": response},
            ]
        )
        st.rerun()