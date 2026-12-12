# NutriCare AI — Database Design

**Project Name:** NutriCare AI  
**Document Type:** Database Design  
**Version:** 0.1  
**Status:** Draft  
**Database Management System:** PostgreSQL (proposed)  
**Last Updated:** December 2026

---

# 1. Introduction

## 1.1 Purpose

This document defines the logical and physical database design for NutriCare AI. It describes the database entities, tables, attributes, relationships, constraints, indexes, and data management rules required by the application.

This design translates the project's conceptual model and system architecture into a relational database structure suitable for the initial MVP.

## 1.2 Scope

The database supports:

- User accounts and basic user profiles.
- User-defined or system-estimated nutrition targets.
- Food catalog and nutritional reference data.
- Food image recognition sessions and recognition results.
- Confirmed food consumption records and portion quantities.
- Calculated nutritional intake.
- Daily nutrition summaries.
- AI nutrition consultation conversations.

Medical Check-Up documents and medical record management are outside the initial product scope. Users are not required to provide MCU information.

## 1.3 Design Principles

1. **Relational consistency:** Use primary keys, foreign keys, unique constraints, and check constraints to protect data integrity.
2. **Traceability:** Keep the source of food nutrition data and the source of nutrition targets.
3. **Calculation reproducibility:** Store the nutrition reference used and the calculated result for each confirmed food consumption.
4. **Provider independence:** Store AI provider and model names as optional metadata, not as fixed database dependencies.
5. **Privacy:** Store only information needed for the product and restrict access to user-owned records.
6. **MVP simplicity:** Avoid creating separate tables when a field on the parent record is sufficient.

---

# 2. Database Overview

## 2.1 Proposed Database

| Item | Design |
|---|---|
| DBMS | PostgreSQL |
| Data Model | Relational |
| Primary Key Strategy | UUID |
| Date and Time | `TIMESTAMPTZ` for event timestamps; `DATE` for effective dates |
| Numeric Values | `NUMERIC` for weights and nutritional values |
| Application Access | Backend repository/service layer |
| Schema Change Management | Versioned database migrations |

UUIDs are used for identifiers exposed through application APIs. Timestamps should be stored with time zone information. Numeric types are preferred over floating-point types for food weights and nutritional values to avoid unnecessary rounding errors.

## 2.2 Core Tables

| No. | Table | Purpose |
|---|---|---|
| 1 | `users` | Application account information |
| 2 | `user_profiles` | Basic personal and lifestyle information |
| 3 | `nutrition_targets` | Versioned daily nutrition targets |
| 4 | `food_categories` | Food classification categories |
| 5 | `food_items` | Food catalog |
| 6 | `nutrition_data_sources` | Provenance of nutrition reference data |
| 7 | `food_nutrition_profiles` | Nutritional composition for a food item |
| 8 | `food_recognition_sessions` | A food image recognition request/session |
| 9 | `food_recognition_items` | Individual food candidates returned by recognition |
| 10 | `food_consumptions` | Confirmed food consumption records |
| 11 | `nutrition_intakes` | Calculated nutrient values for a consumption record |
| 12 | `nutrition_consultations` | AI consultation conversation/session |
| 13 | `consultation_messages` | Individual messages in a consultation |

A daily nutrition summary is initially implemented as a database view or backend aggregation query, not as a manually maintained table. This avoids storing duplicate totals that can become inconsistent with individual food records.

---

