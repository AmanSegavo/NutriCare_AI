from pydantic import BaseModel, Field
from typing import Literal

class UserProfileRequest(BaseModel):
    weight_kg: float = Field(
        ..., 
        gt=0, 
        description="Body weight in kilograms (e.g., 70.5)"
    )
    height_m: float = Field(
        ..., 
        gt=0, 
        le=3.0, 
        description="Body height in meters (e.g., 1.75)"
    )
    age: int = Field(
        ..., 
        ge=19, 
        le=79, 
        description="Age in years (validated for 19-79)"
    )
    gender: Literal["male", "female", "m", "f"] = Field(
        ..., 
        description="Gender (male/female)"
    )
    activity_level: Literal[
        "sedentary", 
        "lightly_active", 
        "moderately_active", 
        "very_active", 
        "extra_active"
    ] = Field(
        ..., 
        description="Physical activity level"
    )
