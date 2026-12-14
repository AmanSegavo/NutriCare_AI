"""Nutrition & Energy Calculation Engine for NutriCare AI.

Designed to be imported into Streamlit or backend APIs:
    from backend.app.services.nutrition_engine import calculate_nutrition_plan
"""

import numpy as np
import pandas as pd


ACTIVITY_LEVEL_MULTIPLIERS = {
    "sedentary": 1.2,               # Little or never exercise
    "lightly_active": 1.375,        # Light exercise 1-3 days/week
    "moderately_active": 1.55,      # Moderate exercise 3-5 days/week
    "very_active": 1.725,           # Very active 6-7 days/week
    "extra_active": 1.9,            # Very hard physical job or twice-daily training (athlete)
}

# Meal energy and nutrient distribution
MEAL_PROPORTIONS = {
    "breakfast": 0.25,        # 25%
    "morning_snack": 0.10,    # 10%
    "lunch": 0.30,            # 30%
    "afternoon_snack": 0.10,  # 10%
    "dinner": 0.25,           # 25%
}

# Balanced macronutrient distribution (AMDR / Kemenkes AKG standards):
# - Carbohydrate : 55% of total energy (4 kcal/g)
# - Protein      : 15% of total energy (4 kcal/g)
# - Fat          : 30% of total energy (9 kcal/g)
# - Fiber        : 14 g per 1,000 kcal
MACRO_RATIOS = {
    "carbohydrate": 0.55,
    "protein": 0.15,
    "fat": 0.30,
}


def calculate_bmr(
    weight_kg: float,
    height_m: float,
    age: int,
    gender: str,
) -> float:
    """Calculate Basal Metabolic Rate (kcal/day) using the Mifflin-St Jeor equation.

    Valid for adults aged 19 to 79 years.
    """
    if weight_kg <= 0:
        raise ValueError("weight_kg must be greater than 0.")
    if height_m <= 0 or height_m > 3.0:
        raise ValueError("height_m must be in meters (e.g., 1.65) and between 0 and 3.0.")
    if age < 19 or age > 79:
        raise ValueError(
            "The Mifflin-St Jeor equation is only validated for adults aged 19 to 79 years."
        )

    gender_clean = gender.strip().lower()
    if gender_clean in {"male", "m"}:
        gender_offset = 5.0
    elif gender_clean in {"female", "f"}:
        gender_offset = -161.0
    else:
        raise ValueError(f"Invalid gender '{gender}'. Expected 'male' or 'female'.")

    height_cm = height_m * 100.0
    bmr = (10.0 * weight_kg) + (6.25 * height_cm) - (5.0 * age) + gender_offset

    return float(np.round(bmr, 2))


