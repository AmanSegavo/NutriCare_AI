from datetime import date
from decimal import Decimal

from scripts.sync_aiven_to_elasticsearch import document_id, json_value, safe_columns


def test_sync_excludes_password_and_secret_columns():
    assert safe_columns(
        ["user_id", "username", "password_hash", "api_key", "display_name"]
    ) == ["user_id", "username", "display_name"]


def test_document_id_is_deterministic_for_primary_key():
    first = document_id({"entry_id": 8, "food_name": "Nasi"}, ["entry_id"], 0)
    second = document_id({"entry_id": 8, "food_name": "Lain"}, ["entry_id"], 10)

    assert first == second


def test_document_id_uses_row_number_for_tables_without_primary_keys():
    row = {"value": "same"}

    assert document_id(row, [], 0) != document_id(row, [], 1)


def test_json_value_converts_postgres_numeric_and_date_types():
    assert json_value(Decimal("2.50")) == 2.5
    assert json_value(date(2026, 12, 15)) == "2026-12-15"
