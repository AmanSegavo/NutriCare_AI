"""
NutriCare AI
DAG: Scrape Food Data

Pipeline:
panganku.org (TKPI) -> scrape -> clean -> validate (Great Expectations) -> PostgreSQL (foods table)

Reuses the helpers from scripts/scrape_tkpi.py, the GX rules from
scripts/validate_nutrition_data.py and the upsert from scripts/import_food_database.py,
so scraping, validation and loading logic stay in one place.

Tip: trigger manually with config {"limit": 20} to test with only 20 foods.
"""

import logging
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.exceptions import AirflowFailException
from airflow.operators.python import PythonOperator

# Project scripts are mounted at /opt/airflow/scripts in docker-compose.yml
sys.path.append("/opt/airflow/scripts")

LOGGER = logging.getLogger(__name__)

# Temporary files passed between tasks (all tasks run in the same container)
SCRAPED_CSV = "/tmp/nutricare_scraped_foods.csv"    # output of the scrape task
CLEAN_CSV = "/tmp/nutricare_clean_foods.csv"        # output of the clean task
REJECTED_CSV = "/tmp/nutricare_rejected_foods.csv"  # rows that were not allowed to continue

# Columns of the `foods` table (same order as scripts/import_food_database.py)
COLUMNS = [
    "food_code", "food_name", "food_type", "latin_name", "food_category",
    "basis_amount_g", "energy_kcal", "total_protein_g", "animal_protein_g",
    "plant_protein_g", "fat_g", "carbohydrate_g", "fiber_g",
]
TEXT_COLUMNS = COLUMNS[:5]
NUMERIC_COLUMNS = COLUMNS[5:]

# Label on the panganku.org detail page -> column in the foods table
NUTRIENT_LABELS = {
    "Energi (ENERC)": "energy_kcal",
    "Total Protein (PROT)": "total_protein_g",
    "Protein Hewani (PROT)": "animal_protein_g",
    "Protein (Nabati (PROT)": "plant_protein_g",
    "Lemak (FATCE)": "fat_g",
    "Karbohidrat (CHOCDF)": "carbohydrate_g",
    "Serat (FIBTG)": "fiber_g",
}


def scrape_foods(**context):
    """Scrape the food list and every detail page, then save the result as CSV."""
    import pandas as pd
    from scrape_tkpi import ambil_html, baris_gizi, clean_nutrient_value, daftar_makanan

    items = daftar_makanan()

    # Optional test mode: {"limit": 20} in the "Trigger DAG w/ config" box
    limit = int((context["dag_run"].conf or {}).get("limit", 0))
    if limit:
        items = items[:limit]
    LOGGER.info("Foods to scrape: %s", len(items))

    rows, failed = [], []
    for item in items:
        code = item["kode_pangan"]
        try:
            row = {
                "food_code": code,
                "food_name": item["nama_pangan"],
                "food_type": item["tipe"],
                # default category from the list page, replaced by the detail page below
                "food_category": clean_nutrient_value(item["kelompok"]),
                "basis_amount_g": 100.0,
            }
            for label, text in baris_gizi(ambil_html(code)):
                if label == "Nama Latin":
                    # the site sends a broken character instead of a space
                    row["latin_name"] = text.replace("\ufffd", " ")
                elif label == "Kategori":
                    row["food_category"] = clean_nutrient_value(text)
                elif label in NUTRIENT_LABELS:
                    row[NUTRIENT_LABELS[label]] = clean_nutrient_value(text)
            rows.append(row)
        except Exception as error:
            failed.append(code)
            LOGGER.warning("Failed to scrape %s: %s", code, error)
        time.sleep(0.3)  # be gentle with the website

    # A broken scrape (e.g. the website layout changed) must not continue
    if not rows or len(rows) < 0.9 * len(items):
        raise RuntimeError(f"Only {len(rows)}/{len(items)} foods scraped, stopping.")
    if failed:
        LOGGER.warning("%s foods failed and will be retried next run: %s", len(failed), failed[:20])

    pd.DataFrame(rows, columns=COLUMNS).to_csv(SCRAPED_CSV, index=False)
    LOGGER.info("Saved %s foods to %s", len(rows), SCRAPED_CSV)


