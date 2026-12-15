"""
NutriCare AI
DAG: Daily Nutrition Analytics

Pipeline:
PostgreSQL Aiven -> Daily Aggregation -> Elasticsearch -> Kibana
"""

from datetime import datetime, timezone, timedelta
import json
import logging
import os

from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

import psycopg

from airflow import DAG
from airflow.operators.empty import EmptyOperator
from airflow.operators.python import PythonOperator


# ============================================================
# CONFIGURATION
# ============================================================

LOGGER = logging.getLogger(__name__)

ELASTICSEARCH_URL = os.getenv(
    "ELASTICSEARCH_URL",
    "http://elasticsearch:9200"
).rstrip("/")

DATABASE_URL = os.getenv("DATABASE_URL")

INDEX_PREFIX = "nutricare-daily-nutrition-analytics"


# ============================================================
# ELASTICSEARCH FUNCTIONS
# ============================================================

def elasticsearch_request(method, url, body=None):

    headers = {
        "Accept": "application/json"
    }

    payload = None

    if body is not None:
        headers["Content-Type"] = "application/json"
        payload = json.dumps(body).encode("utf-8")

    request = Request(
        url=url,
        data=payload,
        headers=headers,
        method=method
    )

    try:
        with urlopen(request, timeout=60) as response:
            raw = response.read()

            if not raw:
                return {}

            return json.loads(raw)

    except HTTPError as error:

        detail = error.read().decode(
            "utf-8",
            errors="replace"
        )

        raise RuntimeError(
            f"Elasticsearch HTTP {error.code}: {detail}"
        ) from error

    except (URLError, TimeoutError, OSError) as error:

        raise RuntimeError(
            "Unable to connect to Elasticsearch."
        ) from error


def ensure_index(index_name):

    url = f"{ELASTICSEARCH_URL}/{index_name}"

    request = Request(
        url=url,
        method="HEAD"
    )

    try:

        with urlopen(request, timeout=15):
            LOGGER.info("Index %s already exists.", index_name)
            return

    except HTTPError as error:

        if error.code != 404:
            raise RuntimeError(
                f"Unable to check index: HTTP {error.code}"
            ) from error

    except (URLError, TimeoutError, OSError) as error:

        raise RuntimeError(
            "Unable to connect to Elasticsearch."
        ) from error

    mapping = {
        "settings": {
            "number_of_shards": 1,
            "number_of_replicas": 0
        },
        "mappings": {
            "properties": {
                "user_id": {
                    "type": "long"
                },
                "entry_date": {
                    "type": "date"
                },
                "meal_entry_count": {
                    "type": "integer"
                },
                "unique_food_count": {
                    "type": "integer"
                },
                "total_energy_kcal": {
                    "type": "double"
                },
                "total_protein_g": {
                    "type": "double"
                },
                "total_fat_g": {
                    "type": "double"
                },
                "total_carbohydrate_g": {
                    "type": "double"
                },
                "total_fiber_g": {
                    "type": "double"
                },
                "meal_breakdown": {
                    "type": "object",
                    "dynamic": True
                },
                "processed_at": {
                    "type": "date"
                }
            }
        }
    }

    elasticsearch_request(
        "PUT",
        url,
        mapping
    )

    LOGGER.info("Created Elasticsearch index: %s", index_name)


# ============================================================
# DATA AGGREGATION
# ============================================================

def get_daily_nutrition_data(start_date, end_date):

    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not configured.")

    query = """
        WITH daily_totals AS (

            SELECT
                user_id,
                entry_date,

                COUNT(*)::INTEGER AS meal_entry_count,

                COUNT(DISTINCT food_code)::INTEGER
                    AS unique_food_count,

                SUM(energy_kcal)::DOUBLE PRECISION
                    AS total_energy_kcal,

                SUM(total_protein_g)::DOUBLE PRECISION
                    AS total_protein_g,

                SUM(fat_g)::DOUBLE PRECISION
                    AS total_fat_g,

                SUM(carbohydrate_g)::DOUBLE PRECISION
                    AS total_carbohydrate_g,

                SUM(fiber_g)::DOUBLE PRECISION
                    AS total_fiber_g

            FROM meal_entries

            WHERE entry_date >= %s
              AND entry_date < %s

            GROUP BY
                user_id,
                entry_date
        ),

        meal_totals AS (

            SELECT
                user_id,
                entry_date,
                meal_type,

                COUNT(*)::INTEGER AS entry_count,

                SUM(energy_kcal)::DOUBLE PRECISION
                    AS energy_kcal,

                SUM(total_protein_g)::DOUBLE PRECISION
                    AS protein_g,

                SUM(fat_g)::DOUBLE PRECISION
                    AS fat_g,

                SUM(carbohydrate_g)::DOUBLE PRECISION
                    AS carbohydrate_g,

                SUM(fiber_g)::DOUBLE PRECISION
                    AS fiber_g

            FROM meal_entries

            WHERE entry_date >= %s
              AND entry_date < %s

            GROUP BY
                user_id,
                entry_date,
                meal_type
        ),

        meal_breakdowns AS (

            SELECT
                user_id,
                entry_date,

                jsonb_object_agg(
                    meal_type,
                    jsonb_build_object(
                        'entry_count', entry_count,
                        'energy_kcal', energy_kcal,
                        'protein_g', protein_g,
                        'fat_g', fat_g,
                        'carbohydrate_g', carbohydrate_g,
                        'fiber_g', fiber_g
                    )
                ) AS meal_breakdown

            FROM meal_totals

            GROUP BY
                user_id,
                entry_date
        )

        SELECT
            d.user_id,
            d.entry_date,
            d.meal_entry_count,
            d.unique_food_count,
            d.total_energy_kcal,
            d.total_protein_g,
            d.total_fat_g,
            d.total_carbohydrate_g,
            d.total_fiber_g,

            COALESCE(
                b.meal_breakdown,
                '{}'::jsonb
            ) AS meal_breakdown

        FROM daily_totals d

        LEFT JOIN meal_breakdowns b
            ON d.user_id = b.user_id
            AND d.entry_date = b.entry_date

        ORDER BY
            d.entry_date,
            d.user_id;
    """

    with psycopg.connect(
        DATABASE_URL,
        connect_timeout=15
    ) as connection:

        connection.execute(
            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
        )

        rows = connection.execute(
            query,
            (
                start_date,
                end_date,
                start_date,
                end_date
            )
        ).fetchall()

    return rows


