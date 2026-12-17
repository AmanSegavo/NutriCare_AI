"""Indonesian labels for meal times, shared by every page."""

MEAL_LABELS = {
    "breakfast": "Sarapan",
    "lunch": "Makan siang",
    "dinner": "Makan malam",
    "afternoon_snack": "Camilan",
}


def meal_label(meal_type: str) -> str:
    """Return the Indonesian label for a stored meal type."""
    return MEAL_LABELS.get(meal_type, meal_type.replace("_", " ").capitalize())
