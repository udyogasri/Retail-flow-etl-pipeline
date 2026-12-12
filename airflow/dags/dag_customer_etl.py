"""Airflow DAG: Customer Master Data ETL."""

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
    dag_id="retailflow_customer_data_etl",
    description="Orchestrates customer CSV extraction, normalization, Pandera validation, and dim_customer load.",
    default_args=DEFAULT_DAG_ARGS,
    start_date=DAG_START_DATE,
    schedule="0 1 * * *",
    catchup=False,
    max_active_runs=1,
    tags=["retailflow", "customers", "dimension"],
    params={
        "full_refresh": Param(False, type="boolean", description="Ignore incremental watermarks"),
        "source_path": Param("", type=["string", "null"], description="Optional source file path override"),
    },
) as dag:
    check_source = PythonOperator(
        task_id="verify_customer_source",
        python_callable=verify_source_file_task,
        op_args=["data/sample/customers.csv"],
    )

    run_customer_etl = PythonOperator(
        task_id="run_customer_etl",
        python_callable=execute_retailflow_pipeline,
        op_args=["customer_data_etl"],
    )

    summarize_run = PythonOperator(
        task_id="summarize_customer_run",
        python_callable=log_execution_summary,
        op_args=["customer_data_etl"],
    )

    check_source >> run_customer_etl >> summarize_run
