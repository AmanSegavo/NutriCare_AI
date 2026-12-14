"""Import data/sample/tkpi_2026_clean.csv into PostgreSQL.

Usage:
    Run from the project root:

        docker compose up -d
        python scripts/import_food_database.py

Requirements:
- PostgreSQL container is running on 127.0.0.1:5433.
- POSTGRES_PASSWORD is configured in .env or environment variables.
- Clean dataset is available at data/sample/tkpi_2026_clean.csv.
- Database schema is available at backend/app/database/schema.sql.

Idempotency & Anti-Duplicate Guarantee:
- Uses `food_code` as PRIMARY KEY in PostgreSQL.
- New records are inserted.
- Existing records are updated only when values change.
- Unchanged records are skipped.
"""

import os
import re
import sys
from pathlib import Path

import pandas as pd
import psycopg


# Project configuration
ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "data" / "sample" / "tkpi_2026_clean.csv"
SCHEMA_PATH = ROOT / "backend" / "app" / "database" / "schema.sql"
ENV_PATH = ROOT / ".env"

# Exact columns from tkpi_2026_clean.csv
REQUIRED_COLUMNS = [
    "food_code",
    "food_name",
    "food_type",
    "latin_name",
    "food_category",
    "basis_amount_g",
    "energy_kcal",
    "total_protein_g",
    "animal_protein_g",
    "plant_protein_g",
    "fat_g",
    "carbohydrate_g",
    "fiber_g",
]


def read_env(path: Path) -> dict[str, str]:
    """Read KEY=VALUE configuration from an environment file."""
    values: dict[str, str] = {}

    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            match = re.fullmatch(
                r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*",
                line,
            )
            if match:
                values[match.group(1)] = match.group(2).strip("\"'")

    return values


def normalize_number(value):
    """Convert NaN/missing values to None and round numeric values."""
    if pd.isna(value):
        return None
    return round(float(value), 3)


def normalize_text(value):
    """Convert NaN/blank strings to None and strip whitespace."""
    if pd.isna(value):
        return None
    cleaned = str(value).strip()
    return cleaned if cleaned else None


def connect_database() -> psycopg.Connection:
    """Establish a connection to the PostgreSQL database."""
    database_url = os.environ.get("DATABASE_URL")
    if database_url:
        try:
            return psycopg.connect(database_url, connect_timeout=5)
        except psycopg.OperationalError as error:
            sys.exit(
                f"Failed to connect to the configured DATABASE_URL: {error}\n"
                "Verify that the managed PostgreSQL database is reachable."
            )

    env = read_env(ENV_PATH)

    password = (
        os.environ.get("POSTGRES_PASSWORD")
        or env.get("POSTGRES_PASSWORD")
    )

    if not password:
        sys.exit(
            "POSTGRES_PASSWORD was not found.\n"
            "Configure the password in the .env file."
        )

    try:
        return psycopg.connect(
            host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            port=int(os.environ.get("POSTGRES_PORT", "5433")),
            user=os.environ.get("POSTGRES_USER", "nutricare"),
            dbname=os.environ.get("POSTGRES_DB", "nutricare"),
            password=password,
            connect_timeout=5,
        )
    except psycopg.OperationalError as error:
        sys.exit(
            f"Failed to connect to PostgreSQL: {error}\n"
            "Verify that the PostgreSQL container is running "
            "and the database credentials are correct."
        )


def load_csv(csv_path: Path) -> pd.DataFrame:
    """Load and validate the clean dataset before database ingestion."""
    if not csv_path.exists():
        sys.exit(f"Dataset not found: {csv_path}")

    df = pd.read_csv(csv_path, dtype={"food_code": str})

    # 1. Verify required columns exist
    missing_columns = [
        col for col in REQUIRED_COLUMNS if col not in df.columns
    ]
    if missing_columns:
        sys.exit(f"Missing required columns: {missing_columns}")

    # 2. Validate key identifiers (`food_code` and `food_name`)
    for col in ["food_code", "food_name"]:
        invalid = df[col].isna() | df[col].astype(str).str.strip().eq("")
        if invalid.any():
            sys.exit(
                f"Invalid or missing values in '{col}': {invalid.sum()} rows"
            )

    # 3. Clean whitespace on food_code and prevent duplicate keys in CSV
    df["food_code"] = df["food_code"].astype(str).str.strip()

    duplicate_codes = df[df.duplicated("food_code", keep=False)]
    if not duplicate_codes.empty:
        sample_dups = duplicate_codes["food_code"].unique().tolist()[:10]
        sys.exit(
            f"Found {len(duplicate_codes)} duplicate rows for food_code: {sample_dups}"
        )

    return df


