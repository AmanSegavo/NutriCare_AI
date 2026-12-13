"""Muat data/processed/makanan.csv ke PostgreSQL.

Cara pakai (dari folder mana saja):
    docker compose up -d
    python scripts/import_food_database.py

Syarat:
    - Container db sedang jalan (127.0.0.1:5433, lihat docker-compose.yml).
    - .env berisi satu baris: POSTGRES_PASSWORD=...  (atau set di environment).
    - makanan.csv sudah dibuat oleh notebooks/01_food_dataset_exploration.ipynb.

Script ini aman dijalankan berulang kali: data yang sama tidak diduplikasi,
dan baris yang nilainya berubah di CSV akan diperbarui.
"""

import os
import re
import sys
from pathlib import Path

import pandas as pd
import psycopg

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "data" / "processed" / "makanan.csv"
SCHEMA_PATH = ROOT / "backend" / "app" / "database" / "schema.sql"
ENV_PATH = ROOT / ".env"

# Keterangan sumber data. license_name sengaja dikosongkan: lisensinya belum
# dipastikan (lihat "Open Design Decisions" di docs/database_design.md).
SUMBER = {
    "TKPI": {
        "dataset_name": "Tabel Komposisi Pangan Indonesia (TKPI)",
        "source_url": "https://github.com/intanypurbasari/food-nutrition/tree/main/data_raw",
        "notes": "Data mentah dari repo di source_url; dibersihkan di notebooks/01_food_dataset_exploration.ipynb",
    },

        "TKPI2026": {
        "dataset_name": "TKPI (scrape panganku.org, 2026)",
        "source_url": "https://www.panganku.org/",
        "notes": "Dibersihkan di notebooks/02_data_cleaning_eda.ipynb",
    },

    "MyFCD": {
        "dataset_name": "Malaysian Food Composition Database (MyFCD)",
        "source_url": "https://github.com/intanypurbasari/food-nutrition/tree/main/data_raw",
        "notes": "Data mentah dari repo di source_url; dibersihkan di notebooks/01_food_dataset_exploration.ipynb",
    },
}

KOLOM_WAJIB = [
    "source_record_ref", "food_name", "category", "calories_kcal",
    "carbohydrates_g", "fiber_g", "fat_g", "source_name",
    "basis_amount_g", "quality_status",
]
GIZI = [
    "calories_kcal",
    "carbohydrates_g",
    "fiber_g",
    "fat_g",
    "total_protein_g",
    "animal_protein_g",
    "plant_protein_g",
]

KOLOM_WAJIB += [
    "food_type",
    "latin_name",
    "total_protein_g",
    "animal_protein_g",
    "plant_protein_g",
]


