"""NutriCare Streamlit application entry point."""

import psycopg
import streamlit as st
from pathlib import Path

LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "logo.png"

from frontend.authentication import (
    hash_password,
    normalize_username,
    validate_password,
    verify_password,
)
from frontend.database import (
    create_user,
    get_user_by_id,
    get_user_by_username,
    get_user_profile,
    initialize_database,
)
from frontend.pages import food_reognition, nutrition_tracking, user_profile
from frontend.nutrition import get_daily_targets


st.set_page_config(
    page_title="NutriCare",
    page_icon=str(LOGO_PATH),
    layout="wide",
    initial_sidebar_state="expanded",
)

AUTHENTICATED_USER_ID = "authenticated_user_id"
PASSWORD_WIDGET_KEYS = (
    "login_password",
    "signup_password",
    "signup_password_confirmation",
)


@st.cache_resource(show_spinner=False)
def _initialize_database() -> None:
    initialize_database()


def _database_ready() -> bool:
    try:
        _initialize_database()
    except RuntimeError as error:
        st.error(str(error))
        return False
    except OSError:
        st.error("File migrasi database tidak ditemukan. Periksa instalasi aplikasi.")
        return False
    except psycopg.Error:
        st.error("Tidak dapat mengakses PostgreSQL. Periksa koneksi database.")
        return False
    return True


def _render_login_form() -> None:
    with st.form("login_form"):
        username = st.text_input("Username", key="login_username", max_chars=32)
        password = st.text_input(
            "Password",
            type="password",
            max_chars=128,
            key="login_password",
        )
        submitted = st.form_submit_button("Masuk", type="primary")

    if not submitted:
        return
    try:
        normalized_username = normalize_username(username)
    except ValueError:
        st.error("Username atau password salah.")
        return
    if not password or len(password) > 128:
        st.error("Username atau password salah.")
        return
    if not _database_ready():
        return

    try:
        user = get_user_by_username(normalized_username)
    except psycopg.Error:
        st.error("Tidak dapat memeriksa akun. Periksa koneksi PostgreSQL.")
        return

    if user is None or not verify_password(
        password,
        user.get("password_hash") or "",
    ):
        st.error("Username atau password salah.")
        return

    st.session_state[AUTHENTICATED_USER_ID] = user["user_id"]
    st.rerun()


def _render_signup_form() -> None:
    with st.form("signup_form"):
        username = st.text_input("Username", key="signup_username", max_chars=32)
        password = st.text_input(
            "Password (minimal 8 karakter)",
            type="password",
            max_chars=128,
            key="signup_password",
        )
        password_confirmation = st.text_input(
            "Ulangi password",
            type="password",
            max_chars=128,
            key="signup_password_confirmation",
        )
        submitted = st.form_submit_button("Buat akun", type="primary")

    if not submitted:
        return
    try:
        normalized_username = normalize_username(username)
        validate_password(password)
    except ValueError as error:
        st.error(str(error))
        return
    if password != password_confirmation:
        st.error("Konfirmasi password tidak cocok.")
        return
    if not _database_ready():
        return

    try:
        user = create_user(normalized_username, hash_password(password))
    except ValueError as error:
        st.error(str(error))
        return
    except psycopg.Error:
        st.error("Akun tidak dapat dibuat. Periksa koneksi PostgreSQL.")
        return

    st.session_state[AUTHENTICATED_USER_ID] = user["user_id"]
    st.rerun()


def _render_authentication() -> None:
    st.image(str(LOGO_PATH), width=130)

    st.title("🥗 NutriCare")
    st.subheader("Pantau pola makan dan nutrisi harianmu")
    mode = st.radio(
        "Akun",
        ["Masuk", "Buat akun"],
        horizontal=True,
        key="auth_mode",
    )
    if mode == "Masuk":
        _render_login_form()
    else:
        _render_signup_form()
    st.caption("Password disimpan dalam bentuk hash dan tidak dapat dibaca kembali.")


def _logout() -> None:
    st.session_state.pop(AUTHENTICATED_USER_ID, None)
    st.session_state.pop("daily_targets", None)
    for key in PASSWORD_WIDGET_KEYS:
        st.session_state.pop(key, None)


def main() -> None:
    user_id = st.session_state.get(AUTHENTICATED_USER_ID)
    if user_id is None:
        _render_authentication()
        return

    for key in PASSWORD_WIDGET_KEYS:
        st.session_state.pop(key, None)
    if not _database_ready():
        st.stop()

    try:
        authenticated_user = get_user_by_id(int(user_id))
        if authenticated_user is None:
            _logout()
            st.warning("Sesi akun tidak ditemukan. Silakan masuk kembali.")
            _render_authentication()
            return
        profile = get_user_profile(authenticated_user["user_id"])
    except psycopg.Error:
        st.error("Tidak dapat memuat akun dari PostgreSQL. Periksa koneksi database.")
        st.stop()

    if profile is None:
        user_profile.render(authenticated_user, None, onboarding=True)
        st.stop()

    targets = get_daily_targets(profile)
    st.session_state["daily_targets"] = targets

    st.sidebar.image(str(LOGO_PATH), width=130)
    st.sidebar.caption(f"@{authenticated_user['username']}")
    page_name = st.sidebar.radio(
        "Menu",
        [
            "Beranda",
            "Riwayat asupan",
            "Profil",
        ],
    )
    st.sidebar.divider()
    if st.sidebar.button("Keluar"):
        _logout()
        st.rerun()

    try:
        if page_name == "Beranda":
            food_reognition.render(authenticated_user, profile)
        elif page_name == "Riwayat asupan":
            nutrition_tracking.render(authenticated_user, profile)
        else:
            user_profile.render(authenticated_user, profile)
    except psycopg.Error:
        st.error("Operasi database gagal. Periksa layanan PostgreSQL dan coba lagi.")


main()
