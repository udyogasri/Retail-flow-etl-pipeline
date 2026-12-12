"""Pipeline DAG structure and live execution status graph builder."""

import re
import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.operations import (
    DataQualityResult,
    PipelineConfig,
    PipelineRun,
    PipelineRunLog,
    RejectedRecord,
)
from app.repositories.pipeline_repo import PipelineRepository
from app.repositories.run_repo import RunRepository
from app.schemas.pipeline import (
    GraphNodeStatus,
    PipelineGraphEdge,
    PipelineGraphLogEntry,
    PipelineGraphNode,
    PipelineGraphRead,
    PipelineGraphRunOption,
)

_EXTRACT_RE = re.compile(r"Extracted\s+(\d+)\s+(\w+)\s+rows\s+from\s+'([^']+)'")
_SKIP_RE = re.compile(r"Incremental skip for\s+(\w+):\s+'([^']+)'")
_LOAD_RE = re.compile(
    r"Loaded\s+(\w+):\s+staging\(ins=(\d+),\s+upd=(\d+)\),\s+warehouse\(ins=(\d+),\s+upd=(\d+),\s+unch=(\d+)\)"
)


@dataclass
class _StageTelemetry:
    extracted: int | None = None
    skipped: bool = False
    staging_inserted: int = 0
    staging_updated: int = 0
    warehouse_inserted: int = 0
    warehouse_updated: int = 0
    warehouse_unchanged: int = 0
    source_name: str | None = None
    logs: list[PipelineGraphLogEntry] = field(default_factory=list)
    has_load_log: bool = False


