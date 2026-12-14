# NutriCare AI — Conceptual Model

**Project Name:** NutriCare AI  
**Document Type:** Conceptual Data Model  
**Version:** 0.1  
**Status:** Draft  
**Last Updated:** December 2026

---

# 1. Introduction

## 1.1 Purpose

This document defines the conceptual data model of NutriCare AI.

It describes the main business entities, their attributes, relationships, and interactions required to support personalized nutrition monitoring.

The conceptual model serves as a foundation for database design, backend development, and system architecture.

## 1.2 Conceptual Overview

NutriCare AI is designed to process food consumption information and transform it into nutritional insights based on individual user profiles and nutritional targets.

The system combines:

- User Profile Management
- Food Image Recognition
- Food Portion Estimation
- Food Nutrition Database
- Nutrition Calculation
- Daily Nutrition Tracking
- AI Nutrition Consultation

The system does not require users to upload Medical Check-Up documents.

Users can establish their nutritional targets through manual input or system-generated estimates based on their basic profile.

---

# 2. Core Business Entities

NutriCare AI consists of the following primary entities.

| No. | Entity | Description |
|---|---|---|
| 1 | User | Represents an application user. |
| 2 | User Profile | Stores basic personal information and lifestyle characteristics. |
| 3 | Nutrition Target | Stores the user's daily nutritional targets. |
| 4 | Food Item | Represents a food product or dish in the nutrition database. |
| 5 | Food Recognition | Stores food identification sessions and AI recognition results. |
| 6 | Food Consumption | Records food consumed by a user. |
| 7 | Food Portion | Represents the quantity or estimated weight of consumed food. |
| 8 | Nutrition Intake | Represents calculated nutritional values from consumed food. |
| 9 | Nutrition Consultation | Stores interactions between users and the AI Nutrition Assistant. |
| 10 | Daily Nutrition Summary | Represents aggregated daily nutritional consumption. |

---

# 3. Entity Definitions

## 3.1 User

**Purpose:** Represents an individual registered in NutriCare AI.

Main attributes:

| Attribute | Description |
|---|---|
| user_id | Unique user identifier |
| email | User email address |
| password_hash | Encrypted password representation |
| account_status | Account status |
| created_at | Registration timestamp |

## 3.2 User Profile

**Purpose:** Stores the personal characteristics required for nutrition monitoring and personalization.

Main attributes:

| Attribute | Description |
|---|---|
| profile_id | Unique profile identifier |
| user_id | Associated user |
| age | User age |
| gender | User gender |
| height_cm | Height in centimeters |
| weight_kg | Weight in kilograms |
| activity_level | Physical activity level |
| nutrition_goal | General nutrition objective |
| dietary_preference | Optional dietary preference |

Examples of nutrition goals:

- Maintain weight
- Weight loss
- Weight gain
- General nutrition monitoring

## 3.3 Nutrition Target

**Purpose:** Stores daily nutritional requirements or targets used to evaluate food consumption.

Main attributes:

| Attribute | Description |
|---|---|
| target_id | Unique target identifier |
| user_id | Associated user |
| daily_calories | Daily calorie target (kcal) |
| carbohydrates | Daily carbohydrate target (g) |
| fiber | Daily fiber target (g) |
| fat | Daily fat target (g) |
| target_source | Origin of the nutritional target |
| effective_date | Target activation date |
| expiration_date | Optional expiration date |
| created_at | Creation timestamp |

Possible target sources:

- User-entered target
- System-generated estimate
- Professional recommendation entered by the user

Users are not required to provide medical check-up documents.

Professional recommendations may be entered manually when users already have established nutritional targets.

## 3.4 Food Item

**Purpose:** Represents food information stored in the nutrition database.

Main attributes:

| Attribute | Description |
|---|---|
| food_id | Unique food identifier |
| food_name | Food name |
| food_category | Food category |
| description | Food description |
| calories_per_100g | Calories per 100 grams |
| carbohydrates_per_100g | Carbohydrates per 100 grams |
| fiber_per_100g | Fiber per 100 grams |
| fat_per_100g | Fat per 100 grams |
| data_source | Nutrition data reference |

The nutrition database should distinguish foods according to ingredients and preparation methods.

For example:

- Boiled chicken
- Fried chicken
- Grilled chicken

These foods may have different nutritional compositions.

## 3.5 Food Recognition

**Purpose:** Represents the food identification process performed using an AI Vision model.

Main attributes:

| Attribute | Description |
|---|---|
| recognition_id | Unique recognition identifier |
| user_id | Associated user |
| image_reference | Reference to uploaded image |
| model_provider | Vision model provider |
| recognition_status | Processing status |
| created_at | Recognition timestamp |

Recognition results may include multiple detected food items.

The identification output must be reviewed and confirmed by the user before being recorded as food consumption.

## 3.6 Food Consumption

**Purpose:** Records meals and food items consumed by users.

Main attributes:

