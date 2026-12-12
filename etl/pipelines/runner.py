"""Standalone ETL PipelineRunner orchestrating Extract -> Raw -> Transform -> Staging -> Analytics."""

import argparse
import logging
import traceback
import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import insert, select, update
from sqlalchemy.orm import Session, sessionmaker

from etl.common.config import get_etl_settings
from etl.common.db import get_etl_session_factory
from etl.common.exceptions import EtlError, ExternalApiError
from etl.common.retry import retry_operation
from etl.common.tables import (
    data_quality_results,
    data_sources,
    pipeline_config,
    pipeline_run_logs,
    pipeline_runs,
    rejected_records,
)
from etl.extract.api_extractor import RestApiExtractor
from etl.extract.base import ExtractedBatch
from etl.extract.csv_extractor import CsvExtractor
from etl.extract.json_extractor import JsonExtractor
from etl.load.raw_loader import load_raw_batch
from etl.load.staging_loader import LoadCounts, upsert_staging_records
from etl.load.warehouse_loader import upsert_dim_customers, upsert_dim_products, upsert_fact_sales
from etl.load.watermark_manager import WatermarkManager, ensure_utc
from etl.transform.customers_transformer import transform_customers
from etl.transform.orders_transformer import transform_orders
from etl.transform.products_transformer import transform_products
from etl.transform.utils import QualityCheckSummary, RejectedRow
from etl.validation.validator import validate_records_with_pandera

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class PipelineExecutionSummary:
    """Aggregate execution outcome returned to callers (CLI, API, Airflow)."""

    run_id: uuid.UUID
    pipeline_id: uuid.UUID
    status: str
    records_extracted: int = 0
    records_processed: int = 0
    records_rejected: int = 0
    records_inserted: int = 0
    records_updated: int = 0
    records_unchanged: int = 0
    duration_seconds: Decimal = field(default_factory=lambda: Decimal("0.000"))
    error_message: str | None = None


