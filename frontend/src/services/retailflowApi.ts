import { apiClient } from "./apiClient";
import type {
  AnalyticsOverview,
  ApiResponse,
  CustomerAnalyticsItem,
  DataQualityOverview,
  DataQualityResult,
  DataSource,
  EntityType,
  HealthStatus,
  PaginatedData,
  PaginatedResponse,
  PipelineConfig,
  PipelineCreatePayload,
  PipelineGraphData,
  PipelineRun,
  PipelineRunLog,
  ProductAnalyticsItem,
  RejectedRecord,
  RevenueAnalytics,
} from "../types/api";

export const retailflowApi = {
  async getHealth(): Promise<HealthStatus> {
    const res = await apiClient.get<ApiResponse<HealthStatus>>("/health");
    return res.data.data;
  },

  async listPipelines(params?: Record<string, unknown>): Promise<PaginatedData<PipelineConfig>> {
    const res = await apiClient.get<PaginatedResponse<PipelineConfig>>("/pipelines", { params });
    return res.data.data;
  },

  async createPipeline(payload: PipelineCreatePayload): Promise<PipelineConfig> {
    const res = await apiClient.post<ApiResponse<PipelineConfig>>("/pipelines", payload);
    return res.data.data;
  },

  async updatePipeline(id: string, payload: Partial<PipelineCreatePayload>): Promise<PipelineConfig> {
    const res = await apiClient.put<ApiResponse<PipelineConfig>>(`/pipelines/${id}`, payload);
    return res.data.data;
  },

  async triggerPipeline(
    id: string,
    payload?: { full_refresh?: boolean; source_id?: string; trigger_type?: string }
  ): Promise<PipelineRun> {
    const res = await apiClient.post<ApiResponse<PipelineRun>>(`/pipelines/${id}/run`, payload ?? {});
    return res.data.data;
  },

  async getPipelineGraph(id: string, runId?: string): Promise<PipelineGraphData> {
    const res = await apiClient.get<ApiResponse<PipelineGraphData>>(`/pipelines/${id}/graph`, {
      params: runId ? { run_id: runId } : undefined,
    });
    return res.data.data;
  },

  async listRuns(params?: Record<string, unknown>): Promise<PaginatedData<PipelineRun>> {
    const res = await apiClient.get<PaginatedResponse<PipelineRun>>("/runs", { params });
    return res.data.data;
  },

  async retryRun(runId: string): Promise<PipelineRun> {
    const res = await apiClient.post<ApiResponse<PipelineRun>>(`/runs/${runId}/retry`);
    return res.data.data;
  },

  async getRunLogs(runId: string, params?: Record<string, unknown>): Promise<PaginatedData<PipelineRunLog>> {
    const res = await apiClient.get<PaginatedResponse<PipelineRunLog>>(`/runs/${runId}/logs`, { params });
    return res.data.data;
  },

  async listLogs(params?: Record<string, unknown>): Promise<PaginatedData<PipelineRunLog>> {
    const res = await apiClient.get<PaginatedResponse<PipelineRunLog>>("/logs", { params });
    return res.data.data;
  },

  async uploadDataFile(file: File, entityType: EntityType): Promise<DataSource> {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("entity_type", entityType);
    const res = await apiClient.post<ApiResponse<DataSource>>("/data/upload", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return res.data.data;
  },

  async listDataSources(params?: Record<string, unknown>): Promise<PaginatedData<DataSource>> {
    const res = await apiClient.get<PaginatedResponse<DataSource>>("/data/sources", { params });
    return res.data.data;
  },

  async listRejectedRecords(params?: Record<string, unknown>): Promise<PaginatedData<RejectedRecord>> {
    const res = await apiClient.get<PaginatedResponse<RejectedRecord>>("/data/rejected-records", {
      params,
    });
    return res.data.data;
  },

  async listQualityResults(params?: Record<string, unknown>): Promise<PaginatedData<DataQualityResult>> {
    const res = await apiClient.get<PaginatedResponse<DataQualityResult>>("/data/quality-results", {
      params,
    });
    return res.data.data;
  },

  async getQualitySummary(): Promise<DataQualityOverview> {
    const res = await apiClient.get<ApiResponse<DataQualityOverview>>("/data/quality-summary");
    return res.data.data;
  },

  async getAnalyticsOverview(params?: Record<string, unknown>): Promise<AnalyticsOverview> {
    const res = await apiClient.get<ApiResponse<AnalyticsOverview>>("/analytics/overview", { params });
    return res.data.data;
  },

  async getRevenueAnalytics(params?: Record<string, unknown>): Promise<RevenueAnalytics> {
    const res = await apiClient.get<ApiResponse<RevenueAnalytics>>("/analytics/revenue", { params });
    return res.data.data;
  },

  async getProductAnalytics(params?: Record<string, unknown>): Promise<PaginatedData<ProductAnalyticsItem>> {
    const res = await apiClient.get<PaginatedResponse<ProductAnalyticsItem>>("/analytics/products", {
      params,
    });
    return res.data.data;
  },

  async getCustomerAnalytics(params?: Record<string, unknown>): Promise<PaginatedData<CustomerAnalyticsItem>> {
    const res = await apiClient.get<PaginatedResponse<CustomerAnalyticsItem>>("/analytics/customers", {
      params,
    });
    return res.data.data;
  },
};