| Attribute | Description |
|---|---|
| consumption_id | Unique consumption identifier |
| user_id | Associated user |
| food_id | Associated food item |
| recognition_id | Optional recognition reference |
| meal_type | Meal category |
| consumption_date | Consumption date |
| consumption_time | Consumption time |
| quantity_grams | Recorded food quantity |
| input_method | Image recognition or manual input |

Meal categories may include:

- Breakfast with 25% total daily calories;
- Lunch with 30% total daily calories;
- Dinner with 25% total daily calories;
- Snacks with 10% total daily calories;

## 3.7 Food Portion

**Purpose:** Represents the quantity and portion information associated with consumed food.

Main attributes:

| Attribute | Description |
|---|---|
| portion_id | Unique portion identifier |
| consumption_id | Associated food consumption |
| estimated_weight_g | Estimated food weight |
| confirmed_weight_g | User-confirmed weight |
| portion_method | Estimation method |
| confidence_level | Estimation confidence when available |

Possible estimation methods:

- Vision-based estimation
- Standard serving size
- Manual weight input
- User-adjusted estimation

The system should prioritize user-confirmed quantities when available.

## 3.8 Nutrition Intake

**Purpose:** Represents the nutritional values calculated from the consumed food.

Main attributes:

| Attribute | Description |
|---|---|
| intake_id | Unique intake identifier |
| consumption_id | Associated consumption record |
| calories | Calculated calories |
| carbohydrates | Calculated carbohydrates |
| fiber | Calculated fiber |
| fat | Calculated fat |
| calculation_timestamp | Calculation timestamp |

Nutrition values are calculated using food quantities and the nutritional composition stored in the Food Item database.

## 3.9 Nutrition Consultation

**Purpose:** Represents interactions between users and the AI Nutrition Assistant.

Main attributes:

| Attribute | Description |
|---|---|
| consultation_id | Unique consultation identifier |
| user_id | Associated user |
| conversation_date | Consultation date |
| user_message | User input |
| ai_response | AI-generated response |
| context_reference | Reference to relevant nutritional information |

The AI Agent uses relevant user profile information, nutritional targets, and consumption summaries to provide contextual explanations.

It must not replace qualified healthcare professionals or independently prescribe medical treatment.

## 3.10 Daily Nutrition Summary

**Purpose:** Represents aggregated nutritional consumption for a specific user and date.

Main attributes:

| Attribute | Description |
|---|---|
| summary_id | Unique summary identifier |
| user_id | Associated user |
| summary_date | Date of nutritional summary |
| total_calories | Total calorie intake |
| total_protein | Total protein intake |
| total_carbohydrates | Total carbohydrate intake |
| total_fiber | Total fiber intake |
| total_fat | Total fat intake |
| calorie_achievement | Percentage of calorie target achieved |
| carbohydrate_achievement | Percentage of carbohydrate target achieved |
| fiber_achievement | Percentage of fiber target achieved |
| fat_achievement | Percentage of fat target achieved |

Daily summaries are derived from individual food consumption records and the applicable nutrition targets.

---

# 4. Entity Relationships

The relationships between the main entities are described below.

| Parent Entity | Relationship | Child Entity |
|---|---|---|
| User | One-to-One | User Profile |
| User | One-to-Many | Nutrition Target |
| User | One-to-Many | Food Recognition |
| User | One-to-Many | Food Consumption |
| User | One-to-Many | Nutrition Consultation |
| User | One-to-Many | Daily Nutrition Summary |
| Food Recognition | One-to-Many | Food Consumption |
| Food Item | One-to-Many | Food Consumption |
| Food Consumption | One-to-One | Food Portion |
| Food Consumption | One-to-One | Nutrition Intake |

A user may have multiple nutrition targets over time, but only the applicable target should be used for a given consumption date.

---

# 5. Conceptual Entity Relationship Diagram

The following diagram illustrates the conceptual relationships.

```mermaid
erDiagram

    USER ||--|| USER_PROFILE : has
    USER ||--o{ NUTRITION_TARGET : establishes
    USER ||--o{ FOOD_RECOGNITION : performs
    USER ||--o{ FOOD_CONSUMPTION : records
    USER ||--o{ NUTRITION_CONSULTATION : participates
    USER ||--o{ DAILY_NUTRITION_SUMMARY : receives

    FOOD_RECOGNITION ||--o{ FOOD_CONSUMPTION : generates
    FOOD_ITEM ||--o{ FOOD_CONSUMPTION : identifies
    FOOD_CONSUMPTION ||--|| FOOD_PORTION : has
    FOOD_CONSUMPTION ||--|| NUTRITION_INTAKE : produces
```

Note: The diagram represents conceptual relationships. Actual database cardinality and implementation details may be refined during logical database design.

---

# 6. Core Business Logic

## 6.1 User Profiling

Users register and provide basic personal information.

The system uses this information to support personalized nutrition monitoring.

## 6.2 Nutrition Target Establishment

Users can establish nutrition targets through:

1. Manual target input.
2. System-generated estimation based on the user profile.
3. Manual entry of recommendations obtained from a qualified nutrition professional.

The system stores the source and validity period of each target.

