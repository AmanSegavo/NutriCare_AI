from fastapi import APIRouter, HTTPException, status
from app.schemas.profile import UserProfileRequest
from app.core.nutrition_engine import calculate_nutrition_plan
import pandas as pd
import numpy as np

router = APIRouter()

def make_json_safe(obj):
    """Recursively convert numpy types and pandas DataFrames to native Python types."""
    if isinstance(obj, dict):
        return {k: make_json_safe(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [make_json_safe(v) for v in obj]
    elif isinstance(obj, pd.DataFrame):
        return make_json_safe(obj.to_dict(orient="records"))
    elif isinstance(obj, (np.integer, np.floating)):
        return obj.item()
    return obj

@router.post("/calculate", response_model=dict, status_code=status.HTTP_200_OK)
def calculate_user_nutrition(profile: UserProfileRequest):
    """
    Calculate daily nutrition requirements (BMR, TDEE, macros, meal breakdown) 
    based on the user's physical profile and activity level.
    """
    try:
        # Call the core logic provided by Putri
        result = calculate_nutrition_plan(
            weight_kg=profile.weight_kg,
            height_m=profile.height_m,
            activity_level=profile.activity_level,
            gender=profile.gender,
            age=profile.age
        )
        
        # Make the result JSON serializable
        safe_result = make_json_safe(result)
        return safe_result
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An unexpected error occurred: {str(e)}"
        )