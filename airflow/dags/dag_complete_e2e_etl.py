"""Airflow DAG: Complete End-to-End RetailFlow ETL + dbt Transformation Pipeline."""

from airflow.models.param import Param
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator
from common_dag_utils import (
    DAG_START_DATE,
    DEFAULT_DAG_ARGS,
    execute_retailflow_pipeline,
    log_execution_summary,
)

from airflow import DAG

with DAG(
    dag_id="retailflow_complete_e2e_etl",
    description="End-to-end orchestration: dimensions -> sales facts (CSV & API) -> dbt run -> dbt test.",
    default_args=DEFAULT_DAG_ARGS,
    start_date=DAG_START_DATE,
    schedule="0 3 * * *",
    catchup=False,
    max_active_runs=1,
    tags=["retailflow", "e2e", "dbt"],
    params={
        "full_refresh": Param(False, type="boolean", description="Ignore incremental watermarks"),
    },
) as dag:
    run_customers = PythonOperator(
        task_id="run_customers_etl",
        python_callable=execute_retailflow_pipeline,
        op_args=["customer_data_etl"],
    )

    run_products = PythonOperator(
        task_id="run_products_etl",
        python_callable=execute_retailflow_pipeline,
        op_args=["product_data_etl"],
    )

    run_orders_csv = PythonOperator(
        task_id="run_orders_csv_etl",
        python_callable=execute_retailflow_pipeline,
        op_args=["daily_sales_csv_etl"],
    )

    run_orders_api = PythonOperator(
        task_id="run_orders_api_etl",
        python_callable=execute_retailflow_pipeline,
        op_args=["external_sales_api_etl"],
    )

    run_dbt_models = BashOperator(
        task_id="run_dbt_transformations",
        bash_command="dbt run --project-dir /app/dbt --profiles-dir /app/dbt",
    )

    run_dbt_tests = BashOperator(
        task_id="run_dbt_tests",
        bash_command="dbt test --project-dir /app/dbt --profiles-dir /app/dbt",
    )

    complete_e2e = PythonOperator(
        task_id="complete_e2e_pipeline",
        python_callable=log_execution_summary,
        op_args=["complete_e2e_etl"],
    )

    [run_customers, run_products] >> run_orders_csv
    [run_customers, run_products] >> run_orders_api
    [run_orders_csv, run_orders_api] >> run_dbt_models >> run_dbt_tests >> complete_e2e