class PipelineGraphService:
    """Builds DAG node-edge topologies enriched with live PostgreSQL run telemetry."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.pipeline_repo = PipelineRepository(db)
        self.run_repo = RunRepository(db)

    def get_pipeline_graph(
        self,
        pipeline_id: uuid.UUID,
        run_id: uuid.UUID | None = None,
    ) -> PipelineGraphRead:
        """Return DAG nodes, directed edges, and run overlay for the requested pipeline."""
        pipeline = self.pipeline_repo.get_by_id(pipeline_id)
        if not pipeline:
            raise NotFoundError("Pipeline", pipeline_id)

        recent_runs, _ = self.run_repo.list_runs(
            page=1,
            page_size=15,
            pipeline_id=pipeline_id,
            sort_by="start_time",
            sort_order="desc",
        )

        selected_run: PipelineRun | None = None
        if run_id is not None:
            selected_run = self.run_repo.get_by_id(run_id)
            if not selected_run or selected_run.pipeline_id != pipeline_id:
                raise NotFoundError("PipelineRun", run_id)
        elif recent_runs:
            selected_run = recent_runs[0]

        available_runs = [
            PipelineGraphRunOption(
                run_id=r.run_id,
                status=r.status,
                trigger_type=r.trigger_type,
                start_time=r.start_time,
                records_extracted=r.records_extracted,
                records_processed=r.records_processed,
                records_rejected=r.records_rejected,
            )
            for r in recent_runs
        ]

        if pipeline.pipeline_type == "full_e2e":
            nodes, edges = self._build_composite_graph(pipeline, selected_run)
        else:
            nodes, edges = self._build_single_entity_graph(pipeline, selected_run)

        return PipelineGraphRead(
            pipeline_id=pipeline.id,
            pipeline_name=pipeline.name,
            pipeline_type=pipeline.pipeline_type,
            selected_run_id=selected_run.run_id if selected_run else None,
            selected_run_status=selected_run.status if selected_run else None,
            selected_run_start_time=selected_run.start_time if selected_run else None,
            selected_run_duration_seconds=(
                float(selected_run.duration_seconds)
                if selected_run and selected_run.duration_seconds is not None
                else None
            ),
            available_runs=available_runs,
            nodes=nodes,
            edges=edges,
        )

    def _collect_run_artifacts(
        self,
        run_id: uuid.UUID,
    ) -> tuple[
        list[PipelineRunLog],
        dict[str, int],
        dict[str, list[str]],
        dict[str, dict[str, int]],
    ]:
        logs = list(
            self.db.scalars(
                select(PipelineRunLog)
                .where(PipelineRunLog.run_id == run_id)
                .order_by(PipelineRunLog.logged_at.asc(), PipelineRunLog.id.asc())
            ).all()
        )

        rej_rows = self.db.execute(
            select(RejectedRecord.entity_name, func.count().label("cnt"))
            .where(RejectedRecord.run_id == run_id)
            .group_by(RejectedRecord.entity_name)
        ).all()
        rej_counts = {str(r.entity_name): int(r.cnt) for r in rej_rows}

        rej_reasons: dict[str, list[str]] = {}
        sample_rej = self.db.execute(
            select(RejectedRecord.entity_name, RejectedRecord.rejection_reason)
            .where(RejectedRecord.run_id == run_id)
            .limit(20)
        ).all()
        for r in sample_rej:
            rej_reasons.setdefault(str(r.entity_name), [])
            if str(r.rejection_reason) not in rej_reasons[str(r.entity_name)]:
                rej_reasons[str(r.entity_name)].append(str(r.rejection_reason))

        dq_rows = self.db.execute(
            select(
                DataQualityResult.entity_name,
                DataQualityResult.status,
                func.count().label("cnt"),
            )
            .where(DataQualityResult.run_id == run_id)
            .group_by(DataQualityResult.entity_name, DataQualityResult.status)
        ).all()
        dq_summary: dict[str, dict[str, int]] = {}
        for r in dq_rows:
            ent = str(r.entity_name)
            dq_summary.setdefault(ent, {"passed": 0, "warning": 0, "failed": 0})
            st = str(r.status).lower()
            dq_summary[ent][st] = dq_summary[ent].get(st, 0) + int(r.cnt)

        return logs, rej_counts, rej_reasons, dq_summary

    def _to_log_entry(self, log: PipelineRunLog) -> PipelineGraphLogEntry:
        return PipelineGraphLogEntry(
            task_name=log.task_name,
            severity=log.severity,
            message=log.message,
            logged_at=log.logged_at,
        )

    def _parse_single_stage(
        self,
        logs: list[PipelineRunLog],
        entity: str,
    ) -> tuple[_StageTelemetry, list[PipelineGraphLogEntry], list[PipelineGraphLogEntry]]:
        stage = _StageTelemetry()
        validate_logs: list[PipelineGraphLogEntry] = []
        error_logs: list[PipelineGraphLogEntry] = []
        for log in logs:
            entry = self._to_log_entry(log)
            if log.severity in ("ERROR", "CRITICAL"):
                error_logs.append(entry)
            if log.task_name == f"extract_{entity}":
                stage.logs.append(entry)
                if m := _EXTRACT_RE.search(log.message):
                    stage.extracted = int(m.group(1))
                    stage.source_name = m.group(3)
                elif m := _SKIP_RE.search(log.message):
                    stage.skipped = True
                    stage.extracted = 0
                    stage.source_name = m.group(2)
            elif log.task_name == f"validate_{entity}":
                validate_logs.append(entry)
            elif log.task_name == f"load_{entity}":
                stage.logs.append(entry)
                stage.has_load_log = True
                if m := _LOAD_RE.search(log.message):
                    stage.staging_inserted = int(m.group(2))
                    stage.staging_updated = int(m.group(3))
                    stage.warehouse_inserted = int(m.group(4))
                    stage.warehouse_updated = int(m.group(5))
                    stage.warehouse_unchanged = int(m.group(6))
        return stage, validate_logs, error_logs

    def _build_single_entity_graph(
        self,
        pipeline: PipelineConfig,
        run: PipelineRun | None,
    ) -> tuple[list[PipelineGraphNode], list[PipelineGraphEdge]]:
        entity_map = {
            "customers_csv": ("customers", "analytics.dim_customer", "Extract Customers Source"),
            "products_csv": ("products", "analytics.dim_product", "Extract Products Source"),
            "orders_csv": ("orders", "analytics.fact_sales", "Extract Orders File"),
            "orders_api": ("orders", "analytics.fact_sales", "Extract Orders REST API"),
        }
        entity, wh_table, extract_label = entity_map.get(
            pipeline.pipeline_type,
            ("orders", "analytics.fact_sales", "Extract Source"),
        )
        source_display = pipeline.source_path_or_url or f"data/sample/{entity}.csv"
        raw_table = f"raw.raw_{entity}"
        stg_table = f"staging.stg_{entity}"

        edges = [
            PipelineGraphEdge(id="e1", source="extract", target="raw_load", kind="main"),
            PipelineGraphEdge(id="e2", source="raw_load", target="transform", kind="main"),
            PipelineGraphEdge(id="e3", source="transform", target="validate", kind="main"),
            PipelineGraphEdge(id="e4", source="validate", target="warehouse_load", kind="main", label="valid"),
            PipelineGraphEdge(
                id="e5",
                source="validate",
                target="quarantine",
                kind="quarantine",
                label="rejected",
            ),
        ]

        if run is None:
            return [
                PipelineGraphNode(
                    id="extract",
                    label=extract_label,
                    subtitle=f"{pipeline.source_type.upper()} extraction",
                    stage_type="extract",
                    entity=entity,
                    table_or_source=source_display,
                    column=0,
                    row=0,
                    status="idle",
                ),
                PipelineGraphNode(
                    id="raw_load",
                    label="Raw Landing",
                    subtitle="Untouched JSONB payload",
                    stage_type="raw",
                    entity=entity,
                    table_or_source=raw_table,
                    column=1,
                    row=0,
                    status="idle",
                ),
                PipelineGraphNode(
                    id="transform",
                    label="Transform & Normalize",
                    subtitle="Headers, dates & dedup",
                    stage_type="transform",
                    entity=entity,
                    table_or_source=f"etl.transform.{entity}_transformer",
                    column=2,
                    row=0,
                    status="idle",
                ),
                PipelineGraphNode(
                    id="validate",
                    label="Pandera & DQ Gate",
                    subtitle="Schema + FK checks",
                    stage_type="validate",
                    entity=entity,
                    table_or_source="operations.data_quality_results",
                    column=3,
                    row=0,
                    status="idle",
                ),
                PipelineGraphNode(
                    id="warehouse_load",
                    label="Staging & Star Schema",
                    subtitle="ON CONFLICT upserts + watermarks",
                    stage_type="load",
                    entity=entity,
                    table_or_source=f"{stg_table} -> {wh_table}",
                    column=4,
                    row=0,
                    status="idle",
                ),
                PipelineGraphNode(
                    id="quarantine",
                    label="Quarantine Sink",
                    subtitle="Rejected payloads & reasons",
                    stage_type="quarantine",
                    entity=entity,
                    table_or_source="operations.rejected_records",
                    column=4,
                    row=1,
                    status="idle",
                ),
            ], edges

        logs, rej_counts, rej_reasons, dq_summary = self._collect_run_artifacts(run.run_id)
        stage, validate_logs, error_logs = self._parse_single_stage(logs, entity)
        ent_rej = rej_counts.get(entity, run.records_rejected)
        ent_dq = dq_summary.get(entity, {"passed": 0, "warning": 0, "failed": 0})
        extracted = stage.extracted if stage.extracted is not None else run.records_extracted
        processed = run.records_processed
        wh_total = stage.warehouse_inserted + stage.warehouse_updated + stage.warehouse_unchanged

        if run.status in ("pending", "running", "retrying"):
            base_status: GraphNodeStatus = "running" if run.status == "running" else "pending"
            ext_status: GraphNodeStatus = "success" if stage.extracted is not None else base_status
            raw_status: GraphNodeStatus = "success" if stage.has_load_log else base_status
            trn_status: GraphNodeStatus = "success" if stage.has_load_log else base_status
            val_status: GraphNodeStatus = "success" if stage.has_load_log else base_status
            load_status: GraphNodeStatus = "success" if stage.has_load_log else base_status
            quar_status: GraphNodeStatus = "warning" if ent_rej > 0 else "idle"
        elif run.status == "failed":
            ext_status = "success" if stage.extracted is not None else "failed"
            raw_status = "success" if stage.has_load_log else ("failed" if stage.extracted is not None else "skipped")
            trn_status = "success" if stage.has_load_log else ("skipped" if stage.extracted is None else "failed")
            val_status = "warning" if ent_rej > 0 else ("success" if stage.has_load_log else "skipped")
            load_status = "success" if stage.has_load_log else "skipped"
            quar_status = "warning" if ent_rej > 0 else "skipped"
        elif stage.skipped:
            ext_status = "skipped"
            raw_status = "skipped"
            trn_status = "skipped"
            val_status = "skipped"
            load_status = "skipped"
            quar_status = "idle"
        else:
            ext_status = "success"
            raw_status = "success" if extracted > 0 else "skipped"
            trn_status = "success" if extracted > 0 else "skipped"
            val_status = "warning" if ent_rej > 0 else ("success" if extracted > 0 else "skipped")
            load_status = "success" if extracted > 0 else "skipped"
            quar_status = "warning" if ent_rej > 0 else "idle"

        extract_logs = [entry for entry in stage.logs if entry.task_name.startswith("extract_")] + error_logs
        load_logs = [entry for entry in stage.logs if entry.task_name.startswith("load_")]

        return [
            PipelineGraphNode(
                id="extract",
                label=extract_label,
                subtitle="Incremental checksum skip" if stage.skipped else f"{pipeline.source_type.upper()} extraction",
                stage_type="extract",
                entity=entity,
                table_or_source=stage.source_name or source_display,
                column=0,
                row=0,
                status=ext_status,
                records_in=extracted,
                records_out=extracted,
                details={"skipped": stage.skipped, "error": run.error_message if ext_status == "failed" else None},
                logs=extract_logs,
            ),
            PipelineGraphNode(
                id="raw_load",
                label="Raw Landing",
                subtitle="Untouched JSONB payload",
                stage_type="raw",
                entity=entity,
                table_or_source=raw_table,
                column=1,
                row=0,
                status=raw_status,
                records_in=extracted,
                records_out=0 if stage.skipped else extracted,
                details={"table": raw_table},
                logs=extract_logs[:2],
            ),
            PipelineGraphNode(
                id="transform",
                label="Transform & Normalize",
                subtitle="Headers, dates & dedup",
                stage_type="transform",
                entity=entity,
                table_or_source=f"etl.transform.{entity}_transformer",
                column=2,
                row=0,
                status=trn_status,
                records_in=0 if stage.skipped else extracted,
                records_out=processed + ent_rej if extracted > 0 else 0,
                details={"entity": entity},
                logs=validate_logs,
            ),
            PipelineGraphNode(
                id="validate",
                label="Pandera & DQ Gate",
                subtitle="Schema + FK checks",
                stage_type="validate",
                entity=entity,
                table_or_source="operations.data_quality_results",
                column=3,
                row=0,
                status=val_status,
                records_in=0 if stage.skipped else extracted,
                records_out=processed,
                records_rejected=ent_rej,
                details={"dq_checks": ent_dq},
                logs=validate_logs,
            ),
            PipelineGraphNode(
                id="warehouse_load",
                label="Staging & Star Schema",
                subtitle="ON CONFLICT upserts + watermarks",
                stage_type="load",
                entity=entity,
                table_or_source=f"{stg_table} -> {wh_table}",
                column=4,
                row=0,
                status=load_status,
                records_in=processed,
                records_out=wh_total or run.records_inserted + run.records_updated,
                details={
                    "staging_inserted": stage.staging_inserted,
                    "staging_updated": stage.staging_updated,
                    "warehouse_inserted": stage.warehouse_inserted,
                    "warehouse_updated": stage.warehouse_updated,
                    "warehouse_unchanged": stage.warehouse_unchanged,
                },
                logs=load_logs,
            ),
            PipelineGraphNode(
                id="quarantine",
                label="Quarantine Sink",
                subtitle="Rejected payloads & reasons",
                stage_type="quarantine",
                entity=entity,
                table_or_source="operations.rejected_records",
                column=4,
                row=1,
                status=quar_status,
                records_rejected=ent_rej,
                details={"sample_reasons": rej_reasons.get(entity, [])},
                logs=validate_logs,
            ),
        ], edges

    def _get_dbt_marts_status(self) -> tuple[GraphNodeStatus, int | None, dict[str, Any]]:
        if not self.db.bind or self.db.bind.dialect.name != "postgresql":
            return "idle", None, {"note": "dbt marts inspection applies to PostgreSQL warehouse"}
        try:
            tables = self.db.execute(
                text(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'dbt_marts'
                      AND table_name IN ('fct_sales', 'agg_daily_sales', 'agg_monthly_sales')
                    """
                )
            ).scalars().all()
            if len(tables) < 3:
                return "idle", None, {"note": "Run dbt run --project-dir dbt to materialize marts"}
            fct_count = int(self.db.execute(text("SELECT COUNT(*) FROM dbt_marts.fct_sales")).scalar() or 0)
            daily_count = int(self.db.execute(text("SELECT COUNT(*) FROM dbt_marts.agg_daily_sales")).scalar() or 0)
            monthly_count = int(self.db.execute(text("SELECT COUNT(*) FROM dbt_marts.agg_monthly_sales")).scalar() or 0)
            return (
                "success" if fct_count > 0 else "idle",
                fct_count,
                {
                    "fct_sales_rows": fct_count,
                    "agg_daily_sales_rows": daily_count,
                    "agg_monthly_sales_rows": monthly_count,
                },
            )
        except Exception:
            return "idle", None, {"note": "dbt marts not initialized"}

    def _parse_e2e_stages(
        self, logs: list[PipelineRunLog]
    ) -> tuple[dict[str, _StageTelemetry], dict[str, list[PipelineGraphLogEntry]], list[PipelineGraphLogEntry]]:
        stages: dict[str, _StageTelemetry] = {
            "customers": _StageTelemetry(),
            "products": _StageTelemetry(),
            "orders_csv": _StageTelemetry(),
            "orders_api": _StageTelemetry(),
        }
        validate_logs: dict[str, list[PipelineGraphLogEntry]] = {"customers": [], "products": [], "orders": []}
        error_logs: list[PipelineGraphLogEntry] = []

        order_extract_target = "orders_csv"
        for log in logs:
            entry = self._to_log_entry(log)
            if log.severity in ("ERROR", "CRITICAL"):
                error_logs.append(entry)
            if log.task_name in ("extract_customers", "extract_products"):
                ent = log.task_name.removeprefix("extract_")
                stages[ent].logs.append(entry)
                if m := _EXTRACT_RE.search(log.message):
                    stages[ent].extracted = int(m.group(1))
                    stages[ent].source_name = m.group(3)
                elif m := _SKIP_RE.search(log.message):
                    stages[ent].skipped = True
                    stages[ent].extracted = 0
                    stages[ent].source_name = m.group(2)
            elif log.task_name in ("load_customers", "load_products"):
                ent = log.task_name.removeprefix("load_")
                stages[ent].logs.append(entry)
                stages[ent].has_load_log = True
                if m := _LOAD_RE.search(log.message):
                    stages[ent].staging_inserted = int(m.group(2))
                    stages[ent].staging_updated = int(m.group(3))
                    stages[ent].warehouse_inserted = int(m.group(4))
                    stages[ent].warehouse_updated = int(m.group(5))
                    stages[ent].warehouse_unchanged = int(m.group(6))
            elif log.task_name == "extract_orders":
                is_api = "/v1/orders" in log.message or "http" in log.message.lower()
                bucket = "orders_api" if is_api else "orders_csv"
                order_extract_target = bucket
                stages[bucket].logs.append(entry)
                if m := _EXTRACT_RE.search(log.message):
                    stages[bucket].extracted = int(m.group(1))
                    stages[bucket].source_name = m.group(3)
                elif m := _SKIP_RE.search(log.message):
                    stages[bucket].skipped = True
                    stages[bucket].extracted = 0
                    stages[bucket].source_name = m.group(2)
            elif log.task_name == "load_orders":
                bucket = order_extract_target
                if stages[bucket].has_load_log and not stages["orders_api"].has_load_log:
                    bucket = "orders_api"
                stages[bucket].logs.append(entry)
                stages[bucket].has_load_log = True
                if m := _LOAD_RE.search(log.message):
                    stages[bucket].staging_inserted = int(m.group(2))
                    stages[bucket].staging_updated = int(m.group(3))
                    stages[bucket].warehouse_inserted = int(m.group(4))
                    stages[bucket].warehouse_updated = int(m.group(5))
                    stages[bucket].warehouse_unchanged = int(m.group(6))
            elif log.task_name.startswith("validate_"):
                ent = log.task_name.removeprefix("validate_")
                validate_logs.setdefault(ent, []).append(entry)

        return stages, validate_logs, error_logs

    def _build_composite_graph(
        self,
        pipeline: PipelineConfig,
        run: PipelineRun | None,
    ) -> tuple[list[PipelineGraphNode], list[PipelineGraphEdge]]:
        edges = [
            PipelineGraphEdge(id="c_e1", source="cust_extract", target="cust_load", kind="main"),
            PipelineGraphEdge(id="c_e2", source="prod_extract", target="prod_load", kind="main"),
            PipelineGraphEdge(id="c_e3", source="cust_load", target="orders_csv_extract", kind="dependency"),
            PipelineGraphEdge(id="c_e4", source="prod_load", target="orders_csv_extract", kind="dependency"),
            PipelineGraphEdge(id="c_e5", source="cust_load", target="orders_api_extract", kind="dependency"),
            PipelineGraphEdge(id="c_e6", source="prod_load", target="orders_api_extract", kind="dependency"),
            PipelineGraphEdge(id="c_e7", source="orders_csv_extract", target="orders_validate", kind="main"),
            PipelineGraphEdge(id="c_e8", source="orders_api_extract", target="orders_validate", kind="main"),
            PipelineGraphEdge(
                id="c_e9",
                source="orders_validate",
                target="fact_sales_load",
                kind="main",
                label="valid facts",
            ),
            PipelineGraphEdge(
                id="c_e10",
                source="orders_validate",
                target="quarantine",
                kind="quarantine",
                label="rejected",
            ),
            PipelineGraphEdge(id="c_e11", source="fact_sales_load", target="dbt_marts", kind="main"),
        ]

        dbt_status, dbt_rows, dbt_details = self._get_dbt_marts_status()

        if run is None:
            return [
                PipelineGraphNode(
                    id="cust_extract",
                    label="Extract Customers CSV",
                    subtitle="Raw landing + checksum",
                    stage_type="extract",
                    entity="customers",
                    table_or_source="data/sample/customers.csv -> raw.raw_customers",
                    column=0,
                    row=0,
                    status="idle",
                ),
                PipelineGraphNode(
                    id="prod_extract",
                    label="Extract Products CSV",
                    subtitle="Raw landing + checksum",
                    stage_type="extract",
                    entity="products",
                    table_or_source="data/sample/products.csv -> raw.raw_products",
                    column=0,
                    row=1,
                    status="idle",
                ),
                PipelineGraphNode(
                    id="cust_load",
                    label="Load Customer Dim",
                    subtitle="Validate & upsert dimension",
                    stage_type="load",
                    entity="customers",
                    table_or_source="staging.stg_customers -> analytics.dim_customer",
                    column=1,
                    row=0,
                    status="idle",
                ),
                PipelineGraphNode(
                    id="prod_load",
                    label="Load Product Dim",
                    subtitle="Validate & upsert dimension",
                    stage_type="load",
                    entity="products",
                    table_or_source="staging.stg_products -> analytics.dim_product",
                    column=1,
                    row=1,
                    status="idle",
                ),
                PipelineGraphNode(
                    id="orders_csv_extract",
                    label="Orders CSV Pipeline",
                    subtitle="Extract CSV -> stg_orders",
                    stage_type="extract",
                    entity="orders",
                    table_or_source="data/sample/orders.csv -> staging.stg_orders",
                    column=2,
                    row=0,
                    status="idle",
                ),
                PipelineGraphNode(
                    id="orders_api_extract",
                    label="Orders REST API",
                    subtitle="Paginated /v1/orders + watermark",
                    stage_type="extract",
                    entity="orders",
                    table_or_source="/v1/orders -> staging.stg_orders",
                    column=2,
                    row=1,
                    status="idle",
                ),
                PipelineGraphNode(
                    id="orders_validate",
                    label="Validate & FK Resolve",
                    subtitle="Pandera + Customer/Product keys",
                    stage_type="validate",
                    entity="orders",
                    table_or_source="operations.data_quality_results",
                    column=3,
                    row=0,
                    status="idle",
                ),
                PipelineGraphNode(
                    id="fact_sales_load",
                    label="Load Fact Sales",
                    subtitle="Star schema + watermarks",
                    stage_type="load",
                    entity="orders",
                    table_or_source="analytics.fact_sales",
                    column=4,
                    row=0,
                    status="idle",
                ),
                PipelineGraphNode(
                    id="quarantine",
                    label="Quarantine Sink",
                    subtitle="Invalid & orphan records",
                    stage_type="quarantine",
                    entity="all",
                    table_or_source="operations.rejected_records",
                    column=4,
                    row=1,
                    status="idle",
                ),
                PipelineGraphNode(
                    id="dbt_marts",
                    label="dbt Warehouse Marts",
                    subtitle="fct_sales & daily/monthly aggs",
                    stage_type="dbt",
                    entity="analytics",
                    table_or_source="dbt_marts.* (8 models / 51 tests)",
                    column=5,
                    row=0,
                    status=dbt_status,
                    records_out=dbt_rows,
                    details=dbt_details,
                ),
            ], edges

        logs, rej_counts, rej_reasons, dq_summary = self._collect_run_artifacts(run.run_id)
        stages, val_logs, error_logs = self._parse_e2e_stages(logs)

        cust_s = stages["customers"]
        prod_s = stages["products"]
        csv_s = stages["orders_csv"]
        api_s = stages["orders_api"]

        cust_rej = rej_counts.get("customers", 0)
        prod_rej = rej_counts.get("products", 0)
        ord_rej = rej_counts.get("orders", 0)
        total_rej = sum(rej_counts.values()) or run.records_rejected

        def _node_status(st: _StageTelemetry, rej: int, active_load: bool = False) -> GraphNodeStatus:
            if run.status in ("pending", "running", "retrying"):
                if st.has_load_log or (not active_load and st.extracted is not None):
                    return "warning" if (active_load and rej > 0) else "success"
                return "running" if run.status == "running" else "pending"
            if run.status == "failed":
                if st.has_load_log or (not active_load and st.extracted is not None):
                    return "warning" if (active_load and rej > 0) else "success"
                return "failed" if error_logs else "skipped"
            if st.skipped:
                return "skipped"
            if active_load and rej > 0:
                return "warning"
            if st.extracted is None:
                return "skipped"
            return "success"

        csv_ext = csv_s.extracted or 0
        api_ext = api_s.extracted or 0
        ord_ext_total = csv_ext + api_ext
        ord_wh_total = (
            csv_s.warehouse_inserted
            + csv_s.warehouse_updated
            + csv_s.warehouse_unchanged
            + api_s.warehouse_inserted
            + api_s.warehouse_updated
            + api_s.warehouse_unchanged
        )

        cust_wh = cust_s.warehouse_inserted + cust_s.warehouse_updated + cust_s.warehouse_unchanged
        prod_wh = prod_s.warehouse_inserted + prod_s.warehouse_updated + prod_s.warehouse_unchanged

        ord_val_status: GraphNodeStatus
        fact_status: GraphNodeStatus
        if run.status in ("pending", "running", "retrying"):
            ord_val_status = "running" if run.status == "running" else "pending"
            fact_status = "pending"
        elif run.status == "failed" and not (csv_s.has_load_log or api_s.has_load_log):
            ord_val_status = "failed"
            fact_status = "skipped"
        elif csv_s.skipped and api_s.skipped:
            ord_val_status = "skipped"
            fact_status = "skipped"
        else:
            ord_val_status = "warning" if ord_rej > 0 else ("success" if ord_ext_total > 0 else "skipped")
            fact_status = "success" if (csv_s.has_load_log or api_s.has_load_log) else "skipped"

        return [
            PipelineGraphNode(
                id="cust_extract",
                label="Extract Customers CSV",
                subtitle="Incremental checksum skip" if cust_s.skipped else "Raw landing + checksum",
                stage_type="extract",
                entity="customers",
                table_or_source=f"{cust_s.source_name or 'customers.csv'} -> raw.raw_customers",
                column=0,
                row=0,
                status=_node_status(cust_s, 0),
                records_in=cust_s.extracted,
                records_out=cust_s.extracted,
                logs=[entry for entry in cust_s.logs if entry.task_name.startswith("extract_")],
            ),
            PipelineGraphNode(
                id="prod_extract",
                label="Extract Products CSV",
                subtitle="Incremental checksum skip" if prod_s.skipped else "Raw landing + checksum",
                stage_type="extract",
                entity="products",
                table_or_source=f"{prod_s.source_name or 'products.csv'} -> raw.raw_products",
                column=0,
                row=1,
                status=_node_status(prod_s, 0),
                records_in=prod_s.extracted,
                records_out=prod_s.extracted,
                logs=[entry for entry in prod_s.logs if entry.task_name.startswith("extract_")],
            ),
            PipelineGraphNode(
                id="cust_load",
                label="Load Customer Dim",
                subtitle="Validate & upsert dimension",
                stage_type="load",
                entity="customers",
                table_or_source="staging.stg_customers -> analytics.dim_customer",
                column=1,
                row=0,
                status=_node_status(cust_s, cust_rej, active_load=True),
                records_in=cust_s.extracted,
                records_out=cust_wh,
                records_rejected=cust_rej,
                details={"dq_checks": dq_summary.get("customers", {})},
                logs=(
                    [entry for entry in cust_s.logs if entry.task_name.startswith("load_")]
                    + val_logs.get("customers", [])
                ),
            ),
            PipelineGraphNode(
                id="prod_load",
                label="Load Product Dim",
                subtitle="Validate & upsert dimension",
                stage_type="load",
                entity="products",
                table_or_source="staging.stg_products -> analytics.dim_product",
                column=1,
                row=1,
                status=_node_status(prod_s, prod_rej, active_load=True),
                records_in=prod_s.extracted,
                records_out=prod_wh,
                records_rejected=prod_rej,
                details={"dq_checks": dq_summary.get("products", {})},
                logs=(
                    [entry for entry in prod_s.logs if entry.task_name.startswith("load_")]
                    + val_logs.get("products", [])
                ),
            ),
            PipelineGraphNode(
                id="orders_csv_extract",
                label="Orders CSV Pipeline",
                subtitle="Incremental checksum skip" if csv_s.skipped else "Extract CSV -> stg_orders",
                stage_type="extract",
                entity="orders",
                table_or_source=f"{csv_s.source_name or 'orders.csv'} -> staging.stg_orders",
                column=2,
                row=0,
                status=_node_status(csv_s, 0),
                records_in=csv_s.extracted,
                records_out=max(
                    csv_s.staging_inserted + csv_s.staging_updated,
                    csv_s.warehouse_inserted + csv_s.warehouse_updated + csv_s.warehouse_unchanged,
                ),
                logs=csv_s.logs,
            ),
            PipelineGraphNode(
                id="orders_api_extract",
                label="Orders REST API",
                subtitle="Paginated /v1/orders + watermark",
                stage_type="extract",
                entity="orders",
                table_or_source="/v1/orders -> staging.stg_orders",
                column=2,
                row=1,
                status=_node_status(api_s, 0),
                records_in=api_s.extracted,
                records_out=max(
                    api_s.staging_inserted + api_s.staging_updated,
                    api_s.warehouse_inserted + api_s.warehouse_updated + api_s.warehouse_unchanged,
                ),
                logs=api_s.logs,
            ),
            PipelineGraphNode(
                id="orders_validate",
                label="Validate & FK Resolve",
                subtitle="Pandera + Customer/Product keys",
                stage_type="validate",
                entity="orders",
                table_or_source="operations.data_quality_results",
                column=3,
                row=0,
                status=ord_val_status,
                records_in=ord_ext_total,
                records_out=max(0, ord_ext_total - ord_rej) if ord_ext_total > 0 else 0,
                records_rejected=ord_rej,
                details={"dq_checks": dq_summary.get("orders", {})},
                logs=val_logs.get("orders", []) + error_logs,
            ),
            PipelineGraphNode(
                id="fact_sales_load",
                label="Load Fact Sales",
                subtitle="Star schema + watermarks",
                stage_type="load",
                entity="orders",
                table_or_source="analytics.fact_sales",
                column=4,
                row=0,
                status=fact_status,
                records_in=max(0, ord_ext_total - ord_rej) if ord_ext_total > 0 else 0,
                records_out=ord_wh_total,
                details={
                    "csv_inserted": csv_s.warehouse_inserted,
                    "csv_unchanged": csv_s.warehouse_unchanged,
                    "api_inserted": api_s.warehouse_inserted,
                    "api_unchanged": api_s.warehouse_unchanged,
                },
                logs=[entry for entry in csv_s.logs + api_s.logs if entry.task_name.startswith("load_")],
            ),
            PipelineGraphNode(
                id="quarantine",
                label="Quarantine Sink",
                subtitle="Invalid & orphan records",
                stage_type="quarantine",
                entity="all",
                table_or_source="operations.rejected_records",
                column=4,
                row=1,
                status="warning" if total_rej > 0 else "idle",
                records_rejected=total_rej,
                details={
                    "by_entity": rej_counts,
                    "sample_reasons": rej_reasons,
                },
                logs=val_logs.get("customers", []) + val_logs.get("products", []) + val_logs.get("orders", []),
            ),
            PipelineGraphNode(
                id="dbt_marts",
                label="dbt Warehouse Marts",
                subtitle="fct_sales & daily/monthly aggs",
                stage_type="dbt",
                entity="analytics",
                table_or_source="dbt_marts.* (8 models / 51 tests)",
                column=5,
                row=0,
                status=dbt_status,
                records_out=dbt_rows,
                details=dbt_details,
            ),
        ], edges
