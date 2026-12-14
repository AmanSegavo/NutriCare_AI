CREATE TABLE IF NOT EXISTS food_nutrition (
    id SERIAL PRIMARY KEY,
    source_record_ref VARCHAR(50) UNIQUE,
    food_name VARCHAR(255) NOT NULL,
    food_type VARCHAR(100),
    latin_name VARCHAR(255),
    category VARCHAR(100),
    calories_kcal FLOAT,
    total_protein_g FLOAT,
    animal_protein_g FLOAT,
    plant_protein_g FLOAT,
    fat_g FLOAT,
    carbohydrates_g FLOAT,
    fiber_g FLOAT,
    quality_status VARCHAR(50),
    source_name VARCHAR(50),
    basis_amount_g FLOAT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
