
"""Import data/processed/makanan.csv into PostgreSQL.

Usage:
    Run from the project root:

        docker compose up -d
        python scripts/import_food_database.py

Requirements:
    - PostgreSQL container is running on 127.0.0.1:5433.
    - POSTGRES_PASSWORD is configured in .env or environment variables.
    - The processed food dataset is available at data/processed/makanan.csv.

The import is idempotent:
    - New records are inserted.
    - Existing records are updated when values change.
    - Unchanged records are preserved.
    - Existing records absent from the CSV are not deleted.
"""

import os
import re
import sys
from pathlib import Path

import pandas as pd
import psycopg


# Project configuration

ROOT = Path(__file__).resolve().parents[1]

CSV_PATH = ROOT / "data" / "processed" / "makanan.csv"

SCHEMA_PATH = ROOT / "backend" / "app" / "database" / "schema.sql"

ENV_PATH = ROOT / ".env"


# Dataset source configuration

SOURCE = {
    "TKPI2026": {
        "dataset_name": "TKPI (Panganku.org scraped dataset, 2026)",
        "source_url": "https://www.panganku.org/",
        "notes": "Processed in notebooks/02_data_cleaning_eda.ipynb",
    }
}


# Required dataset columns

REQUIRED_COLUMNS = [
    "source_record_ref",
    "food_name",
    "food_type",
    "latin_name",
    "category",
    "calories_kcal",
    "total_protein_g",
    "animal_protein_g",
    "plant_protein_g",
    "fat_g",
    "carbohydrates_g",
    "fiber_g",
    "quality_status",
    "source_name",
    "basis_amount_g",
]


# Nutrient columns

NUTRIENT_COLUMNS = [
    "calories_kcal",
    "carbohydrates_g",
    "fiber_g",
    "fat_g",
    "total_protein_g",
    "animal_protein_g",
    "plant_protein_g",
]


def read_env(path):
    """Read KEY=VALUE configuration from an environment file."""

    values = {}

    if path.exists():
        for line in path.read_text(
            encoding="utf-8-sig"
        ).splitlines():

            match = re.fullmatch(
                r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*",
                line,
            )

            if match:
                values[match.group(1)] = (
                    match.group(2).strip("\"'")
                )

    return values


def normalize_number(value):
    """Convert missing values to None and round numeric values."""

    if pd.isna(value):
        return None

    return round(float(value), 3)


def connect_database():
    """Establish a connection to the PostgreSQL database."""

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
            host=os.environ.get(
                "POSTGRES_HOST", "127.0.0.1"
            ),
            port=int(
                os.environ.get("POSTGRES_PORT", "5433")
            ),
            user=os.environ.get(
                "POSTGRES_USER", "nutricare"
            ),
            dbname=os.environ.get(
                "POSTGRES_DB", "nutricare"
            ),
            password=password,
            connect_timeout=5,
        )

    except psycopg.OperationalError as error:
        sys.exit(
            f"Failed to connect to PostgreSQL: {error}\n"
            "Verify that the PostgreSQL container is running "
            "and the database credentials are correct."
        )


def load_csv():
    """Load and validate the processed food dataset."""

    if not CSV_PATH.exists():
        sys.exit(f"Dataset not found: {CSV_PATH}")

    df = pd.read_csv(
        CSV_PATH,
        dtype={"source_record_ref": str},
    )

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:
        sys.exit(
            f"Missing required columns: {missing_columns}"
        )

    unknown_sources = (
        set(df["source_name"]) - set(SOURCE)
    )

    if unknown_sources:
        sys.exit(
            f"Unregistered data sources: {unknown_sources}"
        )

    # Validate required record identifiers.

    for column in ["source_record_ref", "food_name"]:
        invalid = (
            df[column].isna()
            | df[column].astype(str).str.strip().eq("")
        )

        if invalid.any():
            sys.exit(
                f"Invalid or missing values in {column}: "
                f"{invalid.sum()}"
            )

    duplicate_count = df.duplicated(
        ["source_name", "source_record_ref"]
    ).sum()

    if duplicate_count:
        sys.exit(
            f"Found {duplicate_count} duplicate source records."
        )

    return df