## 6.3 Food Recognition

Users upload food images.

The Vision AI model identifies possible food items and returns structured recognition results.

Users review and confirm the identified foods.

## 6.4 Food Portion Estimation

The system estimates food quantities using available visual information or standard serving references.

Users may adjust the estimated weight before recording consumption.

## 6.5 Nutrition Calculation

The Nutrition Engine calculates nutritional values using the following formula:

For each nutrient:

\[
Nutrient\ Intake =
\frac{Food\ Weight\ (g)}{100}
\times Nutrient\ Value\ per\ 100g
\]

The calculation is applied independently to:

- Calories
- Protein (Total protein)
- Carbohydrates
- Fiber
- Fat

## 6.6 Daily Nutrition Tracking

The system aggregates nutritional values from all recorded food consumption during a given day.

The total is compared with the applicable nutrition target.

The achievement percentage is calculated as:

\[
Achievement(\%) =
\frac{Actual\ Intake}{Nutrition\ Target}
\times 100
\]

The remaining target is calculated as:

\[
Remaining =
Nutrition\ Target - Actual\ Intake
\]

A negative remaining value indicates that the recorded intake has exceeded the target.

## 6.7 AI Nutrition Consultation

The AI Agent receives relevant structured information, including:

- User profile.
- Applicable nutrition targets.
- Daily nutritional intake.
- Historical consumption patterns when relevant.

The agent uses this information to generate contextual explanations and general nutritional recommendations.

---

# 7. Core Conceptual Workflow

```text
                  USER
                    |
                    v
              USER PROFILE
                    |
                    v
             NUTRITION TARGET
                    |
                    v
              FOOD INPUT
                    |
           +--------+--------+
           |                 |
           v                 v
       IMAGE INPUT       MANUAL INPUT
           |
           v
        VISION AI
           |
           v
     FOOD RECOGNITION
           |
           v
      USER CONFIRMATION
           |
           v
      PORTION ESTIMATION
           |
           v
         FOOD ITEM
           |
           v
      FOOD CONSUMPTION
           |
           v
       FOOD PORTION
           |
           v
       NUTRITION INTAKE
           |
           v
    DAILY NUTRITION SUMMARY
           |
           v
      TARGET COMPARISON
           |
           v
      AI NUTRITION AGENT
           |
           v
       USER INSIGHTS
```

---

# 8. Business Constraints and Rules

| ID | Rule |
|---|---|
| CR-01 | Every food consumption record must belong to a registered user. |
| CR-02 | Every user must have a basic profile to access personalized nutrition estimation. |
| CR-03 | Medical Check-Up documents are not mandatory and are outside the initial user onboarding process. |
| CR-04 | Users can manually enter their daily nutritional targets. |
| CR-05 | System-generated nutritional targets must be identified as estimates. |
| CR-06 | Food recognition results must be reviewed before being recorded as confirmed consumption. |
| CR-07 | Every confirmed food consumption record must have an associated food item. |
| CR-08 | Food quantities must be available before calculating nutritional intake. |
| CR-09 | Nutrition calculations must use structured nutritional reference data. |
| CR-10 | Daily nutrition summaries must use the applicable target for the corresponding date. |
| CR-11 | Users must be able to correct food identification and portion quantities. |
| CR-12 | AI-generated recommendations must not be presented as medical diagnoses or prescriptions. |

---

# 9. Data Flow Summary

| Process | Input | Output |
|---|---|---|
| User Profiling | Personal information | User Profile |
| Nutrition Target | User profile or manual target input | Nutrition Target |
| Food Recognition | Food image | Food Identification |
| Portion Estimation | Identified food and visual information | Food Quantity |
| Nutrition Calculation | Food quantity and nutrition database | Nutrition Intake |
| Daily Tracking | Individual consumption records | Daily Nutrition Summary |
| Nutrition Analysis | Daily summary and target | Nutrition Comparison |
| AI Consultation | Profile and nutritional data | Personalized Nutrition Insights |

---

# 10. Conceptual Model Limitations

The conceptual model has several limitations that must be considered during implementation.

1. Food recognition does not guarantee correct identification.
2. Image-based portion estimation may be inaccurate.
3. Nutritional values may differ depending on ingredients and cooking methods.
4. System-generated targets are estimates and are not medical prescriptions.
5. The AI Nutrition Assistant provides general information and decision support, not medical diagnosis.

---

# 11. Conclusion

The NutriCare AI conceptual model establishes the main entities and relationships required for personalized nutrition monitoring.

The model focuses on three fundamental processes:

**User Profiling:** Understanding basic user characteristics and nutritional objectives.

**Nutrition Tracking:** Transforming food consumption records into structured nutritional information.

**Nutrition Intelligence:** Comparing actual nutritional intake with individual targets and generating contextual insights through an AI assistant.

This conceptual model will serve as the foundation for the next development stage: Logical Database Design and System Architecture.

---

**End of Conceptual Model**

*NutriCare AI — Eat Smart, Live Healthy, Powered by AI.*
