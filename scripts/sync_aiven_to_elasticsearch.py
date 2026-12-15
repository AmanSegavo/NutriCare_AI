"""Read-only snapshot sync of application tables from PostgreSQL to Elasticsearch."""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import re
import time
import uuid
from datetime import date, datetime, time as datetime_time
from decimal import Decimal
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

import psycopg
from psycopg import sql
from psycopg.rows import dict_row


LOGGER = logging.getLogger("nutricare.elasticsearch_sync")
APPLICATION_TABLES = frozenset(
    {"app_users", "foods", "meal_entries", "user_profiles"}
)
SENSITIVE_COLUMN_MARKERS = (
    "password",
    "secret",
    "api_key",
    "access_token",
    "refresh_token",
    "auth_token",
    "credential",
)
BATCH_SIZE = 300
DATA_VIEW_PATTERN = "nutricare-*"
DATA_VIEW_NAME = "NutriCare Aiven tables"


def safe_columns(columns: list[str]) -> list[str]:
    return [
        column
        for column in columns
        if not any(marker in column.casefold() for marker in SENSITIVE_COLUMN_MARKERS)
    ]


def json_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime, datetime_time)):
        return value.isoformat()
    if isinstance(value, bytes):
        return base64.b64encode(value).decode("ascii")
    if isinstance(value, uuid.UUID):
        return str(value)
    raise TypeError(f"Unsupported database value type: {type(value).__name__}")


def document_id(
    row: dict[str, Any],
    primary_keys: list[str],
    row_number: int,
) -> str:
    identity = (
        {key: row[key] for key in primary_keys}
        if primary_keys
        else {"row": row, "row_number": row_number}
    )
    serialized = json.dumps(
        identity,
        default=json_value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _request(
    base_url: str,
    method: str,
    path: str,
    body: dict[str, Any] | list[dict[str, Any]] | None = None,
    *,
    kibana: bool = False,
    allow_not_found: bool = False,
) -> dict[str, Any] | None:
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if kibana:
        headers["kbn-xsrf"] = "true"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = Request(
        f"{base_url.rstrip('/')}{path}",
        data=data,
        headers=headers,
        method=method,
    )
    try:
        with urlopen(request, timeout=30) as response:
            payload = response.read()
    except HTTPError as error:
        if allow_not_found and error.code == 404:
            return None
        raise RuntimeError(
            f"{method} {path} failed with HTTP {error.code}."
        ) from error
    except (URLError, TimeoutError, OSError) as error:
        raise RuntimeError(f"{method} {path} could not reach its service.") from error

    if not payload:
        return {}
    try:
        result = json.loads(payload)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"{method} {path} returned invalid JSON.") from error
    if not isinstance(result, dict):
        raise RuntimeError(f"{method} {path} returned an unexpected response.")
    return result


def _table_names(connection: psycopg.Connection) -> list[tuple[str, str]]:
    rows = connection.execute(
        """
        SELECT table_schema, table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
          AND table_type = 'BASE TABLE'
          AND table_name = ANY(%s)
        ORDER BY table_schema, table_name
        """,
        (sorted(APPLICATION_TABLES),),
    ).fetchall()
    return [(row[0], row[1]) for row in rows]