def import_data(cursor, df):
    """Import food categories, sources, and nutrition records."""

    # 1. Import food categories.

    categories = {}

    for name in sorted(
        df["category"].dropna().unique()
    ):

        cursor.execute(
            """
            INSERT INTO food_categories (category_name)
            VALUES (%s)

            ON CONFLICT (category_name)
            DO UPDATE SET
                category_name = EXCLUDED.category_name

            RETURNING category_id
            """,
            (name,),
        )

        categories[name] = cursor.fetchone()[0]

    # 2. Register nutrition data sources.

    sources = {}

    for name in sorted(df["source_name"].unique()):

        cursor.execute(
            """
            SELECT source_id
            FROM nutrition_data_sources
            WHERE source_name = %s
            """,
            (name,),
        )

        row = cursor.fetchone()

        if row:
            sources[name] = row[0]

        else:
            source_config = SOURCE[name]

            cursor.execute(
                """
                INSERT INTO nutrition_data_sources (
                    source_name,
                    dataset_name,
                    source_url,
                    notes
                )
                VALUES (%s, %s, %s, %s)

                RETURNING source_id
                """,
                (
                    name,
                    source_config["dataset_name"],
                    source_config["source_url"],
                    source_config["notes"],
                ),
            )

            sources[name] = cursor.fetchone()[0]

    # 3. Incremental food and nutrition import.

    inserted = 0
    updated = 0
    unchanged = 0

    for record in df.itertuples(index=False):

        source_id = sources[record.source_name]

        category_id = categories.get(record.category)

        food_type = (
            None
            if pd.isna(record.food_type)
            else str(record.food_type)
        )

        latin_name = (
            None
            if pd.isna(record.latin_name)
            else str(record.latin_name)
        )

        food_values = (
            category_id,
            record.food_name,
            food_type,
            latin_name,
        )

        nutrition_columns = [
            "basis_amount_g",
            *NUTRIENT_COLUMNS,
            "quality_status",
        ]

        nutrition_values = (
            normalize_number(record.basis_amount_g),
            *[
                normalize_number(getattr(record, column))
                for column in NUTRIENT_COLUMNS
            ],
            record.quality_status,
        )

        cursor.execute(
            """
            SELECT
                nutrition_profile_id,
                food_id
            FROM food_nutrition_profiles
            WHERE source_id = %s
              AND source_record_ref = %s
            """,
            (
                source_id,
                record.source_record_ref,
            ),
        )

        existing_record = cursor.fetchone()

        # Insert new food records.

        if existing_record is None:

            cursor.execute(
                """
                INSERT INTO food_items (
                    category_id,
                    food_name,
                    food_type,
                    latin_name
                )
                VALUES (%s, %s, %s, %s)

                RETURNING food_id
                """,
                food_values,
            )

            food_id = cursor.fetchone()[0]

            columns = [
                "food_id",
                "source_id",
                "source_record_ref",
                *nutrition_columns,
            ]

            values = (
                food_id,
                source_id,
                record.source_record_ref,
                *nutrition_values,
            )

            placeholders = ", ".join(
                ["%s"] * len(columns)
            )

            cursor.execute(
                f"""
                INSERT INTO food_nutrition_profiles (
                    {", ".join(columns)}
                )
                VALUES ({placeholders})
                """,
                values,
            )

            inserted += 1
            continue

        # Update existing food records only when values change.

        profile_id, food_id = existing_record

        cursor.execute(
            """
            UPDATE food_items

            SET
                category_id = %s,
                food_name = %s,
                food_type = %s,
                latin_name = %s,
                updated_at = now()

            WHERE food_id = %s
              AND (
                  category_id,
                  food_name,
                  food_type,
                  latin_name
              )
              IS DISTINCT FROM (%s, %s, %s, %s)
            """,
            (
                *food_values,
                food_id,
                *food_values,
            ),
        )

        affected_rows = cursor.rowcount

        # Update existing nutrition profiles.

        assignments = ", ".join(
            f"{column} = %s"
            for column in nutrition_columns
        )

        columns = ", ".join(nutrition_columns)

        placeholders = ", ".join(
            ["%s"] * len(nutrition_columns)
        )

        cursor.execute(
            f"""
            UPDATE food_nutrition_profiles

            SET
                {assignments},
                updated_at = now()

            WHERE nutrition_profile_id = %s

              AND ({columns})
                  IS DISTINCT FROM ({placeholders})
            """,
            (
                *nutrition_values,
                profile_id,
                *nutrition_values,
            ),
        )

        affected_rows += cursor.rowcount

        if affected_rows:
            updated += 1
        else:
            unchanged += 1

    return inserted, updated, unchanged


def main():
    """Execute the food database import pipeline."""

    df = load_csv()

    print("=" * 60)
    print("NUTRICARE AI - FOOD DATABASE IMPORT")
    print("=" * 60)

    print(f"Dataset: {CSV_PATH.name}")
    print(f"Total records: {len(df)}")

    with connect_database() as connection:

        with connection.cursor() as cursor:

            # Initialize and synchronize the database schema.

            cursor.execute(
                SCHEMA_PATH.read_text(encoding="utf-8")
            )

            # Execute incremental data ingestion.

            inserted, updated, unchanged = import_data(
                cursor, df
            )

            print("\nIMPORT SUMMARY")
            print(f"Inserted  : {inserted}")
            print(f"Updated   : {updated}")
            print(f"Unchanged : {unchanged}")

            # Retrieve database statistics.

            cursor.execute(
                """
                SELECT
                    s.source_name,
                    p.quality_status,
                    COUNT(*) AS total_records

                FROM food_nutrition_profiles p

                JOIN nutrition_data_sources s
                    USING (source_id)

                GROUP BY 1, 2
                ORDER BY 1, 2
                """
            )

            print("\nDATABASE STATISTICS")

            for source, status, total in cursor.fetchall():

                print(
                    f"{source:<12} "
                    f"{status:<15} "
                    f"{total}"
                )

    print("\nImport completed successfully.")
    print("=" * 60)


if __name__ == "__main__":
    main()
