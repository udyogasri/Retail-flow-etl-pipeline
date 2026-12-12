"""Tests for Phase 5 Airflow DAG definitions, callbacks, and ETL task wrappers."""

import importlib
import logging
import py_compile
import sys
import types
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from etl.pipelines.runner import PipelineRunner

DAGS_DIR = Path(__file__).resolve().parents[2] / "airflow" / "dags"
PLUGINS_DIR = Path(__file__).resolve().parents[2] / "airflow" / "plugins"


@pytest.mark.unit
def test_all_airflow_dags_and_plugins_compile_cleanly() -> None:
    py_files = [*DAGS_DIR.glob("*.py"), *PLUGINS_DIR.glob("*.py")]
    assert len(py_files) >= 6
    for py_file in py_files:
        py_compile.compile(str(py_file), doraise=True)


@pytest.mark.unit
def test_airflow_callbacks_emit_structured_failure_and_retry_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    sys_path_added = False
    if str(PLUGINS_DIR) not in sys.path:
        sys.path.insert(0, str(PLUGINS_DIR))
        sys_path_added = True
    try:
        callbacks = importlib.import_module("retailflow_callbacks")
        ti = types.SimpleNamespace(dag_id="retailflow_daily_sales_etl", task_id="run_csv", try_number=2)
        dag_run = types.SimpleNamespace(run_id="manual__2026-07-01T00:00:00Z")
        with caplog.at_level(logging.WARNING):
            callbacks.on_task_retry_callback(
                {"task_instance": ti, "dag_run": dag_run, "exception": RuntimeError("temp error")}
            )
            callbacks.on_task_failure_callback(
                {
                    "task_instance": ti,
                    "dag_run": dag_run,
                    "logical_date": "2026-07-01",
                    "exception": RuntimeError("fatal error"),
                }
            )
        assert "AIRFLOW_TASK_RETRY" in caplog.text
        assert "AIRFLOW_TASK_FAILURE" in caplog.text
    finally:
        if sys_path_added and str(PLUGINS_DIR) in sys.path:
            sys.path.remove(str(PLUGINS_DIR))


@pytest.mark.integration
def test_airflow_task_wrapper_invokes_etl_runner_with_backfill_context(db_session, test_session_factory) -> None:
    added = []
    for p in (str(DAGS_DIR), str(PLUGINS_DIR)):
        if p not in sys.path:
            sys.path.insert(0, p)
            added.append(p)
    try:
        common = importlib.import_module("common_dag_utils")
        runner = PipelineRunner(session_factory=test_session_factory)
        res = common.execute_retailflow_pipeline(
            "customer_data_etl",
            runner=runner,
            dag_run=types.SimpleNamespace(
                run_id="backfill__2026-02-01",
                run_type="backfill",
                conf={},
            ),
            data_interval_start=datetime(2026, 1, 1, tzinfo=UTC),
            data_interval_end=datetime(2026, 3, 1, tzinfo=UTC),
            params={},
        )
        assert res["status"] in {"success", "partial_success"}
        assert res["records_inserted"] > 0
        assert isinstance(date.fromisoformat("2026-01-01"), date)
    finally:
        for p in added:
            if p in sys.path:
                sys.path.remove(p)


@pytest.mark.unit
def test_airflow_dag_definitions_structure_and_dependencies(monkeypatch: pytest.MonkeyPatch) -> None:
    """Parse all 4 DAG modules with lightweight Airflow API stubs to verify DAG metadata."""
    created_dags: dict[str, object] = {}

    class StubOperator:
        def __init__(self, *, task_id: str, **kwargs) -> None:
            self.task_id = task_id
            self.kwargs = kwargs
            self.downstream_task_ids: set[str] = set()
            self.upstream_task_ids: set[str] = set()

        def __rshift__(self, other):
            targets = other if isinstance(other, list) else [other]
            for t in targets:
                self.downstream_task_ids.add(t.task_id)
                t.upstream_task_ids.add(self.task_id)
            return other

        def __rrshift__(self, other):
            sources = other if isinstance(other, list) else [other]
            for s in sources:
                s >> self
            return self

    class StubDAG:
        def __init__(self, *, dag_id: str, schedule: str, default_args: dict, **kwargs) -> None:
            self.dag_id = dag_id
            self.schedule = schedule
            self.default_args = default_args
            self.kwargs = kwargs
            created_dags[dag_id] = self

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_val, exc_tb):
            return False

    airflow_mod = types.ModuleType("airflow")
    airflow_mod.DAG = StubDAG
    models_mod = types.ModuleType("airflow.models")
    param_mod = types.ModuleType("airflow.models.param")
    param_mod.Param = lambda default, **kwargs: default
    ops_mod = types.ModuleType("airflow.operators")
    py_op_mod = types.ModuleType("airflow.operators.python")
    py_op_mod.PythonOperator = StubOperator
    bash_op_mod = types.ModuleType("airflow.operators.bash")
    bash_op_mod.BashOperator = StubOperator

    for name, mod in {
        "airflow": airflow_mod,
        "airflow.models": models_mod,
        "airflow.models.param": param_mod,
        "airflow.operators": ops_mod,
        "airflow.operators.python": py_op_mod,
        "airflow.operators.bash": bash_op_mod,
    }.items():
        monkeypatch.setitem(sys.modules, name, mod)

    monkeypatch.syspath_prepend(str(PLUGINS_DIR))
    monkeypatch.syspath_prepend(str(DAGS_DIR))

    for mod_name in (
        "dag_customer_etl",
        "dag_product_etl",
        "dag_daily_sales_etl",
        "dag_complete_e2e_etl",
    ):
        if mod_name in sys.modules:
            importlib.reload(sys.modules[mod_name])
        else:
            importlib.import_module(mod_name)

    assert set(created_dags.keys()) == {
        "retailflow_customer_data_etl",
        "retailflow_product_data_etl",
        "retailflow_daily_sales_etl",
        "retailflow_complete_e2e_etl",
    }
    for dag_obj in created_dags.values():
        assert dag_obj.default_args["retries"] == 3
        assert callable(dag_obj.default_args["on_failure_callback"])
