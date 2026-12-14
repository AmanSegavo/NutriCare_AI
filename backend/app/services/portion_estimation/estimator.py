"""Portion & Nutrient Estimator based on TKPI 100g reference values."""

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
    """Scale 100g TKPI nutrient values to the actual portion weight in grams.
    foods is the name of TKPI 2026 reference table in PostgreSQL """
    if portion_grams < 0:
        raise ValueError("portion_grams cannot be negative.")

    scale = portion_grams / 100.0
    scaled_nutrients = {
        col: float(np.round(float(foods_row.get(col, 0.0)) * scale, 2))
        for col in NUTRIENT_COLUMNS
    }

    return {
        "food_name": foods_row.get("nama_pangan", "Unknown"),
        "portion_grams": float(np.round(portion_grams, 2)),
        **scaled_nutrients,
    }


def estimate_meal_nutrition(matched_ingredients: list[dict]) -> dict:
    """Aggregate nutrient totals across all matched ingredients in a meal.

    Args:
        matched_ingredients: List of dicts, each containing:
            - 'foods_row': dict of 100g nutrient values from PostgreSQL TKPI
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
