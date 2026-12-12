import { useState } from "react";
import { Link as RouterLink } from "react-router-dom";
import {
  Box,
  Button,
  Card,
  CardContent,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Grid,
  IconButton,
  MenuItem,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TablePagination,
  TableRow,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import AccountTreeIcon from "@mui/icons-material/AccountTree";
import BugReportIcon from "@mui/icons-material/BugReport";
import RefreshIcon from "@mui/icons-material/Refresh";
import ReplayIcon from "@mui/icons-material/Replay";
import TerminalIcon from "@mui/icons-material/Terminal";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { EmptyState } from "../components/EmptyState";
import { ErrorAlert } from "../components/ErrorAlert";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { PageHeader } from "../components/PageHeader";
import { PipelineDagGraph } from "../components/PipelineDagGraph";
import { StatusChip } from "../components/StatusChip";
import { useAsyncData } from "../hooks/useAsyncData";
import { useSnackbar } from "../hooks/useSnackbar";
import { extractErrorMessage } from "../services/apiClient";
import { retailflowApi } from "../services/retailflowApi";
import type { PipelineRun } from "../types/api";
import { formatDateTime, formatDuration, formatNumber } from "../utils/formatters";

export function ExecutionsPage() {
  const { notify } = useSnackbar();
  const [page, setPage] = useState(0);
  const [rowsPerPage, setRowsPerPage] = useState(10);
  const [statusFilter, setStatusFilter] = useState("");
  const [triggerFilter, setTriggerFilter] = useState("");
  const [errorRun, setErrorRun] = useState<PipelineRun | null>(null);
  const [graphRun, setGraphRun] = useState<PipelineRun | null>(null);
  const [retryTarget, setRetryTarget] = useState<PipelineRun | null>(null);
  const [retrying, setRetrying] = useState(false);

  const {
    data: graphData,
    loading: graphLoading,
    error: graphError,
    reload: reloadGraph,
  } = useAsyncData(
    () =>
      graphRun
        ? retailflowApi.getPipelineGraph(graphRun.pipeline_id, graphRun.run_id)
        : Promise.resolve(null),
    [graphRun?.run_id]
  );

  const { data, loading, error, reload } = useAsyncData(
    () =>
      retailflowApi.listRuns({
        page: page + 1,
        page_size: rowsPerPage,
        status: statusFilter || undefined,
        trigger_type: triggerFilter || undefined,
        sort_by: "start_time",
        sort_order: "desc",
      }),
    [page, rowsPerPage, statusFilter, triggerFilter]
  );

  const runs = data?.items ?? [];

  const handleRetryConfirm = async () => {
    if (!retryTarget) return;
    setRetrying(true);
    try {
      const nextRun = await retailflowApi.retryRun(retryTarget.run_id);
      notify(`Triggered retry run ${nextRun.run_id.slice(0, 8)} (attempt #${nextRun.attempt_number})`, "success");
      setRetryTarget(null);
      await reload();
    } catch (err) {
      notify(extractErrorMessage(err), "error");
    } finally {
      setRetrying(false);
    }
  };

  return (
    <Box>
      <PageHeader
        title="Execution History"
        subtitle="Audit trail of every ETL pipeline run, record throughput, and retry lineage."
        actions={
          <Button variant="outlined" startIcon={<RefreshIcon />} onClick={() => void reload()}>
            Refresh
          </Button>
        }
      />

      <Card sx={{ mb: 2.5 }}>
        <CardContent>
          <Grid container spacing={2}>
            <Grid item xs={12} sm={6} md={3}>
              <TextField
                select
                label="Execution Status"
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(0);
                }}
                size="small"
                fullWidth
              >
                <MenuItem value="">All Statuses</MenuItem>
                <MenuItem value="success">success</MenuItem>
                <MenuItem value="partial_success">partial_success</MenuItem>
                <MenuItem value="failed">failed</MenuItem>
                <MenuItem value="running">running</MenuItem>
                <MenuItem value="pending">pending</MenuItem>
              </TextField>
            </Grid>
            <Grid item xs={12} sm={6} md={3}>
              <TextField
                select
                label="Trigger Type"
                value={triggerFilter}
                onChange={(e) => {
                  setTriggerFilter(e.target.value);
                  setPage(0);
                }}
                size="small"
                fullWidth
              >
                <MenuItem value="">All Triggers</MenuItem>
                <MenuItem value="manual">manual</MenuItem>
                <MenuItem value="airflow">airflow</MenuItem>
                <MenuItem value="retry">retry</MenuItem>
                <MenuItem value="backfill">backfill</MenuItem>
                <MenuItem value="api">api</MenuItem>
              </TextField>
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      {error && <ErrorAlert message={error} onRetry={() => void reload()} />}
      {loading && !data && <LoadingSkeleton cards={4} height={80} />}

      {!loading && runs.length === 0 ? (
        <EmptyState
          title="No executions found"
          description="Trigger a pipeline run or clear your execution filters to inspect audit history."
        />
      ) : (
        <Card>
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Pipeline / Run ID</TableCell>
                  <TableCell>Trigger</TableCell>
                  <TableCell>Status</TableCell>
                  <TableCell>Started</TableCell>
                  <TableCell>Duration</TableCell>
                  <TableCell align="right">Extracted</TableCell>
                  <TableCell align="right">Processed</TableCell>
                  <TableCell align="right">Rejected</TableCell>
                  <TableCell align="right">Ins / Upd</TableCell>
                  <TableCell align="right">Actions</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {runs.map((run) => (
                  <TableRow key={run.run_id} hover>
                    <TableCell>
                      <Typography variant="body2" fontWeight={700}>
                        {run.pipeline_name || run.pipeline_id.slice(0, 8)}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {run.run_id.slice(0, 8)} • attempt #{run.attempt_number}
                      </Typography>
                    </TableCell>
                    <TableCell>{run.trigger_type}</TableCell>
                    <TableCell>
                      <StatusChip status={run.status} />
                    </TableCell>
                    <TableCell>{formatDateTime(run.start_time)}</TableCell>
                    <TableCell>{formatDuration(run.duration_seconds)}</TableCell>
                    <TableCell align="right">{formatNumber(run.records_extracted)}</TableCell>
                    <TableCell align="right">{formatNumber(run.records_processed)}</TableCell>
                    <TableCell align="right">{formatNumber(run.records_rejected)}</TableCell>
                    <TableCell align="right">
                      {run.records_inserted} / {run.records_updated}
                    </TableCell>
                    <TableCell align="right">
                      <Stack direction="row" spacing={0.5} justifyContent="flex-end">
                        {run.error_message && (
                          <Tooltip title="Inspect Error">
                            <IconButton size="small" color="error" onClick={() => setErrorRun(run)}>
                              <BugReportIcon fontSize="small" />
                            </IconButton>
                          </Tooltip>
                        )}
                        <Tooltip title="View Execution DAG">
                          <IconButton size="small" color="primary" onClick={() => setGraphRun(run)}>
                            <AccountTreeIcon fontSize="small" />
                          </IconButton>
                        </Tooltip>
                        <Tooltip title="View Logs">
                          <IconButton
                            size="small"
                            component={RouterLink}
                            to={`/logs?run_id=${run.run_id}`}
                          >
                            <TerminalIcon fontSize="small" />
                          </IconButton>
                        </Tooltip>
                        {!["pending", "running", "retrying"].includes(run.status) && (
                          <Tooltip title="Retry Run">
                            <IconButton
                              size="small"
                              color="primary"
                              onClick={() => setRetryTarget(run)}
                            >
                              <ReplayIcon fontSize="small" />
                            </IconButton>
                          </Tooltip>
                        )}
                      </Stack>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
          <TablePagination
            component="div"
            count={data?.total ?? 0}
            page={page}
            onPageChange={(_, nextPage) => setPage(nextPage)}
            rowsPerPage={rowsPerPage}
            onRowsPerPageChange={(e) => {
              setRowsPerPage(parseInt(e.target.value, 10));
              setPage(0);
            }}
          />
        </Card>
      )}

      <Dialog open={Boolean(errorRun)} onClose={() => setErrorRun(null)} maxWidth="md" fullWidth>
        <DialogTitle>Execution Error Details — {errorRun?.run_id.slice(0, 8)}</DialogTitle>
        <DialogContent dividers>
          <Typography variant="subtitle2" color="error.main" gutterBottom>
            {errorRun?.error_message}
          </Typography>
          {errorRun?.error_traceback && (
            <Box
              component="pre"
              sx={{
                p: 2,
                bgcolor: "#0F172A",
                color: "#E2E8F0",
                borderRadius: 1.5,
                overflow: "auto",
                fontSize: 12,
              }}
            >
              {errorRun.error_traceback}
            </Box>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setErrorRun(null)}>Close</Button>
        </DialogActions>
      </Dialog>

      <ConfirmDialog
        open={Boolean(retryTarget)}
        title="Retry Pipeline Execution"
        message={`Trigger a linked retry attempt for run ${retryTarget?.run_id.slice(0, 8)}?`}
        confirmLabel="Retry Run"
        loading={retrying}
        onClose={() => setRetryTarget(null)}
        onConfirm={() => void handleRetryConfirm()}
      />

      <Dialog open={Boolean(graphRun)} onClose={() => setGraphRun(null)} maxWidth="xl" fullWidth>
        <DialogTitle>
          Execution DAG — {graphRun?.pipeline_name || graphRun?.pipeline_id.slice(0, 8)} (Run{" "}
          {graphRun?.run_id.slice(0, 8)})
        </DialogTitle>
        <DialogContent dividers>
          {graphError && <ErrorAlert message={graphError} onRetry={() => void reloadGraph()} />}
          {graphLoading && !graphData && <LoadingSkeleton cards={2} height={120} />}
          {graphData && (
            <PipelineDagGraph
              graph={graphData}
              onRefresh={() => void reloadGraph()}
              loading={graphLoading}
            />
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setGraphRun(null)}>Close</Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
