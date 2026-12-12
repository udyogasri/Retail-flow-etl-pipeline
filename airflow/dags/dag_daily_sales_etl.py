"""Airflow DAG: Daily Sales ETL (CSV + External REST API)."""

from airflow.models.param import Param
from airflow.operators.python import PythonOperator
from common_dag_utils import (
    DAG_START_DATE,
    DEFAULT_DAG_ARGS,
    execute_retailflow_pipeline,
    log_execution_summary,
    verify_source_file_task,
)

from airflow import DAG

with DAG(
    dag_id="retailflow_daily_sales_etl",
    description="Orchestrates daily sales ingestion from CSV files and external REST API into fact_sales.",
    default_args=DEFAULT_DAG_ARGS,
    start_date=DAG_START_DATE,
    schedule="0 2 * * *",
    catchup=False,
    max_active_runs=1,
    tags=["retailflow", "sales", "fact"],
    params={
        "full_refresh": Param(False, type="boolean", description="Ignore incremental watermarks"),
        "source_path": Param("", type=["string", "null"], description="Optional CSV file path override"),
    },
) as dag:
    check_orders_csv = PythonOperator(
        task_id="verify_orders_csv_source",
        python_callable=verify_source_file_task,
        op_args=["data/sample/orders.csv"],
    )

    run_csv_sales = PythonOperator(
        task_id="run_daily_sales_csv_etl",
        python_callable=execute_retailflow_pipeline,
        op_args=["daily_sales_csv_etl"],
    )

    run_api_sales = PythonOperator(
        task_id="run_external_sales_api_etl",
        python_callable=execute_retailflow_pipeline,
        op_args=["external_sales_api_etl"],
    )

    summarize_sales = PythonOperator(
        task_id="summarize_daily_sales_run",
        python_callable=log_execution_summary,
        op_args=["daily_sales_etl"],
    )

    check_orders_csv >> [run_csv_sales, run_api_sales] >> summarize_sales
