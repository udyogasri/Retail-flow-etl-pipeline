import { Link as RouterLink } from "react-router-dom";
import {
  Box,
  Button,
  Card,
  CardContent,
  CardHeader,
  Grid,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from "@mui/material";
import AccountTreeIcon from "@mui/icons-material/AccountTree";
import CheckCircleOutlineIcon from "@mui/icons-material/CheckCircleOutline";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import MonetizationOnOutlinedIcon from "@mui/icons-material/MonetizationOnOutlined";
import PlayCircleOutlineIcon from "@mui/icons-material/PlayCircleOutline";
import RefreshIcon from "@mui/icons-material/Refresh";
import ReportProblemOutlinedIcon from "@mui/icons-material/ReportProblemOutlined";
import StorageOutlinedIcon from "@mui/icons-material/StorageOutlined";
import TimerOutlinedIcon from "@mui/icons-material/TimerOutlined";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { EmptyState } from "../components/EmptyState";
import { ErrorAlert } from "../components/ErrorAlert";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { PageHeader } from "../components/PageHeader";
import { StatCard } from "../components/StatCard";
import { StatusChip } from "../components/StatusChip";
import { useAsyncData } from "../hooks/useAsyncData";
import { retailflowApi } from "../services/retailflowApi";
import {
  formatCurrency,
  formatDateTime,
  formatDuration,
  formatNumber,
} from "../utils/formatters";

export function DashboardPage() {
  const overviewQuery = useAsyncData(() => retailflowApi.getAnalyticsOverview(), []);
  const revenueQuery = useAsyncData(
    () => retailflowApi.getRevenueAnalytics({ granularity: "monthly" }),
    []
  );
  const runsQuery = useAsyncData(
    () => retailflowApi.listRuns({ page: 1, page_size: 6, sort_by: "start_time", sort_order: "desc" }),
    []
  );

  const loading = overviewQuery.loading || revenueQuery.loading || runsQuery.loading;
  const error = overviewQuery.error || revenueQuery.error || runsQuery.error;
  const overview = overviewQuery.data;
  const trendData = (revenueQuery.data?.trend ?? []).map((pt) => ({
    ...pt,
    net_revenue_num: Number(pt.net_revenue),
    profit_num: Number(pt.profit_amount),
  }));
  const recentRuns = runsQuery.data?.items ?? [];

  const handleRefresh = () => {
    void overviewQuery.reload();
    void revenueQuery.reload();
    void runsQuery.reload();
  };

  return (
    <Box>
      <PageHeader
        title="Platform Overview"
        subtitle="Real-time operational health, warehouse ingestion counts, and revenue performance."
        actions={
          <>
            <Button variant="outlined" startIcon={<RefreshIcon />} onClick={handleRefresh}>
              Refresh
            </Button>
            <Button variant="contained" component={RouterLink} to="/pipelines">
              Manage Pipelines
            </Button>
          </>
        }
      />

      {error && <ErrorAlert message={error} onRetry={handleRefresh} />}
      {loading && !overview && <LoadingSkeleton cards={8} />}

      {overview && (
        <Grid container spacing={2.5} sx={{ mb: 3 }}>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              label="Total Pipelines"
              value={formatNumber(overview.total_pipelines)}
              subtitle={`${overview.active_pipelines} active`}
              icon={<AccountTreeIcon />}
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              label="Total Executions"
              value={formatNumber(overview.total_executions)}
              subtitle={`${overview.partial_success_executions} partial success`}
              icon={<PlayCircleOutlineIcon />}
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              label="Successful Runs"
              value={formatNumber(overview.successful_executions)}
              icon={<CheckCircleOutlineIcon />}
              accentColor="success.main"
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              label="Failed Runs"
              value={formatNumber(overview.failed_executions)}
              icon={<ErrorOutlineIcon />}
              accentColor="error.main"
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              label="Records Processed"
              value={formatNumber(overview.records_processed)}
              icon={<StorageOutlinedIcon />}
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              label="Rejected Records"
              value={formatNumber(overview.records_rejected)}
              icon={<ReportProblemOutlinedIcon />}
              accentColor="warning.main"
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              label="Avg Execution Time"
              value={formatDuration(overview.average_execution_seconds)}
              icon={<TimerOutlinedIcon />}
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              label="Total Revenue"
              value={formatCurrency(overview.total_revenue)}
              subtitle={`${formatNumber(overview.total_orders)} orders`}
              icon={<MonetizationOnOutlinedIcon />}
              accentColor="secondary.main"
            />
          </Grid>
        </Grid>
      )}

      <Grid container spacing={2.5}>
        <Grid item xs={12} lg={6}>
          <Card sx={{ height: "100%" }}>
            <CardHeader
              title="Monthly Revenue Overview"
              subheader="Live net revenue and gross profit from analytics.fact_sales"
            />
            <CardContent sx={{ height: 320 }}>
              {trendData.length === 0 ? (
                <EmptyState
                  title="No warehouse sales yet"
                  description="Run customer, product, and order ETL pipelines to populate star-schema revenue trends."
                />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={trendData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="period" />
                    <YAxis />
                    <Tooltip formatter={(val: number) => formatCurrency(val)} />
                    <Area
                      type="monotone"
                      dataKey="net_revenue_num"
                      name="Net Revenue"
                      stroke="#0F4C81"
                      fill="#BFDBFE"
                    />
                    <Area
                      type="monotone"
                      dataKey="profit_num"
                      name="Gross Profit"
                      stroke="#0D9488"
                      fill="#99F6E4"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} lg={6}>
          <Card sx={{ height: "100%" }}>
            <CardHeader
              title="Recent Executions"
              action={
                <Button size="small" component={RouterLink} to="/runs">
                  View All
                </Button>
              }
            />
            <CardContent sx={{ pt: 0 }}>
              {recentRuns.length === 0 ? (
                <EmptyState
                  title="No pipeline runs recorded"
                  description="Trigger a pipeline from the Pipelines console to view execution history."
                />
              ) : (
                <TableContainer>
                  <Table size="small">
                    <TableHead>
                      <TableRow>
                        <TableCell>Pipeline</TableCell>
                        <TableCell>Status</TableCell>
                        <TableCell align="right">Processed</TableCell>
                        <TableCell align="right">Rejected</TableCell>
                        <TableCell>Started</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {recentRuns.map((run) => (
                        <TableRow key={run.run_id} hover>
                          <TableCell>
                            <Typography variant="body2" fontWeight={600}>
                              {run.pipeline_name || run.pipeline_id.slice(0, 8)}
                            </Typography>
                          </TableCell>
                          <TableCell>
                            <StatusChip status={run.status} />
                          </TableCell>
                          <TableCell align="right">{formatNumber(run.records_processed)}</TableCell>
                          <TableCell align="right">{formatNumber(run.records_rejected)}</TableCell>
                          <TableCell>{formatDateTime(run.start_time)}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              )}
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}
