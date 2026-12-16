"""Database access for user profiles, food search, and meal tracking."""

import os
from datetime import date
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from backend.app.services.portion_estimation.estimator import (
    NUTRIENT_COLUMNS,
    calculate_item_nutrition,
)


FOOD_COLUMNS = ", ".join(
    ["food_code", "food_name", "basis_amount_g", *NUTRIENT_COLUMNS]
)
MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "backend"
    / "app"
    / "database"
    / "migrations"
    / "002_user_profiles_and_meal_entries.sql"
)
AUTH_MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "backend"
    / "app"
    / "database"
    / "migrations"
    / "003_username_password_auth.sql"
)


def _database_url() -> str | None:
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        try:
            database_url = st.secrets.get("DATABASE_URL") or st.secrets.get(
                "database", {}
            ).get("url")
        except StreamlitSecretNotFoundError:
            database_url = None
    return database_url


def _connect() -> psycopg.Connection[dict[str, Any]]:
    database_url = _database_url()
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL belum diatur. Atur environment variable atau "
            "[database].url di Streamlit Secrets."
        )
    return psycopg.connect(database_url, row_factory=dict_row)


def initialize_database() -> None:
    """Apply the idempotent application tables migration."""
    with _connect() as connection:
        for migration_path in (MIGRATION_PATH, AUTH_MIGRATION_PATH):
            migration_sql = migration_path.read_text(encoding="utf-8")
            for statement in migration_sql.split(";"):
                if statement.strip():
                    connection.execute(statement)


def create_user(username: str, password_hash: str) -> dict[str, Any]:
    try:
        with _connect() as connection:
            row = connection.execute(
                """
                INSERT INTO app_users (username, password_hash, display_name)
                VALUES (%s, %s, %s)
                RETURNING user_id, username, display_name
                """,
                (username, password_hash, username),
            ).fetchone()
    except psycopg.errors.UniqueViolation as error:
        raise ValueError("Username sudah digunakan.") from error
    if row is None:
        raise RuntimeError("Akun baru tidak berhasil disimpan.")
    return row


def get_user_by_username(username: str) -> dict[str, Any] | None:
    with _connect() as connection:
        return connection.execute(
            """
            SELECT user_id, username, display_name, password_hash
            FROM app_users
            WHERE LOWER(username) = %s
            """,
            (username,),
        ).fetchone()


def get_user_by_id(user_id: int) -> dict[str, Any] | None:
    with _connect() as connection:
        return connection.execute(
            """
            SELECT user_id, username, display_name
            FROM app_users
            WHERE user_id = %s AND username IS NOT NULL
            """,
            (user_id,),
        ).fetchone()


def get_user_profile(user_id: int) -> dict[str, Any] | None:
    with _connect() as connection:
        return connection.execute(
            """
            SELECT age, gender, height_m, weight_kg, activity_level
            FROM user_profiles
            WHERE user_id = %s
            """,
            (user_id,),
        ).fetchone()


def save_user_profile(user_id: int, profile: dict[str, Any]) -> None:
    with _connect() as connection:
        connection.execute(
            """
            INSERT INTO user_profiles
                (user_id, age, gender, height_m, weight_kg, activity_level)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (user_id) DO UPDATE
            SET age = EXCLUDED.age,
                gender = EXCLUDED.gender,
                height_m = EXCLUDED.height_m,
                weight_kg = EXCLUDED.weight_kg,
                activity_level = EXCLUDED.activity_level,
                updated_at = NOW()
            """,
            (
                user_id,
                profile["age"],
                profile["gender"],
                profile["height_m"],
                profile["weight_kg"],
                profile["activity_level"],
            ),
        )


def search_foods(query: str, limit: int = 50) -> list[dict[str, Any]]:
    with _connect() as connection:
        return connection.execute(
            f"""
            SELECT {FOOD_COLUMNS}
            FROM foods
            WHERE food_name ILIKE %s
            ORDER BY food_name
            LIMIT %s
            """,
            (f"%{query.strip()}%", limit),
        ).fetchall()