# ============================================================
# TRANSFORM DATA
# ============================================================

def transform_nutrition_data(rows):

    documents = []

    processed_at = datetime.now(
        timezone.utc
    ).isoformat()

    for row in rows:

        (
            user_id,
            entry_date,
            meal_entry_count,
            unique_food_count,
            total_energy_kcal,
            total_protein_g,
            total_fat_g,
            total_carbohydrate_g,
            total_fiber_g,
            meal_breakdown
        ) = row

        document = {
            "user_id": user_id,

            "entry_date": entry_date.isoformat(),

            "meal_entry_count": meal_entry_count,

            "unique_food_count": unique_food_count,

            "total_energy_kcal": total_energy_kcal,

            "total_protein_g": total_protein_g,

            "total_fat_g": total_fat_g,

            "total_carbohydrate_g": total_carbohydrate_g,

            "total_fiber_g": total_fiber_g,

            "meal_breakdown": meal_breakdown,

            "processed_at": processed_at
        }

        documents.append(document)

    return documents


# ============================================================
# LOAD DATA TO ELASTICSEARCH
# ============================================================

def load_to_elasticsearch(documents, index_name):

    if not documents:

        LOGGER.info(
            "No nutrition records found. Nothing to index."
        )

        return

    bulk_lines = []

    for document in documents:

        document_id = (
            f"{document['user_id']}-"
            f"{document['entry_date']}"
        )

        metadata = {
            "index": {
                "_index": index_name,
                "_id": document_id
            }
        }

        bulk_lines.append(
            json.dumps(metadata)
        )

        bulk_lines.append(
            json.dumps(
                document,
                ensure_ascii=False
            )
        )

    bulk_body = (
        "\n".join(bulk_lines) + "\n"
    ).encode("utf-8")

    request = Request(
        url=f"{ELASTICSEARCH_URL}/_bulk?refresh=wait_for",
        data=bulk_body,
        headers={
            "Content-Type": "application/x-ndjson"
        },
        method="POST"
    )

    try:

        with urlopen(request, timeout=60) as response:

            result = json.loads(
                response.read()
            )

    except (
        HTTPError,
        URLError,
        TimeoutError,
        OSError,
        json.JSONDecodeError
    ) as error:

        raise RuntimeError(
            "Failed to index nutrition analytics."
        ) from error

    if result.get("errors"):

        failures = [
            item
            for item in result.get("items", [])
            if item.get("index", {}).get("error")
        ][:5]

        raise RuntimeError(
            f"Elasticsearch indexing errors: {failures}"
        )

    LOGGER.info(
        "Successfully indexed %d documents into %s",
        len(documents),
        index_name
    )


# ============================================================
# MAIN PIPELINE
# ============================================================

def run_daily_nutrition_analytics(**context):

    data_interval_start = context["data_interval_start"]
    data_interval_end = context["data_interval_end"]

    start_date = data_interval_start.date()
    end_date = data_interval_end.date()

    index_name = (
        f"{INDEX_PREFIX}-"
        f"{start_date.strftime('%Y.%m.%d')}"
    )

    LOGGER.info(
        "Starting nutrition analytics for %s",
        start_date
    )

    # 1. Prepare Elasticsearch index
    ensure_index(index_name)

    # 2. Extract and aggregate data
    rows = get_daily_nutrition_data(
        start_date,
        end_date
    )

    LOGGER.info(
        "Extracted %d aggregated records.",
        len(rows)
    )

    # 3. Transform data
    documents = transform_nutrition_data(rows)

    # 4. Load data into Elasticsearch
    load_to_elasticsearch(
        documents,
        index_name
    )

    LOGGER.info(
        "Daily nutrition analytics completed successfully."
    )


# ============================================================
# AIRFLOW DAG
# ============================================================

default_args = {
    "owner": "nutricare",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5)
}


with DAG(

    dag_id="daily_nutrition_analytics",

    description=(
        "Daily nutrition aggregation from PostgreSQL "
        "to Elasticsearch for NutriCare analytics."
    ),

    start_date=datetime(2026, 12, 1),

    schedule="@daily",

    catchup=False,

    default_args=default_args,

    max_active_runs=1,

    tags=[
        "nutricare",
        "analytics",
        "nutrition",
        "elasticsearch"
    ],

    doc_md="""
    ### Daily Nutrition Analytics

    Pipeline:

    PostgreSQL Aiven
    -> Daily Aggregation
    -> Data Transformation
    -> Elasticsearch
    -> Kibana

    Analytics granularity: User / Day.
    """,

) as dag:

    start = EmptyOperator(
        task_id="start"
    )

    nutrition_analytics = PythonOperator(

        task_id="run_daily_nutrition_analytics",

        python_callable=run_daily_nutrition_analytics

    )

    end = EmptyOperator(
        task_id="end"
    )

    start >> nutrition_analytics >> end