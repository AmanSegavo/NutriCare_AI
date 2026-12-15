from streamlit.testing.v1 import AppTest


def test_default_entry_shows_username_password_login():
    app = AppTest.from_file("streamlit_app.py", default_timeout=15).run()

    assert not app.exception
    assert [item.value for item in app.title] == ["🥗 NutriCare"]
    assert {item.label for item in app.text_input} == {"Username", "Password"}
    assert any(button.label == "Masuk" for button in app.button)
    assert not any("Google" in button.label for button in app.button)
    assert not any(radio.label == "Menu" for radio in app.radio)


def test_signup_form_requests_username_password_and_confirmation():
    app = AppTest.from_file("streamlit_app.py", default_timeout=15).run()
    app.radio[0].set_value("Buat akun").run()

    assert not app.exception
    assert {item.label for item in app.text_input} == {
        "Username",
        "Password (minimal 8 karakter)",
        "Ulangi password",
    }
    assert any(button.label == "Buat akun" for button in app.button)
