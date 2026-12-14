import pytest

from backend.app.services.portion_estimation.estimator import calculate_item_nutrition


def test_calculate_item_nutrition_uses_food_table_name_and_basis():
    foods_row = {
        "food_name": "Tempe",
        "basis_amount_g": 50,
        "energy_kcal": 100,
        "total_protein_g": 10,
    }

    result = calculate_item_nutrition(foods_row, portion_grams=100)

    assert result["food_name"] == "Tempe"
    assert result["energy_kcal"] == 200
    assert result["total_protein_g"] == 20


def test_calculate_item_nutrition_defaults_missing_basis_to_100g():
    result = calculate_item_nutrition(
        {"nama_pangan": "Tempe", "energy_kcal": 100},
        portion_grams=50,
    )

    assert result["food_name"] == "Tempe"
    assert result["energy_kcal"] == 50


def test_calculate_item_nutrition_rejects_non_positive_basis():
    with pytest.raises(ValueError, match="basis_amount_g"):
        calculate_item_nutrition({"basis_amount_g": 0}, portion_grams=50)
