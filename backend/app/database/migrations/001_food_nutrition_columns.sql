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
