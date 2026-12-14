import pandas as pd
import os

def validate_data():
    file_path = '/opt/airflow/data/processed/makanan.csv'
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File tidak ditemukan: {file_path}")
    
    df = pd.read_csv(file_path)
    
    # 1. Cek kolom wajib
    required_cols = ['food_name', 'calories_kcal', 'total_protein_g', 'fat_g', 'carbohydrates_g']
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Kolom wajib hilang: {col}")
            
    # 2. Cek data kosong (null)
    if df['food_name'].isnull().any():
        raise ValueError("Ada data food_name yang kosong!")
        
    # 3. Cek nilai negatif
    numeric_cols = ['calories_kcal', 'total_protein_g', 'fat_g', 'carbohydrates_g']
    for col in numeric_cols:
        if (df[col] < 0).any():
            raise ValueError(f"Ada nilai negatif di kolom {col}!")
            
    print(f"✅ Validasi sukses! Total baris data: {len(df)}")
    return True

if __name__ == "__main__":
    validate_data()