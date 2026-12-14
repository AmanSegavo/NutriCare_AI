from datetime import date

import pytest

from backend.app.services.portion_estimation.estimator import NUTRIENT_COLUMNS
from frontend import database
from frontend.database import add_meal_entry
from frontend.pages.nutrition_consultation import answer_question


def test_rule_based_assistant_reports_daily_energy_remaining():
    response = answer_question(
        "Berapa kalori yang tersisa?",
        {"energy_kcal": 800},
        {"energy_kcal": 2000},
    )

    assert "800.0 kcal" in response
    assert "1,200.0 kcal" in response


def test_rule_based_assistant_declares_unsupported_topics():
    response = answer_question("Bantu saya membuat resep", {}, {})

    assert "belum model AI/NLP" in response


def test_meal_logging_rejects_food_with_missing_nutrients_before_database_write():
    food = {
        "food_code": "TEST",
        "food_name": "Makanan uji",
        "basis_amount_g": 100,
        **{column: 0 for column in NUTRIENT_COLUMNS},
    }
    food["fiber_g"] = None

    with pytest.raises(ValueError, match="fiber_g"):
        add_meal_entry(
            user_id=1,
            entry_date=date.today(),
            meal_type="breakfast",
            food=food,
            portion_grams=100,
        )


def test_database_url_falls_back_to_streamlit_secrets(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(
        database.st,
        "secrets",
        {"database": {"url": "postgresql://example/food"}},
    )

    assert database._database_url() == "postgresql://example/food"


def test_database_url_prefers_environment_variable(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://environment/food")
    monkeypatch.setattr(
        database.st,
        "secrets",
        {"database": {"url": "postgresql://example/food"}},
    )

    assert database._database_url() == "postgresql://environment/food"