def _table_columns(
    connection: psycopg.Connection,
    schema: str,
    table: str,
) -> tuple[list[str], list[str]]:
    columns = [
        row[0]
        for row in connection.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = %s AND table_name = %s
            ORDER BY ordinal_position
            """,
            (schema, table),
        ).fetchall()
    ]
    primary_keys = [
        row[0]
        for row in connection.execute(
            """
            SELECT kcu.column_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
              ON kcu.constraint_schema = tc.constraint_schema
             AND kcu.constraint_name = tc.constraint_name
             AND kcu.table_schema = tc.table_schema
             AND kcu.table_name = tc.table_name
            WHERE tc.constraint_type = 'PRIMARY KEY'
              AND tc.table_schema = %s AND tc.table_name = %s
            ORDER BY kcu.ordinal_position
            """,
            (schema, table),
        ).fetchall()
    ]
    return safe_columns(columns), primary_keys


def _post_bulk(
    elasticsearch_url: str,
    index_name: str,
    rows: list[dict[str, Any]],
    primary_keys: list[str],
    first_row_number: int,
) -> None:
    lines: list[str] = []
    for offset, row in enumerate(rows):
        doc_id = document_id(row, primary_keys, first_row_number + offset)
        lines.append(
            json.dumps(
                {"index": {"_index": index_name, "_id": doc_id}},
                separators=(",", ":"),
            )
        )
        lines.append(
            json.dumps(
                row,
                default=json_value,
                ensure_ascii=False,
                separators=(",", ":"),
            )
        )
    body = ("\n".join(lines) + "\n").encode("utf-8")
    request = Request(
        f"{elasticsearch_url.rstrip('/')}/_bulk?refresh=wait_for",
        data=body,
        headers={"Content-Type": "application/x-ndjson"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=60) as response:
            result = json.loads(response.read())
    except HTTPError as error:
        raise RuntimeError(
            f"Elasticsearch bulk indexing failed with HTTP {error.code}."
        ) from error
    except (URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
        raise RuntimeError("Elasticsearch bulk indexing request failed.") from error
    if result.get("errors"):
        raise RuntimeError(f"Elasticsearch rejected documents for {index_name}.")


def _sync_table(
    connection: psycopg.Connection,
    elasticsearch_url: str,
    schema: str,
    table: str,
) -> int:
    columns, primary_keys = _table_columns(connection, schema, table)
    if not columns:
        LOGGER.info("Skipping %s.%s because it has no indexable columns.", schema, table)
        return 0

    alias = re.sub(r"[^a-z0-9_-]+", "-", f"nutricare-{schema}-{table}".casefold())
    stage_index = f"{alias}-snapshot-{uuid.uuid4().hex}"
    completed = False
    try:
        _request(
            elasticsearch_url,
            "PUT",
            f"/{quote(stage_index, safe='-_')}?wait_for_active_shards=0",
            {
                "settings": {
                    "number_of_shards": 1,
                    "number_of_replicas": 0,
                },
                "mappings": {"dynamic": True},
            },
        )
        selected = sql.SQL(", ").join(sql.Identifier(column) for column in columns)
        query = sql.SQL("SELECT {} FROM {}.{}").format(
            selected,
            sql.Identifier(schema),
            sql.Identifier(table),
        )
        if primary_keys:
            ordering = sql.SQL(", ").join(
                sql.Identifier(column) for column in primary_keys
            )
            query += sql.SQL(" ORDER BY {}").format(ordering)

        row_number = 0
        with connection.cursor(
            name=f"nutricare_sync_{uuid.uuid4().hex}",
            row_factory=dict_row,
        ) as cursor:
            cursor.execute(query)
            while rows := cursor.fetchmany(BATCH_SIZE):
                _post_bulk(
                    elasticsearch_url,
                    stage_index,
                    rows,
                    primary_keys,
                    row_number,
                )
                row_number += len(rows)

        old_aliases = _request(
            elasticsearch_url,
            "GET",
            f"/_alias/{quote(alias, safe='-_')}",
            allow_not_found=True,
        )
        actions: list[dict[str, Any]] = [
            {"add": {"index": stage_index, "alias": alias, "is_write_index": True}}
        ]
        if old_aliases:
            actions = [
                {"remove": {"index": old_index, "alias": alias}}
                for old_index in old_aliases
            ] + actions
        _request(elasticsearch_url, "POST", "/_aliases", {"actions": actions})
        completed = True

        for old_index in old_aliases or []:
            _request(
                elasticsearch_url,
                "DELETE",
                f"/{quote(old_index, safe='-_')}",
                allow_not_found=True,
            )
        LOGGER.info("Indexed %d rows from %s.%s.", row_number, schema, table)
        return row_number
    finally:
        if not completed:
            try:
                _request(
                    elasticsearch_url,
                    "DELETE",
                    f"/{quote(stage_index, safe='-_')}",
                    allow_not_found=True,
                )
            except RuntimeError as error:
                LOGGER.warning("Could not clean staging index %s: %s", stage_index, error)


def _ensure_data_view(kibana_url: str) -> None:
    response = _request(
        kibana_url,
        "GET",
        "/api/data_views",
        kibana=True,
    )
    existing_views = (response or {}).get("data_view", [])
    if any(view.get("title") == DATA_VIEW_PATTERN for view in existing_views):
        return
    _request(
        kibana_url,
        "POST",
        "/api/data_views/data_view",
        {
            "data_view": {
                "title": DATA_VIEW_PATTERN,
                "name": DATA_VIEW_NAME,
            }
        },
        kibana=True,
    )
    LOGGER.info("Created Kibana data view %s.", DATA_VIEW_PATTERN)


def sync_once(
    database_url: str,
    elasticsearch_url: str,
    kibana_url: str,
) -> None:
    with psycopg.connect(database_url, connect_timeout=15) as connection:
        connection.execute(
            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
        )
        tables = _table_names(connection)
        if not tables:
            raise RuntimeError("No application tables were found in PostgreSQL public schema.")
        for schema, table in tables:
            _sync_table(connection, elasticsearch_url, schema, table)
    _ensure_data_view(kibana_url)


def main() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is required for the Aiven sync service.")
    elasticsearch_url = os.getenv("ELASTICSEARCH_URL", "http://elasticsearch:9200")
    kibana_url = os.getenv("KIBANA_URL", "http://kibana:5601")
    interval = int(os.getenv("ELASTICSEARCH_SYNC_INTERVAL_SECONDS", "900"))
    if interval < 60:
        raise ValueError("ELASTICSEARCH_SYNC_INTERVAL_SECONDS must be at least 60.")

    while True:
        sync_once(database_url, elasticsearch_url, kibana_url)
        time.sleep(interval)


if __name__ == "__main__":
    main()