def upsert_foods(cursor: psycopg.Cursor, df: pd.DataFrame) -> tuple[int, int, int]:
    """Insert or update food records using `food_code` as the unique key."""
    inserted = 0
    updated = 0
    unchanged = 0

    upsert_sql = """
        INSERT INTO foods (
            food_code,
            food_name,
            food_type,
            latin_name,
            food_category,
            basis_amount_g,
            energy_kcal,
            total_protein_g,
            animal_protein_g,
            plant_protein_g,
            fat_g,
            carbohydrate_g,
            fiber_g
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (food_code) DO UPDATE SET
            food_name        = EXCLUDED.food_name,
            food_type        = EXCLUDED.food_type,
            latin_name       = EXCLUDED.latin_name,
            food_category    = EXCLUDED.food_category,
            basis_amount_g   = EXCLUDED.basis_amount_g,
            energy_kcal      = EXCLUDED.energy_kcal,
            total_protein_g  = EXCLUDED.total_protein_g,
            animal_protein_g = EXCLUDED.animal_protein_g,
            plant_protein_g  = EXCLUDED.plant_protein_g,
            fat_g            = EXCLUDED.fat_g,
            carbohydrate_g   = EXCLUDED.carbohydrate_g,
            fiber_g          = EXCLUDED.fiber_g
        WHERE (
            foods.food_name,
            foods.food_type,
            foods.latin_name,
            foods.food_category,
            foods.basis_amount_g,
            foods.energy_kcal,
            foods.total_protein_g,
            foods.animal_protein_g,
            foods.plant_protein_g,
            foods.fat_g,
            foods.carbohydrate_g,
            foods.fiber_g
        ) IS DISTINCT FROM (
            EXCLUDED.food_name,
            EXCLUDED.food_type,
            EXCLUDED.latin_name,
            EXCLUDED.food_category,
            EXCLUDED.basis_amount_g,
            EXCLUDED.energy_kcal,
            EXCLUDED.total_protein_g,
            EXCLUDED.animal_protein_g,
            EXCLUDED.plant_protein_g,
            EXCLUDED.fat_g,
            EXCLUDED.carbohydrate_g,
            EXCLUDED.fiber_g
        )
        RETURNING (xmax = 0) AS is_inserted;
    """

    for record in df.itertuples(index=False):
        row_values = (
            normalize_text(record.food_code),
            normalize_text(record.food_name),
            normalize_text(record.food_type),
            normalize_text(record.latin_name),
            normalize_text(record.food_category),
            normalize_number(record.basis_amount_g) or 100.0,
            normalize_number(record.energy_kcal),
            normalize_number(record.total_protein_g),
            normalize_number(record.animal_protein_g),
            normalize_number(record.plant_protein_g),
            normalize_number(record.fat_g),
            normalize_number(record.carbohydrate_g),
            normalize_number(record.fiber_g),
        )

        cursor.execute(upsert_sql, row_values)
        result = cursor.fetchone()

        if result is None:
            unchanged += 1
        elif result[0]:
            inserted += 1
        else:
            updated += 1

    return inserted, updated, unchanged


def main():
    """Execute the single-table food database import pipeline."""
    if not SCHEMA_PATH.exists():
        sys.exit(f"Schema file not found: {SCHEMA_PATH}")

    df = load_csv(CSV_PATH)

    print("=" * 60)
    print("NUTRICARE AI - FOOD DATABASE IMPORT")
    print("=" * 60)
    print(f"Dataset       : {CSV_PATH.name}")
    print(f"Schema        : {SCHEMA_PATH.relative_to(ROOT)}")
    print(f"Total records : {len(df)}")

    with connect_database() as connection:
        with connection.cursor() as cursor:
            # 1. Initialize database schema from schema.sql
            cursor.execute(SCHEMA_PATH.read_text(encoding="utf-8"))

            # 2. Execute idempotent upsert keyed by `food_code`
            inserted, updated, unchanged = upsert_foods(cursor, df)

            # 3. Fetch total count in database
            cursor.execute("SELECT COUNT(*) FROM foods;")
            total_in_db = cursor.fetchone()[0]

            print("\nIMPORT SUMMARY")
            print(f"Inserted      : {inserted}")
            print(f"Updated       : {updated}")
            print(f"Unchanged     : {unchanged}")
            print(f"Total in DB   : {total_in_db}")

    print("\nImport completed successfully.")
    print("=" * 60)


if __name__ == "__main__":
    main()
