import numpy as np
import pytest

from frontend import database
from frontend.vision import rank_categories


def test_category_ranking_returns_highest_scores_with_matching_labels():
    predictions = rank_categories(
        np.array([0.14, 0.57, 0.29, 0.01]),
        ["Buah", "Serealia", "Sayur", "Susu"],
    )

    assert [item["label"] for item in predictions] == [
        "Serealia",
        "Sayur",
        "Buah",
    ]
    assert predictions[0]["score"] == pytest.approx(0.57)


def test_category_ranking_rejects_mismatched_metadata():
    with pytest.raises(ValueError, match="one value per food category"):
        rank_categories(np.array([0.8, 0.2]), ["Serealia"])


def test_search_foods_by_category_uses_parameterized_category(monkeypatch):
    class FakeConnection:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, query, parameters):
            self.query = query
            self.parameters = parameters
            return self

        def fetchall(self):
            return []

    connection = FakeConnection()
    monkeypatch.setattr(database, "_connect", lambda: connection)

    result = database.search_foods_by_category("Serealia", limit=12)

    assert result == []
    assert "WHERE food_category = %s" in connection.query
    assert connection.parameters == ("Serealia", 12)
