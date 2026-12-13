CREATE TABLE IF NOT EXISTS food_categories (
    category_id   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    category_name VARCHAR(100) NOT NULL UNIQUE,
    description   TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS nutrition_data_sources (
    source_id    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_name  VARCHAR(200) NOT NULL,
    dataset_name VARCHAR(200),
    source_url   TEXT,
    license_name VARCHAR(150),
    retrieved_at TIMESTAMPTZ,
    notes        TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS food_items (
    food_id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    category_id        UUID REFERENCES food_categories,
    food_name          VARCHAR(200) NOT NULL,
    food_name_local    VARCHAR(200),
    description        TEXT,
    preparation_method VARCHAR(100),
    is_active          BOOLEAN NOT NULL DEFAULT TRUE,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS food_nutrition_profiles (
    nutrition_profile_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    food_id           UUID NOT NULL REFERENCES food_items,
    source_id         UUID NOT NULL REFERENCES nutrition_data_sources,
    basis_amount_g    NUMERIC(8,2) NOT NULL DEFAULT 100 CHECK (basis_amount_g > 0),
    calories_kcal     NUMERIC(10,3) CHECK (calories_kcal >= 0),
    carbohydrates_g   NUMERIC(10,3) CHECK (carbohydrates_g >= 0),
    fiber_g           NUMERIC(10,3) CHECK (fiber_g >= 0),
    fat_g             NUMERIC(10,3) CHECK (fat_g >= 0),
    source_record_ref VARCHAR(200),
    quality_status    VARCHAR(30) NOT NULL,
    is_current        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source_id, source_record_ref)
);

-- Migration 001: food nutrition columns
ALTER TABLE food_items
    ADD COLUMN IF NOT EXISTS food_type TEXT,
    ADD COLUMN IF NOT EXISTS latin_name TEXT;

ALTER TABLE food_nutrition_profiles
    ADD COLUMN IF NOT EXISTS total_protein_g NUMERIC(10,3)
        CHECK (total_protein_g >= 0),
    ADD COLUMN IF NOT EXISTS animal_protein_g NUMERIC(10,3)
        CHECK (animal_protein_g >= 0),
    ADD COLUMN IF NOT EXISTS plant_protein_g NUMERIC(10,3)
        CHECK (plant_protein_g >= 0);