def baca_env(path):
    """Baca baris KEY=VALUE dari .env. Baris lain (perintah, komentar) diabaikan."""
    nilai = {}
    if path.exists():
        for baris in path.read_text(encoding="utf-8-sig").splitlines():
            m = re.fullmatch(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*", baris)
            if m:
                nilai[m.group(1)] = m.group(2).strip("\"'")
    return nilai


def angka(x):
    """NaN -> None, selain itu float dibulatkan 3 desimal (sesuai NUMERIC(10,3))."""
    return None if pd.isna(x) else round(float(x), 3)


def sambung():
    env = baca_env(ENV_PATH)
    password = os.environ.get("POSTGRES_PASSWORD") or env.get("POSTGRES_PASSWORD")
    if not password:
        sys.exit(
            "POSTGRES_PASSWORD tidak ditemukan. Isi .env dengan SATU baris:\n"
            "    POSTGRES_PASSWORD=passwordmu"
        )
    try:
        return psycopg.connect(
            host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            port=int(os.environ.get("POSTGRES_PORT", "5433")),
            user=os.environ.get("POSTGRES_USER", "nutricare"),
            dbname=os.environ.get("POSTGRES_DB", "nutricare"),
            password=password,
            connect_timeout=5,
        )
    except psycopg.OperationalError as e:
        sys.exit(
            f"Gagal konek ke Postgres: {e}\n"
            "Cek: (1) docker compose up -d sudah jalan, (2) password sama dengan yang\n"
            "dipakai saat volume pgdata pertama dibuat. Kalau beda dan datanya boleh\n"
            "dibuang: docker compose down -v, lalu up lagi."
        )


def muat_csv():
    df = pd.read_csv(CSV_PATH)
    hilang = [c for c in KOLOM_WAJIB if c not in df.columns]
    if hilang:
        sys.exit(f"Kolom di {CSV_PATH.name} kurang: {hilang}")
    sumber_asing = set(df["source_name"]) - set(SUMBER)
    if sumber_asing:
        sys.exit(f"source_name belum terdaftar di SUMBER: {sumber_asing}")
    kembar = df.duplicated(["source_name", "source_record_ref"]).sum()
    if kembar:
        sys.exit(f"Ada {kembar} baris dengan (source_name, source_record_ref) kembar di CSV.")
    return df


def impor(cur, df):
    # 1. Kategori
    kategori = {}
    for nama in sorted(df["category"].dropna().unique()):
        cur.execute(
            """INSERT INTO food_categories (category_name) VALUES (%s)
               ON CONFLICT (category_name) DO UPDATE SET category_name = EXCLUDED.category_name
               RETURNING category_id""",
            (nama,),
        )
        kategori[nama] = cur.fetchone()[0]

    # 2. Sumber data (tabel ini tidak punya UNIQUE, jadi cek dulu manual)
    sumber = {}
    for nama in sorted(df["source_name"].unique()):
        cur.execute("SELECT source_id FROM nutrition_data_sources WHERE source_name = %s", (nama,))
        baris = cur.fetchone()
        if baris:
            sumber[nama] = baris[0]
        else:
            s = SUMBER[nama]
            cur.execute(
                """INSERT INTO nutrition_data_sources (source_name, dataset_name, source_url, notes)
                   VALUES (%s, %s, %s, %s) RETURNING source_id""",
                (nama, s["dataset_name"], s["source_url"], s["notes"]),
            )
            sumber[nama] = cur.fetchone()[0]


    # 3. Incremental food and nutrition import
    baru = diperbarui = sama = 0

    for r in df.itertuples(index=False):
        source_id = sumber[r.source_name]
        category_id = kategori.get(r.category)

        food_type = None if pd.isna(r.food_type) else str(r.food_type)
        latin_name = None if pd.isna(r.latin_name) else str(r.latin_name)

        food_values = (
            category_id,
            r.food_name,
            food_type,
            latin_name,
        )

        nutrition_columns = [
            "basis_amount_g",
            *GIZI,
            "quality_status",
        ]

        nutrition_values = (
            angka(r.basis_amount_g),
            *[angka(getattr(r, col)) for col in GIZI],
            r.quality_status,
        )

        cur.execute(
            """
            SELECT nutrition_profile_id, food_id
            FROM food_nutrition_profiles
            WHERE source_id = %s
              AND source_record_ref = %s
            """,
            (source_id, r.source_record_ref),
        )

        ada = cur.fetchone()

        if ada is None:
            cur.execute(
                """
                INSERT INTO food_items
                    (category_id, food_name, food_type, latin_name)
                VALUES (%s, %s, %s, %s)
                RETURNING food_id
                """,
                food_values,
            )

            food_id = cur.fetchone()[0]

            columns = [
                "food_id",
                "source_id",
                "source_record_ref",
                *nutrition_columns,
            ]

            values = (
                food_id,
                source_id,
                r.source_record_ref,
                *nutrition_values,
            )

            placeholders = ", ".join(["%s"] * len(columns))

            cur.execute(
                f"""
                INSERT INTO food_nutrition_profiles
                    ({", ".join(columns)})
                VALUES ({placeholders})
                """,
                values,
            )

            baru += 1
            continue

        profile_id, food_id = ada

        cur.execute(
            """
            UPDATE food_items
            SET category_id = %s,
                food_name = %s,
                food_type = %s,
                latin_name = %s,
                updated_at = now()
            WHERE food_id = %s
              AND (category_id, food_name, food_type, latin_name)
                  IS DISTINCT FROM (%s, %s, %s, %s)
            """,
            (*food_values, food_id, *food_values),
        )

        berubah = cur.rowcount

        assignments = ", ".join(
            f"{col} = %s" for col in nutrition_columns
        )

        columns = ", ".join(nutrition_columns)

        placeholders = ", ".join(
            ["%s"] * len(nutrition_columns)
        )

        cur.execute(
            f"""
            UPDATE food_nutrition_profiles
            SET {assignments}, updated_at = now()
            WHERE nutrition_profile_id = %s
              AND ({columns})
                  IS DISTINCT FROM ({placeholders})
            """,
            (
                *nutrition_values,
                profile_id,
                *nutrition_values,
            ),
        )

        berubah += cur.rowcount

        if berubah:
            diperbarui += 1
        else:
            sama += 1

    return baru, diperbarui, sama


def main():
    df = muat_csv()
    print(f"CSV: {len(df)} baris dari {CSV_PATH.name}")

    with sambung() as conn:  # commit otomatis kalau sukses, rollback kalau error
        with conn.cursor() as cur:
            cur.execute(SCHEMA_PATH.read_text(encoding="utf-8"))  # idempotent (IF NOT EXISTS)
            baru, diperbarui, sama = impor(cur, df)
            print(f"Baru: {baru} | diperbarui: {diperbarui} | tidak berubah: {sama}")

            cur.execute(
                """SELECT s.source_name, p.quality_status, count(*)
                   FROM food_nutrition_profiles p
                   JOIN nutrition_data_sources s USING (source_id)
                   GROUP BY 1, 2 ORDER BY 1, 2"""
            )
            print("\nIsi database sekarang (sumber, status kualitas, jumlah):")
            for sumber, status, jumlah in cur.fetchall():
                print(f"  {sumber:<6} {status:<13} {jumlah}")


if __name__ == "__main__":
    main()