def _like_pattern(value: str) -> str:
    """Escape LIKE wildcards so user text is matched literally."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def search_foods_by_category(
    category: str,
    limit: int = 50,
    query: str | None = None,
) -> list[dict[str, Any]]:
    """List foods in one category, optionally narrowed by a name keyword.

    With a keyword, exact name matches come first, then names that start with
    it, then the rest alphabetically. Filtering happens in SQL, so a food that
    sorts late in a large category (e.g. "Nasi goreng" in Serealia) is found.
    """
    if limit < 1:
        raise ValueError("limit must be greater than zero.")
    columns = ", ".join(
        ["food_code", "food_name", "food_category", "basis_amount_g", *NUTRIENT_COLUMNS]
    )
    conditions = ["food_category = %s"]
    params: list[Any] = [category]
    order_by = "food_name"
    keyword = (query or "").strip()
    if keyword:
        pattern = _like_pattern(keyword)
        conditions.append("food_name ILIKE %s")
        params.append(f"%{pattern}%")
        order_by = "(food_name ILIKE %s) DESC, (food_name ILIKE %s) DESC, food_name"
        params.extend([pattern, f"{pattern}%"])
    params.append(limit)
    where_clause = " AND ".join(conditions)
    with _connect() as connection:
        return connection.execute(
            f"""
            SELECT {columns}
            FROM foods
            WHERE {where_clause}
            ORDER BY {order_by}
            LIMIT %s
            """,
            tuple(params),
        ).fetchall()


def get_food_categories() -> list[str]:
    with _connect() as connection:
        rows = connection.execute(
            """
            SELECT DISTINCT food_category
            FROM foods
            WHERE food_category IS NOT NULL AND BTRIM(food_category) <> ''
            ORDER BY food_category
            """
        ).fetchall()
    return [str(row["food_category"]) for row in rows]


def get_food(food_code: str) -> dict[str, Any] | None:
    with _connect() as connection:
        return connection.execute(
            f"SELECT {FOOD_COLUMNS} FROM foods WHERE food_code = %s",
            (food_code,),
        ).fetchone()


def add_meal_entry(
    user_id: int,
    entry_date: date,
    meal_type: str,
    food: dict[str, Any],
    portion_grams: float,
) -> dict[str, Any]:
    if portion_grams <= 0:
        raise ValueError("Berat porsi harus lebih besar dari 0 gram.")

    missing_nutrients = [
        column for column in NUTRIENT_COLUMNS if food.get(column) is None
    ]
    if missing_nutrients:
        raise ValueError(
            "Data nutrisi makanan belum lengkap: " + ", ".join(missing_nutrients)
        )

    item_nutrition = calculate_item_nutrition(food, portion_grams)
    with _connect() as connection:
        row = connection.execute(
            """
            INSERT INTO meal_entries (
                user_id, entry_date, meal_type, food_code, food_name, portion_grams,
                energy_kcal, total_protein_g, fat_g, carbohydrate_g, fiber_g
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING entry_id
            """,
            (
                user_id,
                entry_date,
                meal_type,
                food["food_code"],
                item_nutrition["food_name"],
                portion_grams,
                *(item_nutrition[column] for column in NUTRIENT_COLUMNS),
            ),
        ).fetchone()
    if row is None:
        raise RuntimeError("Meal entry was not returned after saving.")
    return row


def get_meal_entries(user_id: int, entry_date: date) -> list[dict[str, Any]]:
    with _connect() as connection:
        return connection.execute(
            """
            SELECT entry_id, meal_type, food_name, portion_grams,
                   energy_kcal, total_protein_g, fat_g, carbohydrate_g, fiber_g
            FROM meal_entries
            WHERE user_id = %s AND entry_date = %s
            ORDER BY created_at, entry_id
            """,
            (user_id, entry_date),
        ).fetchall()


def get_daily_totals(user_id: int, entry_date: date) -> dict[str, float]:
    columns = ", ".join(
        f"COALESCE(SUM({column}), 0)::float AS {column}"
        for column in NUTRIENT_COLUMNS
    )
    with _connect() as connection:
        row = connection.execute(
            f"""
            SELECT {columns}
            FROM meal_entries
            WHERE user_id = %s AND entry_date = %s
            """,
            (user_id, entry_date),
        ).fetchone()
    if row is None:
        raise RuntimeError("Daily nutrition totals could not be calculated.")
    return row


def delete_meal_entry(user_id: int, entry_id: int) -> bool:
    with _connect() as connection:
        result = connection.execute(
            "DELETE FROM meal_entries WHERE user_id = %s AND entry_id = %s",
            (user_id, entry_id),
        )
    return result.rowcount == 1