def calculate_nutrition_plan(
    weight_kg: float,
    height_m: float,
    activity_level: str,
    gender: str,
    age: int,
) -> dict:
    """Compute BMR, TDEE, daily nutrient targets, and meal portion breakdowns."""
    activity_clean = activity_level.strip().lower()
    if activity_clean not in ACTIVITY_LEVEL_MULTIPLIERS:
        raise ValueError(
            f"Invalid activity_level '{activity_level}'. "
            f"Valid options: {list(ACTIVITY_LEVEL_MULTIPLIERS.keys())}"
        )

    # 1. Calculate BMR & TDEE
    bmr_kcal = calculate_bmr(weight_kg, height_m, age, gender)
    multiplier = ACTIVITY_LEVEL_MULTIPLIERS[activity_clean]
    tdee_kcal = float(np.round(bmr_kcal * multiplier, 2))

    # 2. Calculate daily macronutrient & fiber targets (aligned with PostgreSQL `foods` columns)
    daily_targets = {
        "energy_kcal": tdee_kcal,
        "total_protein_g": float(np.round((tdee_kcal * MACRO_RATIOS["protein"]) / 4.0, 2)),
        "fat_g": float(np.round((tdee_kcal * MACRO_RATIOS["fat"]) / 9.0, 2)),
        "carbohydrate_g": float(np.round((tdee_kcal * MACRO_RATIOS["carbohydrate"]) / 4.0, 2)),
        "fiber_g": float(np.round((tdee_kcal / 1000.0) * 14.0, 2)),
    }

    # 3. Build meal-by-meal portion table
    meal_rows = []
    for meal_name, ratio in MEAL_PROPORTIONS.items():
        meal_rows.append(
            {
                "meal_time": meal_name,
                "proportion": ratio,
                "energy_kcal": np.round(daily_targets["energy_kcal"] * ratio, 2),
                "total_protein_g": np.round(daily_targets["total_protein_g"] * ratio, 2),
                "fat_g": np.round(daily_targets["fat_g"] * ratio, 2),
                "carbohydrate_g": np.round(daily_targets["carbohydrate_g"] * ratio, 2),
                "fiber_g": np.round(daily_targets["fiber_g"] * ratio, 2),
            }
        )

    meal_df = pd.DataFrame(meal_rows)

    return {
        "bmr_kcal": bmr_kcal,
        "tdee_kcal": tdee_kcal,
        "activity_multiplier": multiplier,
        "daily_targets": daily_targets,
        "meal_portions_df": meal_df,
        "meal_portions": meal_df.set_index("meal_time").to_dict(orient="index"),
    }


def run():
    """runner for streamlit deployment"""

    gender_options = {
        "1": "male",
        "2": "female",
    }

    print("Select gender:")
    for key, label in gender_options.items():
        print(f"  [{key}] {label.capitalize()}")

    while True:
        gender_choice = input("Choose option [1-2]: ").strip()
        if gender_choice in gender_options:
            gender = gender_options[gender_choice]
            break
        print(f"Invalid option '{gender_choice}'. Please enter 1 or 2.\n")

    while True:
        try:
            age = int(input("\nEnter age (19-79 years): ").strip())
            if 19 <= age <= 79:
                break
            print("Age must be between 19 and 79 years.")
        except ValueError:
            print("Invalid input. Please enter a whole number for age.")

    while True:
        try:
            weight_kg = float(input("Enter weight (kg): ").strip())
            if weight_kg > 0:
                break
            print("Weight must be greater than 0 kg.")
        except ValueError:
            print("Invalid input. Please enter a valid number for weight.")

    while True:
        try:
            height_m = float(input("Enter height (meters, e.g., 1.65): ").strip())
            if 0 < height_m <= 3.0:
                break
            print("Height must be in meters between 0 and 3.0 (e.g., 1.65).")
        except ValueError:
            print("Invalid input. Please enter a valid number for height.")

    activity_options = {
        "1": ("sedentary", "Little or no exercise"),
        "2": ("lightly_active", "Light exercise 1-3 days/week"),
        "3": ("moderately_active", "Moderate exercise 3-5 days/week"),
        "4": ("very_active", "Very active 6-7 days/week"),
        "5": ("extra_active", "Very hard physical job or twice-daily training (athlete)"),
    }

    print("\nSelect activity level:")
    for key, (_, desc) in activity_options.items():
        print(f"  [{key}] {desc}")

    while True:
        choice = input("Choose option [1-5]: ").strip()
        if choice in activity_options:
            activity_level = activity_options[choice][0]
            break
        print(f"Invalid option '{choice}'. Please enter a number between 1 and 5.\n")

    result = calculate_nutrition_plan(
        weight_kg=weight_kg,
        height_m=height_m,
        activity_level=activity_level,
        gender=gender,
        age=age,
    )

    print(f"\nSelected Gender   : {gender}")
    print(f"Selected Activity : {activity_level}")
    print(f"BMR               : {result['bmr_kcal']} kcal")
    print(f"TDEE              : {result['tdee_kcal']} kcal")
    print("\nDaily Targets:")
    print(result["daily_targets"])
    print("\nMeal Portions Table:")
    print(result["meal_portions_df"].to_string(index=False))

if __name__ == "__main__":
    run()
