"""
NutriCare AI — Streamlit

Run from the project root:
    streamlit run streamlit_app.py
    
"""

import streamlit as st
from backend.app.core.nutrition_engine import calculate_nutrition_plan

st.set_page_config(
    page_title="NutriCare AI",
    page_icon="🥗",
    layout="centered",
)

ACTIVITY_LABELS = {
    "sedentary": "Sedentary — Little or no exercise",
    "lightly_active": "Lightly Active — Light exercise 1-3 days/week",
    "moderately_active": "Moderately Active — Moderate exercise 3-5 days/week",
    "very_active": "Very Active — Very active 6-7 days/week",
    "extra_active": "Extra Active — Very hard physical job or twice-daily training (athlete)",
}

MEAL_DISPLAY_NAMES = {
    "breakfast": "Breakfast (25%)",
    "morning_snack": "Morning Snack (10%)",
    "lunch": "Lunch (30%)",
    "afternoon_snack": "Afternoon Snack (10%)",
    "dinner": "Dinner (25%)",
}


def main():
    st.title("🥗 NutriCare AI")
    st.caption("Daily Energy & Macronutrient Planner")

    with st.form("nutrition_input_form"):
        col1, col2 = st.columns(2)

        with col1:
            gender = st.selectbox(
                "Gender",
                options=["female", "male"],
                format_func=str.capitalize,
            )
            weight_kg = st.number_input(
                "Weight (kg)",
                min_value=20.0,
                max_value=250.0,
                value=60.0,
                step=0.5,
            )

        with col2:
            age = st.number_input(
                "Age (19–79 years)",
                min_value=19,
                max_value=79,
                value=27,
                step=1,
            )
            height_m = st.number_input(
                "Height (m)",
                min_value=0.50,
                max_value=3.00,
                value=1.65,
                step=0.01,
                format="%.2f",
            )

        activity_level = st.selectbox(
            "Activity Level",
            options=list(ACTIVITY_LABELS.keys()),
            index=2,
            format_func=lambda key: ACTIVITY_LABELS[key],
        )

        submitted = st.form_submit_button(
            "Calculate Daily Nutrition Plan",
            use_container_width=True,
        )

    if submitted:
        try:
            plan = calculate_nutrition_plan(
                weight_kg=float(weight_kg),
                height_m=float(height_m),
                activity_level=activity_level,
                gender=gender,
                age=int(age),
            )
        except ValueError as err:
            st.error(str(err))
            return

        st.divider()

        # 1. BMR & TDEE Summary
        st.subheader("1. Daily Energy Necessity")
        e1, e2, e3 = st.columns(3)
        e1.metric("BMR", f"{plan['bmr_kcal']:,.2f} kcal")
        e2.metric("Activity Factor", f"× {plan['activity_multiplier']}")
        e3.metric("Daily Target (TDEE)", f"{plan['tdee_kcal']:,.2f} kcal")

        # 2. Daily Macronutrient & Fiber Targets
        st.subheader("2. Daily Nutrient Targets")
        targets = plan["daily_targets"]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Carbohydrate (55%)", f"{targets['carbohydrate_g']} g")
        m2.metric("Protein (15%)", f"{targets['total_protein_g']} g")
        m3.metric("Fat (30%)", f"{targets['fat_g']} g")
        m4.metric("Fiber", f"{targets['fiber_g']} g")

        # 3. Meal Portion Breakdown Table
        st.subheader("3. Meal Portion Breakdown")
        meal_df = plan["meal_portions_df"].copy()
        meal_df["meal_time"] = meal_df["meal_time"].map(MEAL_DISPLAY_NAMES)
        meal_df = meal_df.drop(columns=["proportion"]).rename(
            columns={
                "meal_time": "Meal Time",
                "energy_kcal": "Energy (kcal)",
                "total_protein_g": "Protein (g)",
                "fat_g": "Fat (g)",
                "carbohydrate_g": "Carbs (g)",
                "fiber_g": "Fiber (g)",
            }
        )

        st.dataframe(meal_df, use_container_width=True, hide_index=True)

    st.divider()
    st.info(
        "**Medical Disclaimer:** The calculations and recommendations provided by this application "
        "are for informational and educational purposes only. This is not a medical diagnosis "
        "or clinical advice. Please consult to a qualified healthcare professional for personalized medical guidance."
    )


if __name__ == "__main__":
    main()
