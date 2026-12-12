export interface ApiResponse<T> {
  success: boolean;
  message: string;
  data: T;
}

export interface PaginatedData<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface PaginatedResponse<T> {
  success: boolean;
  message: string;
  data: PaginatedData<T>;
}

export interface HealthStatus {
  status: string;
  app_name: string;
  environment: string;
  database: string;
}

export type PipelineType = "orders_csv" | "orders_api" | "customers_csv" | "products_csv" | "full_e2e";
export type SourceType = "csv" | "json" | "api" | "composite";
export type EntityType = "orders" | "customers" | "products";

export interface PipelineConfig {
  id: string;
  name: string;
  pipeline_type: PipelineType;
  description: string | null;
  source_type: SourceType;
  source_path_or_url: string | null;
  schedule_cron: string | null;
  is_active: boolean;
  retry_limit: number;
  retry_delay_seconds: number;
  incremental_column: string | null;
  config_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface PipelineCreatePayload {
  name: string;
  pipeline_type: PipelineType;
  description?: string | null;
  source_type: SourceType;
  source_path_or_url?: string | null;
  schedule_cron?: string | null;
  is_active: boolean;
  retry_limit: number;
  retry_delay_seconds: number;
  incremental_column?: string | null;
}

export interface PipelineRun {
  run_id: string;
  pipeline_id: string;
  pipeline_name: string | null;
  parent_run_id: string | null;
  source_id: string | null;
  trigger_type: string;
  airflow_dag_run_id: string | null;
  status: string;
  start_time: string;
  end_time: string | null;
  duration_seconds: string | number | null;
  records_extracted: number;
  records_processed: number;
  records_rejected: number;
  records_inserted: number;
  records_updated: number;
  attempt_number: number;
  error_message: string | null;
  error_traceback: string | null;
  execution_metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface PipelineRunLog {
  id: number;
  run_id: string;
  task_name: string;
  severity: "DEBUG" | "INFO" | "WARNING" | "ERROR" | "CRITICAL" | string;
  message: string;
  stack_trace: string | null;
  context: Record<string, unknown>;
  logged_at: string;
}

export interface DataSource {
  id: string;
  original_filename: string;
  stored_filename: string;
  file_path: string;
  file_format: string;
  entity_type: EntityType;
  file_size_bytes: number;
  checksum_sha256: string;
  row_count_detected: number | null;
  processing_status: string;
  last_run_id: string | null;
  metadata_json: Record<string, unknown>;
  uploaded_at: string;
  processed_at: string | null;
}

export interface RejectedRecord {
  id: number;
  run_id: string;
  raw_record_id: number | null;
  entity_name: string;
  source_name: string;
  source_row_number: number | null;
  rejection_stage: string;
  rejection_reason: string;
  validation_errors: unknown[];
  raw_payload: Record<string, unknown>;
  resolved: boolean;
  rejected_at: string;
}

export interface DataQualityResult {
  id: number;
  run_id: string;
  entity_name: string;
  check_name: string;
  check_type: string;
  status: "passed" | "failed" | "warning" | string;
  records_checked: number;
  records_failed: number;
  details: Record<string, unknown>;
  checked_at: string;
}

export interface DataQualityOverview {
  total_checks: number;
  passed_checks: number;
  failed_checks: number;
  warning_checks: number;
  total_rejected_records: number;
  rejection_reasons_breakdown: Array<{ stage: string; entity: string; count: number }>;
}

export interface AnalyticsOverview {
  total_revenue: string | number;
  gross_revenue: string | number;
  total_profit: string | number;
  total_orders: number;
  total_line_items: number;
  average_order_value: string | number;
  total_customers: number;
  total_products: number;
  total_pipelines: number;
  active_pipelines: number;
  total_executions: number;
  successful_executions: number;
  failed_executions: number;
  partial_success_executions: number;
  records_processed: number;
  records_rejected: number;
  average_execution_seconds: string | number;
}

export interface RevenueTrendPoint {
  period: string;
  order_count: number;
  units_sold: number;
  gross_revenue: string | number;
  net_revenue: string | number;
  profit_amount: string | number;
  average_order_value: string | number;
}

export interface CategoryRevenuePoint {
  category: string;
  order_count: number;
  units_sold: number;
  net_revenue: string | number;
  profit_amount: string | number;
}

export interface ChannelRevenuePoint {
  sales_channel: string;
  order_count: number;
  net_revenue: string | number;
}

export interface RevenueAnalytics {
  granularity: "daily" | "monthly";
  trend: RevenueTrendPoint[];
  by_category: CategoryRevenuePoint[];
  by_channel: ChannelRevenuePoint[];
}

export interface ProductAnalyticsItem {
  product_key: number;
  product_id: string;
  product_name: string;
  category: string;
  brand: string | null;
  unit_price: string | number;
  unit_cost: string | number;
  units_sold: number;
  order_count: number;
  net_revenue: string | number;
  profit_amount: string | number;
}

export interface CustomerAnalyticsItem {
  customer_key: number;
  customer_id: string;
  full_name: string;
  email: string;
  country: string;
  segment: string | null;
  order_count: number;
  units_purchased: number;
  lifetime_revenue: string | number;
  average_order_value: string | number;
  last_order_date: string | null;
}

export type GraphNodeStatus = "idle" | "pending" | "running" | "success" | "warning" | "failed" | "skipped";
export type GraphStageType = "extract" | "raw" | "transform" | "validate" | "load" | "quarantine" | "dbt";
export type GraphEdgeKind = "main" | "dependency" | "quarantine";

export interface PipelineGraphLogEntry {
  task_name: string;
  severity: string;
  message: string;
  logged_at: string;
}

export interface PipelineGraphNode {
  id: string;
  label: string;
  subtitle: string;
  stage_type: GraphStageType;
  entity: string;
  table_or_source: string;
  column: number;
  row: number;
  status: GraphNodeStatus;
  records_in: number | null;
  records_out: number | null;
  records_rejected: number | null;
  details: Record<string, unknown>;
  logs: PipelineGraphLogEntry[];
}

export interface PipelineGraphEdge {
  id: string;
  source: string;
  target: string;
  kind: GraphEdgeKind;
  label: string | null;
}

export interface PipelineGraphRunOption {
  run_id: string;
  status: string;
  trigger_type: string;
  start_time: string;
  records_extracted: number;
  records_processed: number;
  records_rejected: number;
}

export interface PipelineGraphData {
  pipeline_id: string;
  pipeline_name: string;
  pipeline_type: string;
  selected_run_id: string | null;
  selected_run_status: string | null;
  selected_run_start_time: string | null;
  selected_run_duration_seconds: number | null;
  available_runs: PipelineGraphRunOption[];
  nodes: PipelineGraphNode[];
  edges: PipelineGraphEdge[];
}
