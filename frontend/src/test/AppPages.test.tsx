import { MemoryRouter } from "react-router-dom";
import { CssBaseline, ThemeProvider } from "@mui/material";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { SnackbarProvider } from "../hooks/useSnackbar";
import { AnalyticsPage } from "../pages/AnalyticsPage";
import { DashboardPage } from "../pages/DashboardPage";
import { DataQualityPage } from "../pages/DataQualityPage";
import { DataSourcesPage } from "../pages/DataSourcesPage";
import { ExecutionsPage } from "../pages/ExecutionsPage";
import { LogsPage } from "../pages/LogsPage";
import { PipelinesPage } from "../pages/PipelinesPage";
import { retailflowApi } from "../services/retailflowApi";
import { retailflowTheme } from "../theme/theme";

function renderWithProviders(ui: React.ReactElement, initialEntries: string[] = ["/"]) {
  return render(
    <ThemeProvider theme={retailflowTheme}>
      <CssBaseline />
      <SnackbarProvider>
        <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
      </SnackbarProvider>
    </ThemeProvider>
  );
}

describe("RetailFlow Frontend Pages", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders Dashboard KPI cards and recent runs from API data", async () => {
    vi.spyOn(retailflowApi, "getAnalyticsOverview").mockResolvedValue({
      total_revenue: "24500.50",
      gross_revenue: "26000.00",
      total_profit: "11200.25",
      total_orders: 90,
      total_line_items: 90,
      average_order_value: "272.23",
      total_customers: 30,
      total_products: 20,
      total_pipelines: 5,
      active_pipelines: 5,
      total_executions: 12,
      successful_executions: 10,
      failed_executions: 1,
      partial_success_executions: 1,
      records_processed: 520,
      records_rejected: 4,
      average_execution_seconds: "1.450",
    });
    vi.spyOn(retailflowApi, "getRevenueAnalytics").mockResolvedValue({
      granularity: "monthly",
      trend: [
        {
          period: "2026-06",
          order_count: 45,
          units_sold: 80,
          gross_revenue: "13000.00",
          net_revenue: "12000.00",
          profit_amount: "5400.00",
          average_order_value: "266.67",
        },
      ],
      by_category: [],
      by_channel: [],
    });
    vi.spyOn(retailflowApi, "listRuns").mockResolvedValue({
      items: [
        {
          run_id: "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
          pipeline_id: "11111111-1111-1111-1111-111111111103",
          pipeline_name: "daily_sales_csv_etl",
          parent_run_id: null,
          source_id: null,
          trigger_type: "manual",
          airflow_dag_run_id: null,
          status: "success",
          start_time: "2026-07-01T10:00:00Z",
          end_time: "2026-07-01T10:00:02Z",
          duration_seconds: "1.500",
          records_extracted: 93,
          records_processed: 90,
          records_rejected: 2,
          records_inserted: 90,
          records_updated: 0,
          attempt_number: 1,
          error_message: null,
          error_traceback: null,
          execution_metadata: {},
          created_at: "2026-07-01T10:00:00Z",
          updated_at: "2026-07-01T10:00:02Z",
        },
      ],
      total: 1,
      page: 1,
      page_size: 6,
      total_pages: 1,
    });

    renderWithProviders(<DashboardPage />);

    expect(await screen.findByText("Platform Overview")).toBeInTheDocument();
    expect(await screen.findByText("daily_sales_csv_etl")).toBeInTheDocument();
    expect(screen.getByText("$24,500.50")).toBeInTheDocument();
    expect(screen.getByText("520")).toBeInTheDocument();
  });

  it("renders Pipelines list and confirms manual pipeline execution", async () => {
    vi.spyOn(retailflowApi, "listPipelines").mockResolvedValue({
      items: [
        {
          id: "11111111-1111-1111-1111-111111111101",
          name: "customer_data_etl",
          pipeline_type: "customers_csv",
          description: "Customer master ingestion",
          source_type: "csv",
          source_path_or_url: "data/sample/customers.csv",
          schedule_cron: "0 1 * * *",
          is_active: true,
          retry_limit: 3,
          retry_delay_seconds: 30,
          incremental_column: "updated_at",
          config_json: {},
          created_at: "2026-01-01T00:00:00Z",
          updated_at: "2026-01-01T00:00:00Z",
        },
      ],
      total: 1,
      page: 1,
      page_size: 50,
      total_pages: 1,
    });

    const graphSpy = vi.spyOn(retailflowApi, "getPipelineGraph").mockResolvedValue({
      pipeline_id: "11111111-1111-1111-1111-111111111101",
      pipeline_name: "customer_data_etl",
      pipeline_type: "customers_csv",
      selected_run_id: null,
      selected_run_status: null,
      selected_run_start_time: null,
      selected_run_duration_seconds: null,
      available_runs: [],
      nodes: [
        {
          id: "extract",
          label: "Extract Customers Source",
          subtitle: "CSV extraction",
          stage_type: "extract",
          entity: "customers",
          table_or_source: "data/sample/customers.csv",
          column: 0,
          row: 0,
          status: "idle",
          records_in: null,
          records_out: null,
          records_rejected: null,
          details: {},
          logs: [],
        },
      ],
      edges: [],
    });

    const triggerSpy = vi.spyOn(retailflowApi, "triggerPipeline").mockResolvedValue({
      run_id: "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
      pipeline_id: "11111111-1111-1111-1111-111111111101",
      pipeline_name: "customer_data_etl",
      parent_run_id: null,
      source_id: null,
      trigger_type: "manual",
      airflow_dag_run_id: null,
      status: "pending",
      start_time: "2026-07-01T10:00:00Z",
      end_time: null,
      duration_seconds: null,
      records_extracted: 0,
      records_processed: 0,
      records_rejected: 0,
      records_inserted: 0,
      records_updated: 0,
      attempt_number: 1,
      error_message: null,
      error_traceback: null,
      execution_metadata: {},
      created_at: "2026-07-01T10:00:00Z",
      updated_at: "2026-07-01T10:00:00Z",
    });

    renderWithProviders(<PipelinesPage />);

    expect(await screen.findByText("customer_data_etl")).toBeInTheDocument();
    expect(await screen.findByText("Pipeline DAG & Stage Graph")).toBeInTheDocument();
    expect(await screen.findByTestId("dag-node-extract")).toBeInTheDocument();
    expect(graphSpy).toHaveBeenCalledWith("11111111-1111-1111-1111-111111111101", undefined);
    fireEvent.click(screen.getByRole("button", { name: /^run$/i }));
    expect(await screen.findByText("Trigger Pipeline Execution")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /run pipeline/i }));

    await waitFor(() => {
      expect(triggerSpy).toHaveBeenCalledWith("11111111-1111-1111-1111-111111111101", {
        full_refresh: false,
        trigger_type: "manual",
      });
    });
  });

  it("supports inspecting failed runs and retrying on ExecutionsPage", async () => {
    vi.spyOn(retailflowApi, "listRuns").mockResolvedValue({
      items: [
        {
          run_id: "cccccccc-cccc-cccc-cccc-cccccccccccc",
          pipeline_id: "11111111-1111-1111-1111-111111111103",
          pipeline_name: "daily_sales_csv_etl",
          parent_run_id: null,
          source_id: null,
          trigger_type: "manual",
          airflow_dag_run_id: null,
          status: "failed",
          start_time: "2026-07-01T10:00:00Z",
          end_time: "2026-07-01T10:00:01Z",
          duration_seconds: "0.900",
          records_extracted: 0,
          records_processed: 0,
          records_rejected: 0,
          records_inserted: 0,
          records_updated: 0,
          attempt_number: 1,
          error_message: "CSV source file missing",
          error_traceback: "Traceback: FileNotFoundError",
          execution_metadata: {},
          created_at: "2026-07-01T10:00:00Z",
          updated_at: "2026-07-01T10:00:01Z",
        },
      ],
      total: 1,
      page: 1,
      page_size: 10,
      total_pages: 1,
    });
    const retrySpy = vi.spyOn(retailflowApi, "retryRun").mockResolvedValue({
      run_id: "dddddddd-dddd-dddd-dddd-dddddddddddd",
      pipeline_id: "11111111-1111-1111-1111-111111111103",
      pipeline_name: "daily_sales_csv_etl",
      parent_run_id: "cccccccc-cccc-cccc-cccc-cccccccccccc",
      source_id: null,
      trigger_type: "retry",
      airflow_dag_run_id: null,
      status: "pending",
      start_time: "2026-07-01T10:05:00Z",
      end_time: null,
      duration_seconds: null,
      records_extracted: 0,
      records_processed: 0,
      records_rejected: 0,
      records_inserted: 0,
      records_updated: 0,
      attempt_number: 2,
      error_message: null,
      error_traceback: null,
      execution_metadata: {},
      created_at: "2026-07-01T10:05:00Z",
      updated_at: "2026-07-01T10:05:00Z",
    });

    vi.spyOn(retailflowApi, "getPipelineGraph").mockResolvedValue({
      pipeline_id: "11111111-1111-1111-1111-111111111103",
      pipeline_name: "daily_sales_csv_etl",
      pipeline_type: "orders_csv",
      selected_run_id: "cccccccc-cccc-cccc-cccc-cccccccccccc",
      selected_run_status: "failed",
      selected_run_start_time: "2026-07-01T10:00:00Z",
      selected_run_duration_seconds: 0.9,
      available_runs: [],
      nodes: [
        {
          id: "extract",
          label: "Extract Orders File",
          subtitle: "CSV extraction",
          stage_type: "extract",
          entity: "orders",
          table_or_source: "data/sample/orders.csv",
          column: 0,
          row: 0,
          status: "failed",
          records_in: 0,
          records_out: 0,
          records_rejected: null,
          details: { error: "CSV source file missing" },
          logs: [],
        },
        {
          id: "quarantine",
          label: "Quarantine Sink",
          subtitle: "Rejected payloads & reasons",
          stage_type: "quarantine",
          entity: "orders",
          table_or_source: "operations.rejected_records",
          column: 1,
          row: 0,
          status: "skipped",
          records_in: null,
          records_out: null,
          records_rejected: 0,
          details: {},
          logs: [],
        },
      ],
      edges: [{ id: "e1", source: "extract", target: "quarantine", kind: "quarantine", label: "rejected" }],
    });

    renderWithProviders(<ExecutionsPage />);
    expect(await screen.findByText("daily_sales_csv_etl")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /view execution dag/i }));
    expect(await screen.findByTestId("pipeline-dag-graph")).toBeInTheDocument();
    expect(await screen.findByTestId("dag-node-quarantine")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("dag-node-quarantine"));
    expect(await screen.findByTestId("dag-node-inspector")).toHaveTextContent("Quarantine Sink");
    fireEvent.click(screen.getByRole("button", { name: /^close$/i }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /retry run/i }));
    expect(await screen.findByText("Retry Pipeline Execution")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^retry run$/i }));

    await waitFor(() => {
      expect(retrySpy).toHaveBeenCalledWith("cccccccc-cccc-cccc-cccc-cccccccccccc");
    });
  });

  it("renders DataSources, Analytics, and Logs pages cleanly", async () => {
    vi.spyOn(retailflowApi, "listDataSources").mockResolvedValue({
      items: [
        {
          id: "eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee",
          original_filename: "orders_aug.csv",
          stored_filename: "uuid_orders_aug.csv",
          file_path: "data/raw/uuid_orders_aug.csv",
          file_format: "csv",
          entity_type: "orders",
          file_size_bytes: 2048,
          checksum_sha256: "abcdef1234567890",
          row_count_detected: 25,
          processing_status: "processed",
          last_run_id: null,
          metadata_json: {},
          uploaded_at: "2026-08-01T00:00:00Z",
          processed_at: "2026-08-01T00:01:00Z",
        },
      ],
      total: 1,
      page: 1,
      page_size: 50,
      total_pages: 1,
    });
    vi.spyOn(retailflowApi, "listPipelines").mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 50,
      total_pages: 1,
    });

    renderWithProviders(<DataSourcesPage />);
    expect(await screen.findByText("orders_aug.csv")).toBeInTheDocument();

    vi.spyOn(retailflowApi, "getAnalyticsOverview").mockResolvedValue({
      total_revenue: "1000.00",
      gross_revenue: "1050.00",
      total_profit: "400.00",
      total_orders: 10,
      total_line_items: 10,
      average_order_value: "100.00",
      total_customers: 5,
      total_products: 4,
      total_pipelines: 5,
      active_pipelines: 5,
      total_executions: 3,
      successful_executions: 3,
      failed_executions: 0,
      partial_success_executions: 0,
      records_processed: 10,
      records_rejected: 0,
      average_execution_seconds: "0.5",
    });
    vi.spyOn(retailflowApi, "getRevenueAnalytics").mockResolvedValue({
      granularity: "monthly",
      trend: [],
      by_category: [],
      by_channel: [],
    });
    vi.spyOn(retailflowApi, "getProductAnalytics").mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 8,
      total_pages: 1,
    });
    vi.spyOn(retailflowApi, "getCustomerAnalytics").mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 8,
      total_pages: 1,
    });

    renderWithProviders(<AnalyticsPage />);
    expect(await screen.findByText("Warehouse Analytics")).toBeInTheDocument();

    vi.spyOn(retailflowApi, "listLogs").mockResolvedValue({
      items: [
        {
          id: 1,
          run_id: "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
          task_name: "extract_orders",
          severity: "ERROR",
          message: "Simulated failure log",
          stack_trace: "Traceback line 1",
          context: {},
          logged_at: "2026-08-01T00:00:00Z",
        },
      ],
      total: 1,
      page: 1,
      page_size: 25,
      total_pages: 1,
    });

    renderWithProviders(<LogsPage />);
    expect(await screen.findByText("Simulated failure log")).toBeInTheDocument();
  });

  it("displays an error banner if Data Quality API calls fail", async () => {
    vi.spyOn(retailflowApi, "getQualitySummary").mockRejectedValue(new Error("Backend unavailable"));
    vi.spyOn(retailflowApi, "listQualityResults").mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 25,
      total_pages: 1,
    });
    vi.spyOn(retailflowApi, "listRejectedRecords").mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 25,
      total_pages: 1,
    });

    renderWithProviders(<DataQualityPage />);
    expect(await screen.findByText("Backend unavailable")).toBeInTheDocument();
  });
});
