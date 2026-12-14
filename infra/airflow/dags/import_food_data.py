from datetime import datetime
from airflow import DAG
from airflow.operators.bash import BashOperator

with DAG(
    'import_food_data',
    start_date=datetime(2026, 12, 1),
    schedule_interval='@daily',
    catchup=False,
    tags=['nutricare', 'data'],
) as dag:


    validate_task = BashOperator(
        task_id='validate_nutrition_data',
        bash_command='python /opt/airflow/scripts/validate_nutrition_data.py',
    )

  
    import_task = BashOperator(
        task_id='import_food_database',
        bash_command='python /opt/airflow/scripts/import_food_database.py',
    )


    validate_task >> import_task