class PipelineRunner:
    """Executes RetailFlow ETL pipelines independently of FastAPI and Airflow."""

    def __init__(
        self,
        session_factory: sessionmaker[Session] | None = None,
        *,
        api_client: httpx.Client | None = None,
    ) -> None:
        self.session_factory = session_factory or get_etl_session_factory()
        self.api_client = api_client
        self.settings = get_etl_settings()
        self.watermark_manager = WatermarkManager()

    def run_pipeline(
        self,
        pipeline_identifier: str | uuid.UUID,
        *,
        trigger_type: str = "manual",
        source_path_override: str | None = None,
        source_id: uuid.UUID | None = None,
        full_refresh: bool = False,
        backfill_start_date: date | None = None,
        backfill_end_date: date | None = None,
        parent_run_id: uuid.UUID | None = None,
        airflow_dag_run_id: str | None = None,
    ) -> PipelineExecutionSummary:
        """Create a new pipeline_run audit entry and execute the pipeline."""
        with self.session_factory() as session:
            cfg = self._resolve_pipeline_config(session, pipeline_identifier)
            run_id = uuid.uuid4()
            now = datetime.now(UTC)
            attempt_number = 1
            if parent_run_id is not None:
                parent = session.execute(
                    select(pipeline_runs.c.attempt_number).where(pipeline_runs.c.run_id == parent_run_id)
                ).first()
                if parent is not None:
                    attempt_number = int(parent[0]) + 1

            session.execute(
                insert(pipeline_runs).values(
                    run_id=run_id,
                    pipeline_id=cfg["id"],
                    parent_run_id=parent_run_id,
                    source_id=source_id,
                    trigger_type=trigger_type,
                    airflow_dag_run_id=airflow_dag_run_id,
                    status="pending",
                    start_time=now,
                    records_extracted=0,
                    records_processed=0,
                    records_rejected=0,
                    records_inserted=0,
                    records_updated=0,
                    attempt_number=attempt_number,
                    execution_metadata={
                        "full_refresh": full_refresh,
                        "source_path_override": source_path_override,
                        "backfill_start_date": backfill_start_date.isoformat() if backfill_start_date else None,
                        "backfill_end_date": backfill_end_date.isoformat() if backfill_end_date else None,
                    },
                    created_at=now,
                    updated_at=now,
                )
            )
            session.commit()

        return self.execute_existing_run(
            run_id=run_id,
            source_path_override=source_path_override,
            full_refresh=full_refresh,
            backfill_start_date=backfill_start_date,
            backfill_end_date=backfill_end_date,
        )

    def retry_run(self, failed_run_id: uuid.UUID) -> PipelineExecutionSummary:
        """Create and execute a linked retry run from a previous failed/partial run."""
        with self.session_factory() as session:
            prev = (
                session.execute(select(pipeline_runs).where(pipeline_runs.c.run_id == failed_run_id)).mappings().first()
            )
            if prev is None:
                raise EtlError(f"PipelineRun '{failed_run_id}' does not exist.", stage="retry")
            if prev["status"] in {"pending", "running", "retrying"}:
                raise EtlError(
                    f"PipelineRun '{failed_run_id}' is currently '{prev['status']}' and cannot be retried.",
                    stage="retry",
                )
            meta = prev["execution_metadata"] or {}

        b_start = date.fromisoformat(meta["backfill_start_date"]) if meta.get("backfill_start_date") else None
        b_end = date.fromisoformat(meta["backfill_end_date"]) if meta.get("backfill_end_date") else None
        return self.run_pipeline(
            prev["pipeline_id"],
            trigger_type="retry",
            source_path_override=meta.get("source_path_override"),
            source_id=prev["source_id"],
            full_refresh=bool(meta.get("full_refresh", False)),
            backfill_start_date=b_start,
            backfill_end_date=b_end,
            parent_run_id=failed_run_id,
        )

    def execute_existing_run(
        self,
        *,
        run_id: uuid.UUID,
        source_path_override: str | None = None,
        full_refresh: bool = False,
        backfill_start_date: date | None = None,
        backfill_end_date: date | None = None,
    ) -> PipelineExecutionSummary:
        """Execute an existing pending/retrying pipeline_run record."""
        started = datetime.now(UTC)
        with self.session_factory() as session:
            run_row = session.execute(select(pipeline_runs).where(pipeline_runs.c.run_id == run_id)).mappings().first()
            if run_row is None:
                raise EtlError(f"PipelineRun '{run_id}' does not exist.", stage="init")

            cfg = self._resolve_pipeline_config(session, run_row["pipeline_id"])
            source_id = run_row["source_id"]

            session.execute(
                update(pipeline_runs)
                .where(pipeline_runs.c.run_id == run_id)
                .values(status="running", start_time=started, updated_at=started)
            )
            if source_id is not None:
                session.execute(
                    update(data_sources)
                    .where(data_sources.c.id == source_id)
                    .values(processing_status="processing", last_run_id=run_id)
                )
            self._append_log(
                session,
                run_id=run_id,
                task_name="pipeline_init",
                severity="INFO",
                message=f"Started pipeline '{cfg['name']}' (type={cfg['pipeline_type']}, full_refresh={full_refresh})",
            )
            session.commit()

        summary = PipelineExecutionSummary(
            run_id=run_id,
            pipeline_id=cfg["id"],
            status="running",
        )

        try:
            with self.session_factory() as session:
                stages = self._stages_for_pipeline(cfg, source_path_override)
                for stage in stages:
                    stage_stats = self._run_stage(
                        session=session,
                        run_id=run_id,
                        cfg=cfg,
                        stage=stage,
                        source_id=source_id,
                        full_refresh=full_refresh,
                        backfill_start_date=backfill_start_date,
                        backfill_end_date=backfill_end_date,
                    )
                    summary.records_extracted += stage_stats["extracted"]
                    summary.records_processed += stage_stats["processed"]
                    summary.records_rejected += stage_stats["rejected"]
                    summary.records_inserted += stage_stats["inserted"]
                    summary.records_updated += stage_stats["updated"]
                    summary.records_unchanged += stage_stats["unchanged"]

                finished = datetime.now(UTC)
                duration = Decimal(str(round((finished - started).total_seconds(), 3)))
                error_msg: str | None = None
                if summary.records_rejected > 0 and summary.records_processed > 0:
                    final_status = "partial_success"
                elif summary.records_extracted > 0 and summary.records_processed == 0 and summary.records_rejected > 0:
                    final_status = "failed"
                    error_msg = (
                        f"All {summary.records_rejected} extracted records failed validation/referential checks."
                    )
                else:
                    final_status = "success"
                summary.status = final_status
                summary.duration_seconds = duration
                summary.error_message = error_msg

                session.execute(
                    update(pipeline_runs)
                    .where(pipeline_runs.c.run_id == run_id)
                    .values(
                        status=final_status,
                        end_time=finished,
                        duration_seconds=duration,
                        records_extracted=summary.records_extracted,
                        records_processed=summary.records_processed,
                        records_rejected=summary.records_rejected,
                        records_inserted=summary.records_inserted,
                        records_updated=summary.records_updated,
                        error_message=error_msg,
                        updated_at=finished,
                    )
                )
                if source_id is not None:
                    session.execute(
                        update(data_sources)
                        .where(data_sources.c.id == source_id)
                        .values(
                            processing_status="processed",
                            processed_at=finished,
                            last_run_id=run_id,
                        )
                    )
                self._append_log(
                    session,
                    run_id=run_id,
                    task_name="pipeline_complete",
                    severity="ERROR" if final_status == "failed" else "INFO",
                    message=(
                        f"Finished pipeline '{cfg['name']}' with status={final_status}: "
                        f"extracted={summary.records_extracted}, processed={summary.records_processed}, "
                        f"rejected={summary.records_rejected}, inserted={summary.records_inserted}, "
                        f"updated={summary.records_updated}, unchanged={summary.records_unchanged}"
                    ),
                )
                session.commit()
                return summary

        except Exception as exc:
            finished = datetime.now(UTC)
            duration = Decimal(str(round((finished - started).total_seconds(), 3)))
            tb = traceback.format_exc()
            summary.status = "failed"
            summary.duration_seconds = duration
            summary.error_message = str(exc)

            with self.session_factory() as err_session:
                err_session.execute(
                    update(pipeline_runs)
                    .where(pipeline_runs.c.run_id == run_id)
                    .values(
                        status="failed",
                        end_time=finished,
                        duration_seconds=duration,
                        error_message=str(exc),
                        error_traceback=tb,
                        updated_at=finished,
                    )
                )
                if source_id is not None:
                    err_session.execute(
                        update(data_sources)
                        .where(data_sources.c.id == source_id)
                        .values(processing_status="failed", last_run_id=run_id)
                    )
                self._append_log(
                    err_session,
                    run_id=run_id,
                    task_name=getattr(exc, "stage", "pipeline_failure"),
                    severity="ERROR",
                    message=f"Pipeline failed: {exc}",
                    stack_trace=tb,
                )
                err_session.commit()
            logger.exception("Pipeline run %s failed", run_id)
            raise

    def _stages_for_pipeline(
        self,
        cfg: dict[str, Any],
        source_path_override: str | None,
    ) -> list[dict[str, Any]]:
        ptype = cfg["pipeline_type"]
        if ptype == "customers_csv":
            return [
                {
                    "entity": "customers",
                    "source_type": cfg["source_type"],
                    "source": source_path_override or cfg["source_path_or_url"] or "data/sample/customers.csv",
                }
            ]
        if ptype == "products_csv":
            return [
                {
                    "entity": "products",
                    "source_type": cfg["source_type"],
                    "source": source_path_override or cfg["source_path_or_url"] or "data/sample/products.csv",
                }
            ]
        if ptype == "orders_csv":
            return [
                {
                    "entity": "orders",
                    "source_type": cfg["source_type"],
                    "source": source_path_override or cfg["source_path_or_url"] or "data/sample/orders.csv",
                }
            ]
        if ptype == "orders_api":
            return [
                {
                    "entity": "orders",
                    "source_type": "api",
                    "source": source_path_override or cfg["source_path_or_url"] or "/v1/orders",
                }
            ]
        if ptype == "full_e2e":
            base = Path(source_path_override or cfg["source_path_or_url"] or "data/sample")
            return [
                {"entity": "customers", "source_type": "csv", "source": str(base / "customers.csv")},
                {"entity": "products", "source_type": "csv", "source": str(base / "products.csv")},
                {"entity": "orders", "source_type": "csv", "source": str(base / "orders.csv")},
                {"entity": "orders", "source_type": "api", "source": "/v1/orders"},
            ]
        raise EtlError(f"Unsupported pipeline_type '{ptype}'", stage="init")

    def _run_stage(
        self,
        *,
        session: Session,
        run_id: uuid.UUID,
        cfg: dict[str, Any],
        stage: dict[str, Any],
        source_id: uuid.UUID | None,
        full_refresh: bool,
        backfill_start_date: date | None,
        backfill_end_date: date | None,
    ) -> dict[str, int]:
        entity = stage["entity"]
        source_type = stage["source_type"]
        is_backfill = backfill_start_date is not None or backfill_end_date is not None
        wm_source_name = stage["source"] if source_type == "api" else Path(stage["source"]).name
        wm = (
            None
            if (full_refresh or is_backfill)
            else self.watermark_manager.get_watermark(
                session,
                pipeline_id=cfg["id"],
                entity_name=entity,
                source_name=wm_source_name,
            )
        )
        updated_since = (
            wm.last_watermark_timestamp.isoformat()
            if (source_type == "api" and wm and wm.last_watermark_timestamp)
            else None
        )

        batch = retry_operation(
            lambda: self._extract_stage(
                stage=stage,
                source_id=source_id,
                updated_since=updated_since,
            ),
            max_attempts=max(1, int(cfg.get("retry_limit") or 1)),
            base_delay_seconds=0.0 if self.api_client is not None else 0.5,
            retryable_exceptions=(ExternalApiError,),
        )

        # File checksum incremental guard: skip unchanged files cleanly unless full_refresh/backfill.
        if (
            not full_refresh
            and not is_backfill
            and source_type in {"csv", "json"}
            and wm is not None
            and wm.last_processed_file_checksum is not None
            and batch.file_checksum == wm.last_processed_file_checksum
        ):
            self._append_log(
                session,
                run_id=run_id,
                task_name=f"extract_{entity}",
                severity="INFO",
                message=(
                    f"Incremental skip for {entity}: '{batch.source_name}' checksum unchanged since last watermark."
                ),
            )
            return {
                "extracted": 0,
                "processed": 0,
                "rejected": 0,
                "inserted": 0,
                "updated": 0,
                "unchanged": 0,
            }

        self._append_log(
            session,
            run_id=run_id,
            task_name=f"extract_{entity}",
            severity="INFO",
            message=f"Extracted {len(batch.records)} {entity} rows from '{batch.source_name}'",
        )

        if not batch.records:
            return {
                "extracted": 0,
                "processed": 0,
                "rejected": 0,
                "inserted": 0,
                "updated": 0,
                "unchanged": 0,
            }

        raw_res = load_raw_batch(session, entity_name=entity, run_id=run_id, batch=batch)
        if entity == "customers":
            t_res = transform_customers(batch)
        elif entity == "products":
            t_res = transform_products(batch)
        else:
            t_res = transform_orders(batch)

        validated_records, pandera_rejections, pandera_checks = validate_records_with_pandera(
            entity_name=entity,
            records=t_res.valid_records,
            source_name=batch.source_name,
        )

        # Apply incremental timestamp or backfill window filtering after validation.
        records_to_load = validated_records
        if is_backfill:
            records_to_load = self._filter_backfill_window(
                entity=entity,
                records=validated_records,
                start_date=backfill_start_date,
                end_date=backfill_end_date,
            )
        elif not full_refresh and wm is not None and wm.last_watermark_timestamp is not None:
            if source_type in {"csv", "json"}:
                records_to_load = [
                    r
                    for r in validated_records
                    if (ensure_utc(r["source_updated_at"]) or datetime.min.replace(tzinfo=UTC))
                    > wm.last_watermark_timestamp
                ]

        all_rejections: list[RejectedRow] = [*t_res.rejected_records, *pandera_rejections]
        all_checks: list[QualityCheckSummary] = [*t_res.quality_checks, *pandera_checks]

        stg_counts = upsert_staging_records(
            session,
            entity_name=entity,
            records=records_to_load,
            run_id=run_id,
        )

        wh_counts = LoadCounts()
        ref_rejections: list[RejectedRow] = []
        if entity == "customers":
            wh_counts = upsert_dim_customers(session, records=records_to_load, run_id=run_id)
        elif entity == "products":
            wh_counts = upsert_dim_products(session, records=records_to_load, run_id=run_id)
        else:
            wh_counts, ref_rejections, ref_check = upsert_fact_sales(
                session,
                records=records_to_load,
                run_id=run_id,
            )
            all_rejections.extend(ref_rejections)
            all_checks.append(ref_check)

        if all_rejections:
            self._persist_rejections(
                session=session,
                run_id=run_id,
                rejections=all_rejections,
                row_id_by_row_number=raw_res.row_id_by_row_number,
            )
            self._append_log(
                session,
                run_id=run_id,
                task_name=f"validate_{entity}",
                severity="WARNING",
                message=f"Quarantined {len(all_rejections)} rejected {entity} records",
            )

        if all_checks:
            self._persist_quality_checks(session=session, run_id=run_id, checks=all_checks)

        max_ts = max((ensure_utc(r["source_updated_at"]) for r in records_to_load), default=None)
        if max_ts is not None or batch.file_checksum is not None:
            self.watermark_manager.advance_watermark(
                session,
                pipeline_id=cfg["id"],
                entity_name=entity,
                source_name=wm_source_name,
                watermark_column=cfg.get("incremental_column") or "updated_at",
                new_timestamp=max_ts,
                file_checksum=None if is_backfill else batch.file_checksum,
                run_id=run_id,
            )

        processed_count = max(0, len(records_to_load) - len(ref_rejections))
        self._append_log(
            session,
            run_id=run_id,
            task_name=f"load_{entity}",
            severity="INFO",
            message=(
                f"Loaded {entity}: staging(ins={stg_counts.inserted}, upd={stg_counts.updated}), "
                f"warehouse(ins={wh_counts.inserted}, upd={wh_counts.updated}, unch={wh_counts.unchanged})"
            ),
        )
        return {
            "extracted": len(batch.records),
            "processed": processed_count,
            "rejected": len(all_rejections),
            "inserted": wh_counts.inserted,
            "updated": wh_counts.updated,
            "unchanged": wh_counts.unchanged,
        }

    def _filter_backfill_window(
        self,
        *,
        entity: str,
        records: list[dict[str, Any]],
        start_date: date | None,
        end_date: date | None,
    ) -> list[dict[str, Any]]:
        filtered: list[dict[str, Any]] = []
        for rec in records:
            rec_date = rec["order_date"] if entity == "orders" else rec["source_updated_at"].astimezone(UTC).date()
            if start_date and rec_date < start_date:
                continue
            if end_date and rec_date > end_date:
                continue
            filtered.append(rec)
        return filtered

    def _extract_stage(
        self,
        *,
        stage: dict[str, Any],
        source_id: uuid.UUID | None,
        updated_since: str | None = None,
    ) -> ExtractedBatch:
        source_type = stage["source_type"]
        source = stage["source"]
        if source_type == "csv":
            path = Path(source)
            if path.suffix.lower() in {".json", ".ndjson"}:
                return JsonExtractor(path, source_id=source_id).extract()
            return CsvExtractor(path, source_id=source_id).extract()
        if source_type == "json":
            return JsonExtractor(source, source_id=source_id).extract()
        if source_type == "api":
            return RestApiExtractor(
                base_url=self.settings.external_sales_api_url,
                endpoint=source,
                timeout=self.settings.external_sales_api_timeout,
                max_retries=self.settings.external_sales_api_max_retries,
                http_client=self.api_client,
            ).extract(updated_since=updated_since)
        raise EtlError(f"Unsupported source_type '{source_type}'", stage="extraction")

    def _resolve_pipeline_config(self, session: Session, identifier: str | uuid.UUID) -> dict[str, Any]:
        stmt = select(pipeline_config)
        try:
            pid = identifier if isinstance(identifier, uuid.UUID) else uuid.UUID(str(identifier))
            stmt = stmt.where(pipeline_config.c.id == pid)
        except ValueError:
            stmt = stmt.where(pipeline_config.c.name == str(identifier))

        row = session.execute(stmt).mappings().first()
        if row is None:
            raise EtlError(f"Pipeline '{identifier}' not found.", stage="init")
        return dict(row)

    def _persist_rejections(
        self,
        *,
        session: Session,
        run_id: uuid.UUID,
        rejections: list[RejectedRow],
        row_id_by_row_number: dict[int, int],
    ) -> None:
        rows = [
            {
                "run_id": run_id,
                "raw_record_id": row_id_by_row_number.get(rej.source_row_number),
                "entity_name": rej.entity_name,
                "source_name": rej.source_name,
                "source_row_number": rej.source_row_number or None,
                "rejection_stage": rej.rejection_stage,
                "rejection_reason": rej.rejection_reason,
                "validation_errors": rej.validation_errors,
                "raw_payload": rej.raw_payload,
                "resolved": False,
                "rejected_at": datetime.now(UTC),
            }
            for rej in rejections
        ]
        session.execute(insert(rejected_records), rows)

    def _persist_quality_checks(
        self,
        *,
        session: Session,
        run_id: uuid.UUID,
        checks: list[QualityCheckSummary],
    ) -> None:
        now = datetime.now(UTC)
        rows = [
            {
                "run_id": run_id,
                "entity_name": chk.entity_name,
                "check_name": chk.check_name,
                "check_type": chk.check_type,
                "status": chk.status,
                "records_checked": chk.records_checked,
                "records_failed": chk.records_failed,
                "details": chk.details,
                "checked_at": now,
            }
            for chk in checks
        ]
        session.execute(insert(data_quality_results), rows)

    def _append_log(
        self,
        session: Session,
        *,
        run_id: uuid.UUID,
        task_name: str,
        severity: str,
        message: str,
        stack_trace: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> None:
        session.execute(
            insert(pipeline_run_logs).values(
                run_id=run_id,
                task_name=task_name,
                severity=severity,
                message=message,
                stack_trace=stack_trace,
                context=context or {},
                logged_at=datetime.now(UTC),
            )
        )


def main() -> None:
    """CLI entrypoint allowing Airflow or ops scripts to execute any RetailFlow pipeline."""
    parser = argparse.ArgumentParser(description="Run a RetailFlow ETL pipeline")
    parser.add_argument("--pipeline", required=True, help="Pipeline name or UUID")
    parser.add_argument("--trigger-type", default="cli", help="Trigger source tag")
    parser.add_argument("--source-path", default=None, help="Optional source file override")
    parser.add_argument("--full-refresh", action="store_true", help="Ignore incremental watermarks")
    parser.add_argument("--backfill-start", default=None, help="Inclusive backfill start date YYYY-MM-DD")
    parser.add_argument("--backfill-end", default=None, help="Inclusive backfill end date YYYY-MM-DD")
    args = parser.parse_args()

    b_start = date.fromisoformat(args.backfill_start) if args.backfill_start else None
    b_end = date.fromisoformat(args.backfill_end) if args.backfill_end else None

    runner = PipelineRunner()
    summary = runner.run_pipeline(
        args.pipeline,
        trigger_type=args.trigger_type,
        source_path_override=args.source_path,
        full_refresh=args.full_refresh,
        backfill_start_date=b_start,
        backfill_end_date=b_end,
    )
    print(
        f"Run {summary.run_id} finished: status={summary.status}, "
        f"extracted={summary.records_extracted}, processed={summary.records_processed}, "
        f"rejected={summary.records_rejected}, inserted={summary.records_inserted}, "
        f"updated={summary.records_updated}"
    )


if __name__ == "__main__":
    main()
