"""NutriCare Streamlit application entry point."""

from typing import Any

import psycopg
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from frontend.database import (
    get_user_profile,
    initialize_database,
    upsert_google_user,
)
from frontend.pages import (
    dashboard,
    food_reognition,
    nutrition_consultation,
    nutrition_tracking,
    user_profile,
)
from frontend.nutrition import get_daily_targets


st.set_page_config(
    page_title="NutriCare",
    page_icon="🥗",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource(show_spinner=False)
def _initialize_database() -> None:
    initialize_database()


def _google_login_is_configured() -> bool:
    try:
        auth = st.secrets["auth"]
    except (StreamlitSecretNotFoundError, KeyError):
        return False

    required_values = (
        "redirect_uri",
        "cookie_secret",
        "client_id",
        "client_secret",
        "server_metadata_url",
    )
    return all(
        auth.get(key) and not str(auth.get(key)).startswith("YOUR_")
        for key in required_values
    )


def _render_login() -> None:
    st.title("🥗 NutriCare")
    st.subheader("Pantau pola makan dan nutrisi harianmu")
    st.write(
        "Cari makanan dari database, catat porsi, dan lihat ringkasan asupan "
        "berdasarkan profilmu."
    )
    st.caption("Daftar dan masuk menggunakan akun Google. Tidak ada password aplikasi.")

    if _google_login_is_configured():
        st.button(
            "Daftar / masuk dengan Google",
            type="primary",
            on_click=st.login,
        )
    else:
        st.warning(
            "Google sign-in belum dikonfigurasi. Siapkan kredensial OIDC di "
            "`.streamlit/secrets.toml` menggunakan contoh `.streamlit/secrets.toml.example`."
        )
    st.caption(
        "Akun baru akan diminta melengkapi profil sebelum dapat membuka dashboard."
    )


def _get_authenticated_user() -> dict[str, Any] | None:
    google_sub = st.user.get("sub")
    email = st.user.get("email")
    if not google_sub or not email or not st.user.get("email_verified"):
        st.error(
            "Google tidak mengembalikan identitas akun terverifikasi yang diperlukan. "
            "Coba masuk lagi dengan akun Google yang valid."
        )
        return None

    display_name = st.user.get("name") or st.user.get("given_name") or email
    try:
        _initialize_database()
        return upsert_google_user(str(google_sub), str(email), str(display_name))
    except RuntimeError as error:
        st.error(str(error))
    except OSError:
        st.error("File migrasi database tidak ditemukan. Periksa instalasi aplikasi.")
    except psycopg.Error:
        st.error(
            "Tidak dapat menyimpan akun ke PostgreSQL. Periksa status database "
            "dan konfigurasi DATABASE_URL."
        )
    return None


if not getattr(st.user, "is_logged_in", False):
    _render_login()
    st.stop()

authenticated_user = _get_authenticated_user()
if authenticated_user is None:
    st.stop()

try:
    profile = get_user_profile(authenticated_user["user_id"])
except psycopg.Error:
    st.error("Tidak dapat memuat profil dari PostgreSQL. Periksa koneksi database.")
    st.stop()

if profile is None:
    user_profile.render(authenticated_user, None, onboarding=True)
    st.stop()

targets = get_daily_targets(profile)
st.session_state["daily_targets"] = targets

st.sidebar.title("🥗 NutriCare")
st.sidebar.caption(authenticated_user["email"])
page_name = st.sidebar.radio(
    "Menu",
    [
        "Ringkasan harian",
        "Cari & catat makanan",
        "Riwayat asupan",
        "Asisten sederhana",
        "Profil",
    ],
)
st.sidebar.divider()
st.sidebar.button("Keluar", on_click=st.logout)

try:
    if page_name == "Ringkasan harian":
        dashboard.render(authenticated_user, profile)
    elif page_name == "Cari & catat makanan":
        food_reognition.render(authenticated_user, profile)
    elif page_name == "Riwayat asupan":
        nutrition_tracking.render(authenticated_user, profile)
    elif page_name == "Asisten sederhana":
        nutrition_consultation.render(authenticated_user, profile)
    else:
        user_profile.render(authenticated_user, profile)
except psycopg.Error:
    st.error(
        "Operasi database gagal. Periksa layanan PostgreSQL dan coba lagi."
    )