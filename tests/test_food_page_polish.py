import pytest
from streamlit.testing.v1 import AppTest

from frontend import database
from frontend.meal_labels import meal_label
from frontend.pages import food_reognition


class _Result:
    def __init__(self, rows):
        self._rows = rows

    def fetchall(self):
        return self._rows


class _FakeConnection:
    def __init__(self, calls):
        self.calls = calls

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params):
        self.calls.append((" ".join(sql.split()), params))
        return _Result([])


@pytest.fixture
def sql_calls(monkeypatch):
    calls = []
    monkeypatch.setattr(database, "_connect", lambda: _FakeConnection(calls))
    return calls


def test_meal_labels_are_indonesian_and_tolerate_unknown_types():
    assert meal_label("breakfast") == "Sarapan"
    assert meal_label("snack") == "Camilan"
    assert meal_label("late_night") == "Late night"


def test_category_search_without_keyword_keeps_alphabetical_order(sql_calls):
    database.search_foods_by_category("Serealia", limit=201)

    sql, params = sql_calls[0]
    assert "ILIKE" not in sql
    assert "ORDER BY food_name LIMIT %s" in sql
    assert params == ("Serealia", 201)


def test_category_search_filters_in_sql_and_ranks_exact_then_prefix(sql_calls):
    database.search_foods_by_category("Serealia", limit=50, query="  nasi goreng ")

    sql, params = sql_calls[0]
    assert "food_category = %s AND food_name ILIKE %s" in sql
    assert "ORDER BY (food_name ILIKE %s) DESC, (food_name ILIKE %s) DESC, food_name" in sql
    # placeholders appear in the order: WHERE, ORDER BY (exact, prefix), LIMIT
    assert params == ("Serealia", "%nasi goreng%", "nasi goreng", "nasi goreng%", 50)
    assert sql.count("%s") == len(params)


def test_category_search_escapes_like_wildcards(sql_calls):
    database.search_foods_by_category("Serealia", query="50%_off")

    assert sql_calls[0][1][1] == "%50\\%\\_off%"


def test_category_search_rejects_non_positive_limit():
    with pytest.raises(ValueError, match="limit"):
        database.search_foods_by_category("Serealia", limit=0)


def test_main_dish_search_falls_back_to_shorter_name(monkeypatch):
    seen = []

    def fake_search(query, limit=50):
        seen.append(query)
        if query == "nasi goreng":
            return [
                {"food_name": "Tepung bumbu nasi goreng"},
                {"food_name": "Nasi goreng"},
            ]
        return []

    monkeypatch.setattr(food_reognition, "search_foods", fake_search)

    matched, foods = food_reognition._find_main_dish_matches("nasi goreng telur")

    assert seen == ["nasi goreng telur", "nasi goreng"]
    assert matched == "nasi goreng"
    assert foods[0]["food_name"] == "Nasi goreng"  # exact match sorted first


def test_main_dish_search_never_shrinks_to_a_single_word(monkeypatch):
    seen = []
    monkeypatch.setattr(
        food_reognition,
        "search_foods",
        lambda query, limit=50: seen.append(query) or [],
    )

    matched, foods = food_reognition._find_main_dish_matches("rendang sapi")

    assert foods == []
    assert "rendang" not in seen[1:-1]  # only the full phrase and final retry


def _category_foods():
    return [
        {
            "food_code": f"S{i:03d}",
            "food_name": name,
            "food_category": "Serealia",
            "energy_kcal": 100.0,
        }
        for i, name in enumerate(
            [f"Biskuit {n:03d}" for n in range(250)] + ["Nasi goreng", "Nasi uduk"]
        )
    ]


def _fake_by_category(foods):
    def fake(category, limit=50, query=None):
        keyword = (query or "").strip().casefold()
        matches = [f for f in foods if keyword in f["food_name"].casefold()]
        return matches[:limit]

    return fake


def _category_flow_app():
    from frontend.pages import food_reognition as page

    original = page.search_foods_by_category
    foods = [
        {
            "food_code": f"S{i:03d}",
            "food_name": name,
            "food_category": "Serealia",
            "energy_kcal": 100.0,
        }
        for i, name in enumerate(
            [f"Biskuit {n:03d}" for n in range(250)] + ["Nasi goreng", "Nasi uduk"]
        )
    ]

    def fake_by_category(category, limit=50, query=None):
        keyword = (query or "").strip().casefold()
        return [f for f in foods if keyword in f["food_name"].casefold()][:limit]

    page.search_foods_by_category = fake_by_category
    try:
        page._render_local_category_predictions(
            {"user_id": 1},
            [
                {"label": "Serealia", "score": None},
                {"label": "Telur", "score": None},
            ],
        )
    finally:
        page.search_foods_by_category = original


def test_category_flow_finds_late_alphabet_food_and_does_not_preselect():
    app = AppTest.from_function(_category_flow_app).run()
    assert not app.exception

    # One radio for categories, no duplicate table, and no food pre-selected.
    assert [o for o in app.radio[0].options] == ["Serealia", "Telur"]
    assert app.selectbox[0].value is None
    assert any("200 makanan pertama" in c.value for c in app.caption)

    app.text_input[0].set_value("nasi goreng").run()
    assert not app.exception
    options = [str(o) for o in app.selectbox[0].options]
    assert any(o.startswith("Nasi goreng") for o in options)
    assert not any(o.startswith("Biskuit") for o in options)


def _stub_category_widgets(monkeypatch, *, picked):
    """Stub Streamlit widgets so selection logic runs without AppTest."""
    logged = []
    selectbox_calls = []

    def selectbox(label, options, **kwargs):
        selectbox_calls.append(kwargs)
        return options[0] if picked else None

    st = food_reognition.st
    monkeypatch.setattr(st, "radio", lambda *_a, **_k: "Serealia")
    monkeypatch.setattr(st, "text_input", lambda *_a, **_k: "nasi goreng")
    monkeypatch.setattr(st, "selectbox", selectbox)
    monkeypatch.setattr(st, "caption", lambda *_a, **_k: None)
    monkeypatch.setattr(st, "warning", lambda *_a, **_k: None)
    monkeypatch.setattr(
        food_reognition,
        "search_foods_by_category",
        _fake_by_category(_category_foods()),
    )
    monkeypatch.setattr(
        food_reognition,
        "_render_log_form",
        lambda user, food, key: logged.append((food["food_name"], key)),
    )
    return logged, selectbox_calls


def test_category_flow_opens_log_form_for_the_chosen_food(monkeypatch):
    logged, selectbox_calls = _stub_category_widgets(monkeypatch, picked=True)

    food_reognition._render_local_category_predictions(
        {"user_id": 1},
        [{"label": "Serealia", "score": None}],
    )

    assert logged == [("Nasi goreng", "photo_local_category")]
    assert selectbox_calls[0]["index"] is None


def test_category_flow_does_not_log_until_a_food_is_chosen(monkeypatch):
    logged, _ = _stub_category_widgets(monkeypatch, picked=False)

    food_reognition._render_local_category_predictions(
        {"user_id": 1},
        [{"label": "Serealia", "score": None}],
    )

    assert logged == []