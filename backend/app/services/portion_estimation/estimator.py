"""Estimate portion nutrients from the food row's reference weight."""

import numpy as np
import pandas as pd


NUTRIENT_COLUMNS = [
    "energy_kcal",
    "total_protein_g",
    "fat_g",
    "carbohydrate_g",
    "fiber_g",
]


def calculate_item_nutrition(foods_row: dict, portion_grams: float) -> dict:
    """Scale food-row nutrient values to the actual portion weight in grams."""
    if portion_grams < 0:
        raise ValueError("portion_grams cannot be negative.")

    basis_amount_g = float(foods_row.get("basis_amount_g", 100.0))
    if basis_amount_g <= 0:
        raise ValueError("basis_amount_g must be greater than zero.")

    scale = portion_grams / basis_amount_g
    scaled_nutrients = {
        col: float(np.round(float(foods_row.get(col, 0.0)) * scale, 2))
        for col in NUTRIENT_COLUMNS
    }

    return {
        "food_name": foods_row.get("food_name", foods_row.get("nama_pangan", "Unknown")),
        "portion_grams": float(np.round(portion_grams, 2)),
        **scaled_nutrients,
    }


def estimate_meal_nutrition(matched_ingredients: list[dict]) -> dict:
    """Aggregate nutrient totals across all matched ingredients in a meal.

    Args:
        matched_ingredients: List of dicts, each containing:
            - 'foods_row': food dict whose nutrients are per 'basis_amount_g'
            - 'portion_grams': float estimated or user-edited weight in grams
    """
    if not matched_ingredients:
        empty_totals = {col: 0.0 for col in NUTRIENT_COLUMNS}
        return {
            "items_df": pd.DataFrame(columns=["food_name", "portion_grams", *NUTRIENT_COLUMNS]),
            "totals": empty_totals,
        }

    item_records = [
        calculate_item_nutrition(
            foods_row=item["foods_row"],
            portion_grams=item["portion_grams"],
        )
        for item in matched_ingredients
    ]

    items_df = pd.DataFrame(item_records)
    totals = {
        col: float(np.round(items_df[col].sum(), 2))
        for col in NUTRIENT_COLUMNS
    }

    return {
        "items_df": items_df,
        "totals": totals,
    }
