from datetime import datetime
from airflow import DAG
from airflow.operators.empty import EmptyOperator

with DAG(
    'daily_nutrition_analytics',
    start_date=datetime(2026, 12, 1),
    schedule_interval='@daily',
    catchup=False,
    tags=['nutricare', 'analytics'],
) as dag:
    
    start = EmptyOperator(task_id='start')
    end = EmptyOperator(task_id='end')
    
    start >> end