def clean_foods():
    """Fix what can be fixed, and keep impossible rows out of the pipeline."""
    import pandas as pd

    df = pd.read_csv(SCRAPED_CSV, dtype={"food_code": str})
    total = len(df)

    # 1. Text columns: trim spaces, empty text becomes missing, consistent casing
    for column in TEXT_COLUMNS:
        df[column] = df[column].astype("string").str.strip().replace("", pd.NA)
    df["food_code"] = df["food_code"].str.upper()
    df["food_type"] = df["food_type"].str.capitalize()  # "olahan" -> "Olahan"

    # 2. Numeric columns: anything that is not a number (or is negative) becomes missing
    for column in NUMERIC_COLUMNS:
        df[column] = pd.to_numeric(df[column], errors="coerce")
        df.loc[df[column] < 0, column] = pd.NA
    df["basis_amount_g"] = df["basis_amount_g"].fillna(100.0)

    # 3. Required fields must exist and food_code must be unique
    df = df.dropna(subset=["food_code", "food_name", "food_category", "energy_kcal"])
    df = df.drop_duplicates("food_code")
    missing_or_duplicate = total - len(df)

    # 4. Total protein must not be lower than its parts (the source rounds each value
    #    separately); same fix that was applied to tkpi_2026_clean.csv
    parts = df["animal_protein_g"].fillna(0) + df["plant_protein_g"].fillna(0)
    inconsistent = (df["total_protein_g"] < df["animal_protein_g"]) | (
        df["total_protein_g"] < df["plant_protein_g"]
    )
    df.loc[inconsistent, "total_protein_g"] = parts

    # 5. Physically impossible values (more than 100 g per 100 g, or energy over 1000 kcal)
    #    are source errors: keep these rows out and save them for review
    impossible = (df["energy_kcal"] > 1000) | (
        df[["total_protein_g", "fat_g", "carbohydrate_g", "fiber_g"]] > 100
    ).any(axis=1)
    df[impossible].to_csv(REJECTED_CSV, index=False)
    for row in df[impossible].itertuples():
        LOGGER.warning("Rejected %s (%s): impossible nutrient value", row.food_code, row.food_name)
    df = df[~impossible]

    if df.empty:
        raise RuntimeError("No valid rows left after cleaning, stopping.")

    df[COLUMNS].to_csv(CLEAN_CSV, index=False)
    LOGGER.info(
        "Cleaning done: %s in | %s missing/duplicate | %s protein totals fixed | %s rejected | %s out",
        total, missing_or_duplicate, int(inconsistent.sum()), int(impossible.sum()), len(df),
    )


def validate_foods():
    """Run the Great Expectations suite on the cleaned data; stop the DAG if it fails."""
    from validate_nutrition_data import validate_dataset

    if not validate_dataset(Path(CLEAN_CSV)):
        raise AirflowFailException("Great Expectations validation failed, nothing was loaded.")


def load_to_postgres():
    """Upsert validated foods into PostgreSQL: insert new, update changed, skip unchanged."""
    import pandas as pd
    import psycopg
    from import_food_database import SCHEMA_PATH, upsert_foods

    df = pd.read_csv(CLEAN_CSV, dtype={"food_code": str})

    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=10) as connection:
        with connection.cursor() as cursor:
            cursor.execute(SCHEMA_PATH.read_text(encoding="utf-8"))  # make sure the table exists
            inserted, updated, unchanged = upsert_foods(cursor, df)

    LOGGER.info("Inserted: %s | Updated: %s | Unchanged: %s", inserted, updated, unchanged)


with DAG(
    "scrape_food_data",
    start_date=datetime(2026, 12, 1),
    schedule="@daily",  # food composition tables rarely change
    catchup=False,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=5)},
    tags=["nutricare", "scraping"],
) as dag:

    scrape_task = PythonOperator(
        task_id="scrape_panganku",
        python_callable=scrape_foods,
        execution_timeout=timedelta(hours=3),
    )

    clean_task = PythonOperator(
        task_id="clean_data",
        python_callable=clean_foods,
    )

    validate_task = PythonOperator(
        task_id="validate_data",
        python_callable=validate_foods,
        retries=0,  # a failed validation will not fix itself on retry
    )

    load_task = PythonOperator(
        task_id="load_to_postgres",
        python_callable=load_to_postgres,
    )

    scrape_task >> clean_task >> validate_task >> load_task