# 3. Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    USERS ||--|| USER_PROFILES : has
    USERS ||--o{ NUTRITION_TARGETS : sets
    USERS ||--o{ FOOD_RECOGNITION_SESSIONS : submits
    USERS ||--o{ FOOD_CONSUMPTIONS : records
    USERS ||--o{ NUTRITION_CONSULTATIONS : starts

    FOOD_CATEGORIES ||--o{ FOOD_ITEMS : classifies
    FOOD_ITEMS ||--o{ FOOD_NUTRITION_PROFILES : has
    NUTRITION_DATA_SOURCES ||--o{ FOOD_NUTRITION_PROFILES : provides

    FOOD_RECOGNITION_SESSIONS ||--o{ FOOD_RECOGNITION_ITEMS : returns
    FOOD_ITEMS o|--o{ FOOD_RECOGNITION_ITEMS : suggested_match
    FOOD_RECOGNITION_ITEMS o|--o| FOOD_CONSUMPTIONS : may_create

    FOOD_ITEMS ||--o{ FOOD_CONSUMPTIONS : identifies
    FOOD_NUTRITION_PROFILES ||--o{ FOOD_CONSUMPTIONS : used_for
    FOOD_CONSUMPTIONS ||--o| NUTRITION_INTAKES : calculates

    NUTRITION_CONSULTATIONS ||--o{ CONSULTATION_MESSAGES : contains
```

**Relationship notes:**

- One user has one profile and can have multiple nutrition targets over time.
- One recognition session can return multiple food candidates.
- A recognition item may be confirmed and converted into a food consumption record. Manual food entry does not require a recognition session.
- One food item can have multiple nutrition profiles when different validated sources or preparation variants exist.
- Each confirmed food consumption references the nutrition profile used for its calculation.
- Each food consumption has at most one current calculated nutrition snapshot in the MVP.
- A consultation contains multiple messages.

---

# 4. Table Design and Data Dictionary

## 4.1 `users`

**Purpose:** Stores application account information.

| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `user_id` | UUID | PK | Unique user identifier |
| `email` | VARCHAR(255) | NOT NULL, UNIQUE | User email address |
| `password_hash` | TEXT | NULL allowed | Secure password hash if local password authentication is used |
| `account_status` | VARCHAR(20) | NOT NULL, DEFAULT `active` | Account status |
| `created_at` | TIMESTAMPTZ | NOT NULL | Account creation time |
| `updated_at` | TIMESTAMPTZ | NOT NULL | Last update time |

**Rules:**

- Never store a raw password.
- Email uniqueness should be case-insensitive, either through a case-insensitive data type or a unique index on `LOWER(email)`.
- If an external authentication service is selected later, `password_hash` may remain unused or be removed through a migration.

## 4.2 `user_profiles`

**Purpose:** Stores profile information used for nutrition personalization.

| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `profile_id` | UUID | PK | Unique profile identifier |
| `user_id` | UUID | FK, UNIQUE, NOT NULL | Reference to `users.user_id` |
| `date_of_birth` | DATE | NULL allowed | Date of birth; age can be calculated from this value |
| `gender` | VARCHAR(30) | NULL allowed | User-provided gender value, subject to product definitions |
| `height_cm` | NUMERIC(5,2) | NULL allowed, > 0 | Height in centimeters |
| `current_weight_kg` | NUMERIC(6,2) | NULL allowed, > 0 | Current weight in kilograms |
| `activity_level` | VARCHAR(30) | NULL allowed | User-selected activity category |
| `nutrition_goal` | VARCHAR(30) | NULL allowed | General nutrition goal |
| `dietary_preference` | VARCHAR(100) | NULL allowed | Optional dietary preference |
| `timezone_name` | VARCHAR(60) | NOT NULL, DEFAULT `Asia/Jakarta` | User time zone for daily aggregation |
| `created_at` | TIMESTAMPTZ | NOT NULL | Profile creation time |
| `updated_at` | TIMESTAMPTZ | NOT NULL | Last update time |

**Suggested controlled values:**

- `activity_level`: `sedentary`, `light`, `moderate`, `high`, `very_high`.
- `nutrition_goal`: `maintain_weight`, `weight_loss`, `weight_gain`, `general_monitoring`, `other`.

These values should be validated by the backend and may later be implemented as PostgreSQL enums or lookup tables. Store date of birth rather than a fixed age so the user's age does not become outdated.

## 4.3 `nutrition_targets`

**Purpose:** Stores user-specific daily targets. A user may create a new target when their needs or recommendations change.

| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `target_id` | UUID | PK | Unique target identifier |
| `user_id` | UUID | FK, NOT NULL | Target owner |
| `calories_kcal` | NUMERIC(8,2) | NULL allowed, > 0 when set | Daily calorie target |
| `carbohydrates_g` | NUMERIC(8,2) | NULL allowed, > 0 when set | Daily carbohydrate target |
| `fiber_g` | NUMERIC(8,2) | NULL allowed, > 0 when set | Daily fiber target |
| `fat_g` | NUMERIC(8,2) | NULL allowed, > 0 when set | Daily fat target |
| `target_source` | VARCHAR(40) | NOT NULL | Origin of the target |
| `source_note` | TEXT | NULL allowed | Optional explanation or reference entered by the user |
| `effective_from` | DATE | NOT NULL | First date the target applies |
| `effective_until` | DATE | NULL allowed | Last date the target applies; NULL means no planned end date |
| `created_at` | TIMESTAMPTZ | NOT NULL | Creation time |
| `updated_at` | TIMESTAMPTZ | NOT NULL | Last update time |

**Suggested `target_source` values:**

- `system_estimate`
- `user_input`
- `professional_recommendation`

**Rules:**

- At least one of the four target values must be provided.
- A target value must be greater than zero when present.
- `effective_until` must not be earlier than `effective_from`.
- A target should be selected according to the user's local date and its effective period.
- The application should prevent overlapping active target periods for the same user. This can initially be validated in the service layer and later reinforced with a PostgreSQL exclusion constraint if needed.
- `professional_recommendation` means the user entered a target received from a professional; it does not mean the application has independently verified the recommendation.

MCU data and medical documents are not stored in this schema.

## 4.4 `food_categories`

**Purpose:** Groups food items into categories for search and display.

| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `category_id` | UUID | PK | Unique category identifier |
| `category_name` | VARCHAR(100) | NOT NULL, UNIQUE | Category name |
| `description` | TEXT | NULL allowed | Category description |
| `created_at` | TIMESTAMPTZ | NOT NULL | Creation time |

Example categories include rice and grains, meat, fish, vegetables, fruits, beverages, and prepared dishes.

## 4.5 `food_items`

**Purpose:** Stores the food catalog used by recognition matching and manual food search.

| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `food_id` | UUID | PK | Unique food identifier |
| `category_id` | UUID | FK, NULL allowed | Food category |
| `food_name` | VARCHAR(200) | NOT NULL | Standard display name |
| `food_name_local` | VARCHAR(200) | NULL allowed | Local or alternative name |
| `description` | TEXT | NULL allowed | Food description |
| `preparation_method` | VARCHAR(100) | NULL allowed | Preparation method, where relevant |
| `is_active` | BOOLEAN | NOT NULL, DEFAULT TRUE | Whether the food is available for selection |
| `created_at` | TIMESTAMPTZ | NOT NULL | Creation time |
| `updated_at` | TIMESTAMPTZ | NOT NULL | Last update time |

Food variants with materially different nutritional composition should be represented as separate food items or clearly differentiated nutrition profiles. For example, boiled chicken and fried chicken should not be treated as nutritionally identical.

## 4.6 `nutrition_data_sources`

**Purpose:** Records where nutritional reference data originates.

| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `source_id` | UUID | PK | Unique source identifier |
| `source_name` | VARCHAR(200) | NOT NULL | Source or publisher name |
| `dataset_name` | VARCHAR(200) | NULL allowed | Dataset or publication name |
| `source_url` | TEXT | NULL allowed | Reference URL |
| `license_name` | VARCHAR(150) | NULL allowed | License or usage terms, if known |
| `retrieved_at` | TIMESTAMPTZ | NULL allowed | Date/time the data was retrieved |
| `notes` | TEXT | NULL allowed | Additional provenance notes |
| `created_at` | TIMESTAMPTZ | NOT NULL | Record creation time |

This table supports data traceability. The team should check the source's licensing and permitted use before importing a dataset into the application.

## 4.7 `food_nutrition_profiles`

**Purpose:** Stores the nutritional composition associated with a food item and its data source.

| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `nutrition_profile_id` | UUID | PK | Unique nutrition profile identifier |
| `food_id` | UUID | FK, NOT NULL | Related food item |
| `source_id` | UUID | FK, NOT NULL | Nutrition data source |
| `basis_amount_g` | NUMERIC(8,2) | NOT NULL, > 0, DEFAULT 100 | Reference quantity in grams |
| `calories_kcal` | NUMERIC(10,3) | NULL allowed, >= 0 | Energy per reference quantity |
| `carbohydrates_g` | NUMERIC(10,3) | NULL allowed, >= 0 | Carbohydrates per reference quantity |
| `fiber_g` | NUMERIC(10,3) | NULL allowed, >= 0 | Fiber per reference quantity |
| `fat_g` | NUMERIC(10,3) | NULL allowed, >= 0 | Fat per reference quantity |
| `source_record_ref` | VARCHAR(200) | NULL allowed | Identifier in the source dataset |
| `quality_status` | VARCHAR(30) | NOT NULL | Internal data quality status |
| `is_current` | BOOLEAN | NOT NULL, DEFAULT TRUE | Whether the profile is currently selectable |
| `created_at` | TIMESTAMPTZ | NOT NULL | Record creation time |
| `updated_at` | TIMESTAMPTZ | NOT NULL | Last update time |

**Suggested `quality_status` values:** `unreviewed`, `validated`, `needs_review`, `rejected`.

**Rules:**

- Nutrient values are stored per `basis_amount_g`; the initial import process should normalize most records to 100 grams when the source permits it.
- A NULL nutrient value means the value is unavailable or not reported. It must not be treated as zero.
- Each food consumption record must reference the exact nutrition profile used in its calculation.
- Fiber is reported separately for tracking. It must not be added again to total carbohydrates when presenting total carbohydrate intake.

## 4.8 `food_recognition_sessions`

**Purpose:** Stores metadata for a food image recognition request. It does not store a specific AI vendor as a required schema dependency.

| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `recognition_id` | UUID | PK | Unique recognition session identifier |
| `user_id` | UUID | FK, NOT NULL | User who submitted the image |
| `image_storage_key` | TEXT | NULL allowed | Object-storage or local storage reference |
| `provider_name` | VARCHAR(100) | NULL allowed | AI provider name recorded as metadata |
| `model_name` | VARCHAR(150) | NULL allowed | Model name recorded as metadata |
| `recognition_status` | VARCHAR(30) | NOT NULL | Processing status |
| `error_code` | VARCHAR(100) | NULL allowed | Optional error identifier |
| `created_at` | TIMESTAMPTZ | NOT NULL | Request creation time |
| `completed_at` | TIMESTAMPTZ | NULL allowed | Completion time |

Suggested status values: `pending`, `processing`, `completed`, `failed`, `cancelled`.

The image itself should be stored outside PostgreSQL. The database stores only a reference to the file. Image retention and deletion rules must be defined before production deployment.

## 4.9 `food_recognition_items`

**Purpose:** Stores individual food candidates returned by a recognition session.

| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `recognition_item_id` | UUID | PK | Unique recognition result item |
| `recognition_id` | UUID | FK, NOT NULL | Parent recognition session |
| `suggested_food_id` | UUID | FK, NULL allowed | Suggested match from the food catalog |
| `confirmed_food_id` | UUID | FK, NULL allowed | Food item confirmed or selected by the user |
| `predicted_label` | VARCHAR(200) | NOT NULL | Raw food label returned by the recognition service |
| `confidence_score` | NUMERIC(6,5) | NULL allowed, 0 to 1 when present | Provider-reported confidence, if available and meaningful |
| `confirmation_status` | VARCHAR(30) | NOT NULL | User review status |
| `created_at` | TIMESTAMPTZ | NOT NULL | Record creation time |
| `updated_at` | TIMESTAMPTZ | NOT NULL | Last update time |

Suggested confirmation status values: `pending`, `confirmed`, `corrected`, `rejected`.

A provider may not return a calibrated confidence score. If confidence is unavailable or its meaning is unclear, store NULL rather than inventing a value.

## 4.10 `food_consumptions`

**Purpose:** Stores confirmed food consumption entries. This table also stores portion information for the MVP.

| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `consumption_id` | UUID | PK | Unique consumption identifier |
| `user_id` | UUID | FK, NOT NULL | User who consumed the food |
| `food_id` | UUID | FK, NOT NULL | Confirmed food item |
| `nutrition_profile_id` | UUID | FK, NOT NULL | Nutritional profile used for calculation |
| `recognition_item_id` | UUID | FK, UNIQUE, NULL allowed | Recognition result that led to this record; NULL for manual entry |
| `meal_type` | VARCHAR(30) | NOT NULL | Meal category |
| `consumed_at` | TIMESTAMPTZ | NOT NULL | Time the food was consumed |
| `quantity_grams` | NUMERIC(10,2) | NOT NULL, > 0 | Confirmed or accepted food quantity in grams |
| `portion_method` | VARCHAR(40) | NOT NULL | How the portion quantity was obtained |
| `input_method` | VARCHAR(20) | NOT NULL | Image-assisted or manual entry |
| `notes` | TEXT | NULL allowed | Optional user note |
| `created_at` | TIMESTAMPTZ | NOT NULL | Record creation time |
| `updated_at` | TIMESTAMPTZ | NOT NULL | Last update time |

Suggested values:

- `meal_type`: `breakfast`, `lunch`, `dinner`, `snack`, `other`.
- `portion_method`: `manual_weight`, `standard_serving`, `vision_estimate`, `user_confirmed`.
- `input_method`: `image`, `manual`.

**Design decision:** The conceptual model includes Food Portion as a business concept, but the MVP does not need a separate `food_portions` table because each consumption entry has one current quantity. The quantity and estimation method are therefore stored directly in `food_consumptions`. A separate table can be introduced later if portion revisions or multiple portion components need their own history.

## 4.11 `nutrition_intakes`

**Purpose:** Stores the calculated nutritional result for a food consumption record.

| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `intake_id` | UUID | PK | Unique calculated intake identifier |
| `consumption_id` | UUID | FK, UNIQUE, NOT NULL | Related food consumption |
| `calories_kcal` | NUMERIC(10,3) | NULL allowed, >= 0 | Calculated energy |
| `carbohydrates_g` | NUMERIC(10,3) | NULL allowed, >= 0 | Calculated carbohydrates |
| `fiber_g` | NUMERIC(10,3) | NULL allowed, >= 0 | Calculated fiber |
| `fat_g` | NUMERIC(10,3) | NULL allowed, >= 0 | Calculated fat |
| `calculation_version` | VARCHAR(50) | NOT NULL | Version of calculation logic |
| `calculated_at` | TIMESTAMPTZ | NOT NULL | Calculation time |

**Rules:**

- The backend creates or updates this row after a confirmed consumption is saved or corrected.
- The result is a snapshot based on the selected nutrition profile and quantity at calculation time.
- NULL means a nutrient could not be calculated because the reference value was unavailable; it does not mean zero.
- If quantity or nutrition profile changes, recalculate the intake in the same database transaction as the consumption update.

## 4.12 `nutrition_consultations`

**Purpose:** Stores a consultation session between a user and the AI Nutrition Assistant.

| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `consultation_id` | UUID | PK | Unique consultation identifier |
| `user_id` | UUID | FK, NOT NULL | User who started the consultation |
| `title` | VARCHAR(200) | NULL allowed | Optional conversation title |
| `provider_name` | VARCHAR(100) | NULL allowed | Provider used, stored as metadata |
| `model_name` | VARCHAR(150) | NULL allowed | Model used, stored as metadata |
| `started_at` | TIMESTAMPTZ | NOT NULL | Session start time |
| `last_message_at` | TIMESTAMPTZ | NULL allowed | Time of latest message |
| `status` | VARCHAR(20) | NOT NULL, DEFAULT `open` | Conversation status |

Provider and model metadata are optional and do not constrain the project to any specific LLM.

## 4.13 `consultation_messages`

**Purpose:** Stores individual messages belonging to a consultation session.

| Column | Data Type | Constraint | Description |
|---|---|---|---|
| `message_id` | UUID | PK | Unique message identifier |
| `consultation_id` | UUID | FK, NOT NULL | Parent consultation |
| `role` | VARCHAR(20) | NOT NULL | Message role |
| `message_content` | TEXT | NOT NULL | Message text |
| `created_at` | TIMESTAMPTZ | NOT NULL | Message creation time |

Suggested role values: `user`, `assistant`. System prompts and internal instructions should not be stored as ordinary user-visible conversation messages unless there is a documented operational reason and appropriate access controls.

---

# 5. Daily Nutrition Summary

## 5.1 Initial Implementation

The daily summary is derived from `food_consumptions` and `nutrition_intakes`. For the MVP, calculate it using a SQL view or backend query rather than storing a second copy of totals.

The summary should group consumption by the user's local calendar date, using `user_profiles.timezone_name`. Store the original event timestamp as `TIMESTAMPTZ`; do not assume that every user's day begins in the same time zone.

## 5.2 Summary Metrics

| Metric | Calculation |
|---|---|
| Daily Calories | Sum of calculated calorie values for the local date |
| Daily Carbohydrates | Sum of calculated carbohydrate values |
| Daily Fiber | Sum of calculated fiber values |
| Daily Fat | Sum of calculated fat values |
| Achievement Percentage | Actual intake divided by the applicable target, multiplied by 100 |
| Remaining Target | Target minus actual intake |

Only calculate achievement and remaining values when the corresponding target and actual intake are available. A negative remaining value means the recorded intake has exceeded the target; it is not automatically a medical warning.

## 5.3 Future Optimization

If dashboard queries become slow, a persisted daily aggregate table or materialized view may be introduced. It must be refreshable from the underlying consumption records and must not become the only source of truth.

---

# 6. Data Constraints and Integrity Rules

## 6.1 Primary Keys

Every core table uses a UUID primary key. IDs are generated by the database or application using a consistent UUID generation strategy.

## 6.2 Foreign Keys

Foreign keys must protect relationships between users, food records, nutrition profiles, recognition results, and consultation messages.

Recommended deletion behavior:

- Deleting a user should trigger the application's account-deletion workflow, which removes or anonymizes that user's profile, targets, consumption records, recognition metadata, and consultation records according to the retention policy.
- Food catalog items and nutrition source records should not be physically deleted while referenced by historical consumption records. Prefer deactivation or archival.
- Deleting a recognition session should not silently remove a confirmed consumption record that is already part of a user's food history.

## 6.3 Check Constraints

Recommended database checks include:

- Height, weight, quantity, and reference basis must be greater than zero when provided.
- Nutritional values must be non-negative when provided.
- Confidence scores must be between zero and one when provided.
- Effective target end dates must not precede start dates.
- A nutrition target must contain at least one target value.

## 6.4 Transaction Consistency

Saving a confirmed food consumption and its calculated nutrition intake should occur in one transaction. If calculation or persistence fails, the operation should not leave a confirmed consumption record with an incorrect or partially written nutrient snapshot.

---

# 7. Indexing Strategy

Indexes should support the application's most common access patterns.

| Table | Suggested Index | Purpose |
|---|---|---|
| `users` | Unique index on normalized email | Fast login and duplicate prevention |
| `user_profiles` | Unique index on `user_id` | Retrieve profile by user |
| `nutrition_targets` | (`user_id`, `effective_from`, `effective_until`) | Find target applicable to a date |
| `food_items` | (`food_name`) | Food catalog lookup |
| `food_nutrition_profiles` | (`food_id`, `is_current`, `quality_status`) | Find usable nutrition profiles |
| `food_recognition_sessions` | (`user_id`, `created_at`) | Retrieve user's recognition history |
| `food_recognition_items` | (`recognition_id`) | Retrieve recognition candidates |
| `food_consumptions` | (`user_id`, `consumed_at`) | Retrieve daily and historical food records |
| `nutrition_intakes` | Unique index on `consumption_id` | Retrieve calculated nutrients |
| `nutrition_consultations` | (`user_id`, `started_at`) | Retrieve consultation history |
| `consultation_messages` | (`consultation_id`, `created_at`) | Retrieve messages in order |

Additional full-text or fuzzy food search indexes can be considered after the food catalog and search requirements are known. Avoid adding indexes without a query or performance need because indexes increase storage and write overhead.

---

# 8. Example Nutrition Calculation

Assume a user records 150 grams of cooked white rice. The selected food nutrition profile contains the following values per 100 grams:

| Nutrient | Per 100 g |
|---|---:|
| Calories | 130 kcal |
| Carbohydrates | 28 g |
| Fiber | 0.4 g |
| Fat | 0.3 g |

The Nutrition Engine calculates each nutrient independently:

\[
Nutrient\ Intake = \frac{Food\ Weight}{100} \times Nutrient\ Value\ per\ 100g
\]

For 150 grams of rice:

| Nutrient | Calculation | Result |
|---|---|---:|
| Calories | 150 / 100 × 130 | 195 kcal |
| Carbohydrates | 150 / 100 × 28 | 42 g |
| Fiber | 150 / 100 × 0.4 | 0.6 g |
| Fat | 150 / 100 × 0.3 | 0.45 g |

These numbers are illustrative only. Production values must come from the selected and documented food nutrition source and must match the food's preparation state.

---

# 9. Data Lifecycle and Privacy

## 9.1 Food Images

- Store images in file or object storage, not as large binary values in relational tables.
- Store only a storage key or reference in `food_recognition_sessions`.
- Define a retention period and deletion process.
- Restrict image access to the owning user and authorized application services.
- Do not include image contents or private storage URLs in application logs.

## 9.2 User Data

- Collect only fields needed for the application's functions.
- Restrict access by user ownership at the backend level.
- Do not expose password hashes, private image references, or personal records through public API responses.
- Provide a process for account and data deletion consistent with applicable requirements.

## 9.3 AI Consultation Data

- Store conversation content only when needed for conversation history and product functionality.
- Avoid sending unnecessary personal information to external AI services.
- Do not store API keys, authentication tokens, or internal secrets in consultation messages.
- Define access and retention rules for conversation history.

## 9.4 Logging

Application logs should use request IDs and internal identifiers where possible. Avoid logging email addresses, food images, consultation text, or health-related details unless strictly necessary and protected by an explicit operational policy.

---

# 10. Airflow and Database Interaction

Apache Airflow is used for scheduled and batch-oriented data workflows, not for every real-time food logging request.

Potential workflows include:

1. Importing or updating food catalog data.
2. Validating nutrition reference data.
3. Producing historical or periodic nutrition analytics.

Airflow should use controlled database credentials with the minimum permissions required for each workflow. Its metadata database is separate from the NutriCare AI application database. Routine food logging and nutrition calculations remain in the FastAPI application path.

---

# 11. Initial SQL Implementation Notes

The following conventions should be used when implementing PostgreSQL migrations:

- Use `gen_random_uuid()` or a consistent application-side UUID generator for UUID primary keys.
- Use `TIMESTAMPTZ` for `created_at`, `updated_at`, `consumed_at`, and other event timestamps.
- Use `DATE` for target effective periods.
- Use `NUMERIC`, not `REAL` or `DOUBLE PRECISION`, for quantities and nutrient values.
- Add `created_at` and `updated_at` fields to mutable reference and profile records.
- Use database migrations to track schema changes; do not modify production schema manually without a migration.
- Create constraints and indexes through version-controlled migrations.

The detailed SQL DDL should be generated and reviewed during implementation after the team confirms the final field requirements.

---

# 12. Implementation Priorities

| Phase | Database Work | Expected Output |
|---|---|---|
| 1 | Create users and user profiles | Account and profile persistence |
| 2 | Create nutrition targets | User-specific daily targets |
| 3 | Create food catalog and nutrition sources | Searchable food and nutrition references |
| 4 | Create recognition session and item tables | Persisted AI recognition results |
| 5 | Create food consumption and nutrition intake tables | Food logging and nutrient calculation history |
| 6 | Create consultation and message tables | AI consultation history |
| 7 | Create daily summary query/view and indexes | Daily dashboard data |

The MVP should begin with the tables needed for user profiles, nutrition targets, food catalog, food consumption, and nutrition intake. Recognition and consultation persistence can be added as their application workflows are implemented.

---

# 13. Open Design Decisions

The following decisions remain open and should be confirmed during implementation:

1. Authentication approach: local email/password or an external authentication service.
2. Food and nutrition reference datasets, including licensing and Indonesian food coverage.
3. Image storage location and retention period.
4. Whether food search needs fuzzy matching or multilingual aliases in the first release.
5. Whether historical body measurements are required or only the current profile weight is needed.
6. Whether users need multiple nutrition targets for different days or only one effective target at a time.
7. Whether consultation history should be retained indefinitely or have a configurable retention period.

AI provider and model selection are intentionally not fixed in this database design. Provider and model names, if recorded, are stored as metadata only.

---

# 14. Conclusion

This database design provides a relational foundation for NutriCare AI's initial development. It supports user profiles, flexible nutritional targets, traceable food nutrition data, AI-assisted food recognition, confirmed food consumption, calculated nutrient intake, and consultation history.

The design deliberately excludes Medical Check-Up document management from the initial scope. It also keeps AI provider selection independent from the database structure.

The database acts as the source of truth for user records, nutrition references, confirmed food consumption, and calculated nutritional values. Derived daily summaries can be computed from these records, while the Nutrition Engine remains responsible for deterministic nutritional calculations.

---

**End of Database Design**

*NutriCare AI — Eat Smart, Live Healthy, Powered by AI.*
