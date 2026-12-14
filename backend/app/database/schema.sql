CREATE TABLE IF NOT EXISTS foods (
    food_code VARCHAR(32) PRIMARY KEY,
    food_name TEXT NOT NULL,
    food_type VARCHAR(100),
    latin_name TEXT,
    food_category VARCHAR(150),
    basis_amount_g NUMERIC(10, 3) NOT NULL DEFAULT 100.0,
    energy_kcal NUMERIC(10, 3),
    total_protein_g NUMERIC(10, 3),
    animal_protein_g NUMERIC(10, 3),
    plant_protein_g NUMERIC(10, 3),
    fat_g NUMERIC(10, 3),
    carbohydrate_g NUMERIC(10, 3),
    fiber_g NUMERIC(10, 3)
);

CREATE INDEX IF NOT EXISTS idx_foods_food_name ON foods (food_name);
CREATE INDEX IF NOT EXISTS idx_foods_food_category ON foods (food_category);
