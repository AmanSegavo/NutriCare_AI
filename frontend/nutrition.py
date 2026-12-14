"""Nutrition calculations shared by the frontend pages."""

from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from backend.app.core.nutrition_engine import calculate_nutrition_plan


def local_today() -> date:
    return datetime.now(ZoneInfo("Asia/Jakarta")).date()


def get_daily_targets(profile: dict[str, Any]) -> dict[str, float]:
    plan = calculate_nutrition_plan(
        weight_kg=float(profile["weight_kg"]),
        height_m=float(profile["height_m"]),
        activity_level=profile["activity_level"],
        gender=profile["gender"],
        age=int(profile["age"]),
    )
    return plan["daily_targets"]
