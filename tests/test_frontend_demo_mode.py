from streamlit.testing.v1 import AppTest


def test_demo_shortcut_is_hidden_by_default(monkeypatch):
    monkeypatch.setenv("NUTRICARE_DEMO_MODE", "false")

    app = AppTest.from_file("frontend/app.py", default_timeout=15).run()

    assert not app.exception
    assert not any(button.label == "Masuk demo" for button in app.button)


def test_demo_shortcut_appears_when_explicitly_enabled(monkeypatch):
    monkeypatch.setenv("NUTRICARE_DEMO_MODE", "true")

    app = AppTest.from_file("frontend/app.py", default_timeout=15).run()

    assert not app.exception
    assert any(button.label == "Masuk demo" for button in app.button)
    assert any(button.label == "Daftar / masuk dengan Google" for button in app.button)
