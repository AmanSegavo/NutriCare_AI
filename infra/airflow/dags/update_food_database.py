from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.providers.postgres.hooks.postgres import PostgresHook
import pandas as pd
from validate_nutrition_data import validate_data

default_args = {
    'owner': 'nutricare',
    'depends_on_past': False,
    'email_on_failure': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=1),
}

def import_csv_to_postgres():
    file_path = '/opt/airflow/data/processed/makanan.csv'
    df = pd.read_csv(file_path)
    
    # Koneksi ke Postgres menggunakan Hook Airflow
    pg_hook = PostgresHook(postgres_conn_id='nutricare_db')
    engine = pg_hook.get_sqlalchemy_engine()
    
    # Masukkan data ke tabel food_nutrition
    df.to_sql('food_nutrition', engine, if_exists='replace', index=False, method='multi')
    print("✅ Data berhasil dimasukkan ke PostgreSQL!")

with DAG(
    'update_food_database',
    default_args=default_args,
    description='Pipeline validasi dan import data makanan ke Postgres',
    schedule_interval='@daily',
    start_date=datetime(2026, 12, 1),
    catchup=False,
    tags=['nutricare', 'data'],
) as dag:

    task_validate = PythonOperator(
        task_id='validate_data',
        python_callable=validate_data,
    )

    task_import = PythonOperator(
        task_id='import_to_postgres',
        python_callable=import_csv_to_postgres,
    )

    # Urutan eksekusi
    task_validate >> task_import