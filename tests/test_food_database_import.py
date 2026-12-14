import pytest

from scripts import import_food_database


def test_importer_uses_managed_database_url(monkeypatch):
    expected_url = "postgresql://managed.example/nutricare"
    monkeypatch.setenv("DATABASE_URL", expected_url)
    connect_args = {}

    def fake_connect(database_url, connect_timeout):
        connect_args["database_url"] = database_url
        connect_args["connect_timeout"] = connect_timeout
        return "connection"

    monkeypatch.setattr(import_food_database.psycopg, "connect", fake_connect)

    connection = import_food_database.connect_database()

    assert connection == "connection"
    assert connect_args == {
        "database_url": expected_url,
        "connect_timeout": 5,
    }


def test_importer_reports_unreachable_managed_database(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://managed.example/nutricare")

    def fail_connect(*args, **kwargs):
        raise import_food_database.psycopg.OperationalError("unavailable")

    monkeypatch.setattr(import_food_database.psycopg, "connect", fail_connect)

    with pytest.raises(SystemExit, match="managed PostgreSQL"):
        import_food_database.connect_database()
