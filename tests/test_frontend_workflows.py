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


def test_initialize_database_runs_username_auth_migration_after_user_tables(
    monkeypatch,
):
    executed_statements = []

    class FakeConnection:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, statement):
            executed_statements.append(statement)

    monkeypatch.setattr(database, "_connect", FakeConnection)
    database.initialize_database()

    user_table_index = next(
        index
        for index, statement in enumerate(executed_statements)
        if statement.startswith("CREATE TABLE IF NOT EXISTS app_users")
    )
    auth_migration_index = next(
        index
        for index, statement in enumerate(executed_statements)
        if "ADD COLUMN IF NOT EXISTS username" in statement
    )
    assert user_table_index < auth_migration_index


def test_create_user_stores_username_and_password_hash(monkeypatch):
    password_hash = "pbkdf2_sha256$600000$salthex$digesthex"
    expected_user = {
        "user_id": 7,
        "username": "aman",
        "display_name": "aman",
    }

    class FakeConnection:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, statement, parameters):
            self.statement = statement
            self.parameters = parameters
            return self

        def fetchone(self):
            return expected_user

    connection = FakeConnection()
    monkeypatch.setattr(database, "_connect", lambda: connection)

    user = database.create_user("aman", password_hash)

    assert user == expected_user
    assert "password_hash" in connection.statement
    assert connection.parameters == ("aman", password_hash, "aman")
