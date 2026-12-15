"""Profile setup and editing."""

from typing import Any

import streamlit as st

from backend.app.core.nutrition_engine import calculate_nutrition_plan
from frontend.database import save_user_profile


ACTIVITY_OPTIONS = {
    "Tidak aktif / jarang olahraga": "sedentary",
    "Ringan (1–3 hari per minggu)": "lightly_active",
    "Sedang (3–5 hari per minggu)": "moderately_active",
    "Tinggi (6–7 hari per minggu)": "very_active",
    "Sangat tinggi / pekerjaan fisik berat": "extra_active",
}
GENDER_OPTIONS = {"Perempuan": "female", "Laki-laki": "male"}


def render(
    user: dict[str, Any],
    profile: dict[str, Any] | None,
    onboarding: bool = False,
) -> None:
    if onboarding:
        st.title("Lengkapi profil untuk mulai")
        st.info(
            "Akun berhasil dibuat. Lengkapi data dasar agar target nutrisi harian "
            "dapat dihitung. Kamu bisa mengubahnya nanti."
        )
    else:
        st.title("Profil")
        st.caption(f"Username: @{user['username']}")

    profile = profile or {}
    gender_labels = list(GENDER_OPTIONS)
    activity_labels = list(ACTIVITY_OPTIONS)
    current_gender = next(
        (
            label
            for label, value in GENDER_OPTIONS.items()
            if value == profile.get("gender")
        ),
        gender_labels[0],
    )
    current_activity = next(
        (
            label
            for label, value in ACTIVITY_OPTIONS.items()
            if value == profile.get("activity_level")
        ),
        activity_labels[2],
    )

    with st.form("profile_form"):
        first, second = st.columns(2)
        age = first.number_input(
            "Usia (tahun)",
            min_value=19,
            max_value=79,
            value=int(profile.get("age", 25)),
        )
        gender_label = second.selectbox(
            "Jenis kelamin untuk perhitungan",
            gender_labels,
            index=gender_labels.index(current_gender),
        )
        height_m = first.number_input(
            "Tinggi badan (meter)",
            min_value=0.5,
            max_value=3.0,
            value=float(profile.get("height_m", 1.65)),
            step=0.01,
            format="%.2f",
        )
        weight_kg = second.number_input(
            "Berat badan (kg)",
            min_value=20.0,
            max_value=250.0,
            value=float(profile.get("weight_kg", 60.0)),
            step=0.5,
        )
        activity_label = st.selectbox(
            "Tingkat aktivitas",
            activity_labels,
            index=activity_labels.index(current_activity),
        )
        submitted = st.form_submit_button(
            "Simpan profil",
            type="primary",
            use_container_width=True,
        )

    if not submitted:
        return

    profile_data = {
        "age": int(age),
        "gender": GENDER_OPTIONS[gender_label],
        "height_m": float(height_m),
        "weight_kg": float(weight_kg),
        "activity_level": ACTIVITY_OPTIONS[activity_label],
    }
    try:
        calculate_nutrition_plan(**profile_data)
        save_user_profile(user["user_id"], profile_data)
    except ValueError as error:
        st.error(str(error))
        return

    st.session_state.pop("daily_targets", None)
    st.success("Profil berhasil disimpan.")
    if onboarding:
        st.rerun()