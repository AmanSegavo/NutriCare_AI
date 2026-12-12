# NutriCare AI — API Documentation

**Version:** 0.1
**Status:** Draft
**Base URL (local):** `http://localhost:8000/api/v1`

---

## 1. Conventions

- Requests and responses use JSON.
- Identifiers are UUIDs.
- Timestamps use ISO 8601 with an offset, for example `2026-12-12T07:30:00+07:00`.
- Daily filters (`date=YYYY-MM-DD`) follow the user's `timezone_name` (default `Asia/Jakarta`).
- Nutrient values are JSON numbers. `null` means **unavailable**, not zero.
- All endpoints except `/auth/*` require `Authorization: Bearer <token>`.
- The user is identified from the token. Clients never send `user_id`.

> **Assumption:** authentication is still an open design decision. This draft assumes email and password with a bearer token.

## 2. Endpoint Overview

| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/register` | Create an account |
| POST | `/auth/login` | Get an access token |
| POST, GET, PUT | `/profile` | Manage the user profile |
| POST, GET | `/nutrition/targets` | Manage daily targets |
| GET | `/foods` | Search foods |
| GET | `/foods/{food_id}` | Food detail and nutrition profiles |
| POST, GET | `/consumptions` | Log and list consumed food |
| PATCH, DELETE | `/consumptions/{consumption_id}` | Correct or remove a record |
| GET | `/nutrition/daily-summary` | Daily intake compared with target |

---

## 3. Authentication

### POST `/auth/register`

```json
{ "email": "user@example.com", "password": "a-strong-password" }
```

`201 Created`

```json
{ "user_id": "7b0f6c1e-2a44-4f0e-9c59-1d2f3a4b5c6d", "email": "user@example.com" }
```

Errors: `409` email already registered, `422` invalid input.

### POST `/auth/login`

The request body is the same as for registration.

`200 OK`

```json
{ "access_token": "<token>", "token_type": "bearer", "expires_in": 3600 }
```

Errors: `401` wrong email or password.

---

## 4. Profile

### POST `/profile`

All fields are optional.

```json
{
  "date_of_birth": "2000-05-14",
  "gender": "male",
  "height_cm": 170,
  "current_weight_kg": 65,
  "activity_level": "moderate",
  "nutrition_goal": "maintain_weight",
  "dietary_preference": null,
  "timezone_name": "Asia/Jakarta"
}
```

`201 Created` returns the same fields plus `profile_id`, `created_at`, and `updated_at`.

| Field | Allowed values |
|---|---|
| `activity_level` | `sedentary`, `light`, `moderate`, `high`, `very_high` |
| `nutrition_goal` | `maintain_weight`, `weight_loss`, `weight_gain`, `general_monitoring`, `other` |

Errors: `409` profile already exists.

### GET `/profile`

`200 OK` returns the profile. `404` if it has not been created.

### PUT `/profile`

Replaces the profile. The body is the same as for POST. `200 OK`.

---

## 5. Nutrition Targets

### POST `/nutrition/targets`

```json
{
  "calories_kcal": 2000,
  "carbohydrates_g": 300,
  "fiber_g": 30,
  "fat_g": 65,
  "target_source": "user_input",
  "source_note": null,
  "effective_from": "2026-12-12",
  "effective_until": null
}
```

`201 Created` returns the target with `target_id`.

Rules:

- At least one of the four targets is required, and each given value must be greater than 0.
- `target_source` accepts `user_input` or `professional_recommendation`. `system_estimate` is reserved for server-side calculation.
- `effective_until` must not be earlier than `effective_from`.
- If the previous target is open-ended and starts earlier, it is closed on the day before the new `effective_from`. Any other overlap returns `409`.

### GET `/nutrition/targets?date=2026-12-12`

`200 OK` returns `{ "items": [ ... ] }`. With `date`, only the target effective on that day is included.

---

## 6. Foods

### GET `/foods?q=nasi&page=1&limit=20`

Optional filter: `category_id`. Maximum `limit` is 100.

```json
{
  "items": [
    {
      "food_id": "3c9a1f52-8d10-4b7e-a1c4-5e6f7a8b9c0d",
      "food_name": "Nasi putih",
      "category_id": null,
      "preparation_method": "steamed"
    }
  ],
  "page": 1,
  "limit": 20,
  "total": 1
}
```

### GET `/foods/{food_id}`

The values below are illustrative, not reference data.

```json
{
  "food_id": "3c9a1f52-8d10-4b7e-a1c4-5e6f7a8b9c0d",
  "food_name": "Nasi putih",
  "nutrition_profiles": [
    {
      "nutrition_profile_id": "9e8d7c6b-5a49-4837-a615-0f1e2d3c4b5a",
      "basis_amount_g": 100,
      "calories_kcal": 180,
      "carbohydrates_g": 39.8,
      "fiber_g": 0.2,
      "fat_g": 0.3,
      "source_name": "TKPI",
      "quality_status": "validated"
    }
  ]
}
```

Errors: `404` food not found.

---

## 7. Food Consumption

### POST `/consumptions`

```json
{
  "food_id": "3c9a1f52-8d10-4b7e-a1c4-5e6f7a8b9c0d",
  "nutrition_profile_id": "9e8d7c6b-5a49-4837-a615-0f1e2d3c4b5a",
  "meal_type": "breakfast",
  "consumed_at": "2026-12-12T07:30:00+07:00",
  "quantity_grams": 150,
  "portion_method": "manual_weight",
  "input_method": "manual",
  "notes": null
}
```

`201 Created`

```json
{
  "consumption_id": "1a2b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d",
  "food_name": "Nasi putih",
  "quantity_grams": 150,
  "intake": {
    "calories_kcal": 270,
    "carbohydrates_g": 59.7,
    "fiber_g": 0.3,
    "fat_g": 0.45
  }
}
```

The Nutrition Engine calculates each value as `value per basis × quantity_grams ÷ basis_amount_g`. The consumption and intake records are saved in one transaction.

| Field | Allowed values |
|---|---|
| `meal_type` | `breakfast`, `lunch`, `dinner`, `snack`, `other` |
| `portion_method` | `manual_weight`, `standard_serving`, `vision_estimate`, `user_confirmed` |
| `input_method` | `image`, `manual` |

Errors: `404` food or profile not found, `422` invalid value or the profile does not belong to the food.

### GET `/consumptions?date=2026-12-12`

`200 OK` returns `{ "items": [ ... ] }`, each item shaped like the POST response plus `meal_type` and `consumed_at`.

### PATCH `/consumptions/{consumption_id}`

Send only the fields to change. Intake is recalculated.

```json
{ "quantity_grams": 200 }
```

`200 OK` returns the updated record.

### DELETE `/consumptions/{consumption_id}`

`204 No Content`. The related intake record is removed too.

For both endpoints, a record that is missing or owned by another user returns `404`.

---

## 8. Daily Summary

### GET `/nutrition/daily-summary?date=2026-12-12`

```json
{
  "date": "2026-12-12",
  "nutrients": {
    "calories_kcal": { "consumed": 270, "target": 2000, "remaining": 1730, "percentage": 13.5, "missing_items": 0 },
    "carbohydrates_g": { "consumed": 59.7, "target": 300, "remaining": 240.3, "percentage": 19.9, "missing_items": 0 },
    "fiber_g": { "consumed": 0.3, "target": 30, "remaining": 29.7, "percentage": 1.0, "missing_items": 0 },
    "fat_g": { "consumed": 0.45, "target": 65, "remaining": 64.55, "percentage": 0.7, "missing_items": 0 }
  }
}
```

- `missing_items` counts records without a value for that nutrient, so the total may be understated.
- If there is no target, `target`, `remaining`, and `percentage` are `null`.
- `remaining` is negative when intake exceeds the target.
- A day without records returns `consumed: 0`.

---

## 9. Error Format

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "quantity_grams must be greater than 0",
    "details": []
  }
}
```

| Status | Meaning |
|---|---|
| 401 | Missing or invalid token, or wrong credentials |
| 404 | Resource not found |
| 409 | Conflict with existing data |
| 422 | Validation failed |
| 500 | Unexpected server error |

FastAPI uses a different error shape by default, so this format needs custom exception handlers.

---

## 10. Planned (After MVP)

| Method | Path | Purpose |
|---|---|---|
| POST | `/foods/recognitions` | Upload a food image for identification |
| PATCH | `/foods/recognitions/{recognition_id}/items/{item_id}` | Confirm or correct a result |
| POST, GET | `/consultations` | Start and list consultations |
| POST, GET | `/consultations/{consultation_id}/messages` | Chat with the AI Nutrition Assistant |

Request and response details will be added when these features are implemented.