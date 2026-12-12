import { useState } from "react";
import { useSearchParams } from "react-router-dom";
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
  MenuItem,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TablePagination,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import RefreshIcon from "@mui/icons-material/Refresh";
import { EmptyState } from "../components/EmptyState";
import { ErrorAlert } from "../components/ErrorAlert";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { PageHeader } from "../components/PageHeader";
import { StatusChip } from "../components/StatusChip";
import { useAsyncData } from "../hooks/useAsyncData";
import { retailflowApi } from "../services/retailflowApi";
import type { PipelineRunLog } from "../types/api";
import { formatDateTime } from "../utils/formatters";

export function LogsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialRunId = searchParams.get("run_id") || "";

  const [runIdFilter, setRunIdFilter] = useState(initialRunId);
  const [severity, setSeverity] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  const [rowsPerPage, setRowsPerPage] = useState(25);
  const [stackModalLog, setStackModalLog] = useState<PipelineRunLog | null>(null);

  const { data, loading, error, reload } = useAsyncData(
    () => {
      const trimmedRunId = runIdFilter.trim();
      if (trimmedRunId) {
        return retailflowApi.getRunLogs(trimmedRunId, {
          page: page + 1,
          page_size: rowsPerPage,
          severity: severity || undefined,
          search: search || undefined,
        });
      }
      return retailflowApi.listLogs({
        page: page + 1,
        page_size: rowsPerPage,
        severity: severity || undefined,
        search: search || undefined,
      });
    },
    [runIdFilter, severity, search, page, rowsPerPage]
  );

  const logs = data?.items ?? [];

  return (
    <Box>
      <PageHeader
        title="Pipeline Logs"
        subtitle="Structured task logs, warning alerts, and failure stack traces across pipeline runs."
        actions={
          <Button variant="outlined" startIcon={<RefreshIcon />} onClick={() => void reload()}>
            Refresh
          </Button>
        }
      />

      <Card sx={{ mb: 2.5 }}>
        <CardContent>
          <Grid container spacing={2}>
            <Grid item xs={12} sm={4}>
              <TextField
                label="Search Messages / Tasks"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(0);
                }}
                size="small"
                fullWidth
              />
            </Grid>
            <Grid item xs={12} sm={3}>
              <TextField
                select
                label="Severity"
                value={severity}
                onChange={(e) => {
                  setSeverity(e.target.value);
                  setPage(0);
                }}
                size="small"
                fullWidth
              >
                <MenuItem value="">All Severities</MenuItem>
                <MenuItem value="INFO">INFO</MenuItem>
                <MenuItem value="WARNING">WARNING</MenuItem>
                <MenuItem value="ERROR">ERROR</MenuItem>
                <MenuItem value="CRITICAL">CRITICAL</MenuItem>
              </TextField>
            </Grid>
            <Grid item xs={12} sm={5}>
              <TextField
                label="Filter by Run UUID (optional)"
                value={runIdFilter}
                onChange={(e) => {
                  const next = e.target.value;
                  setRunIdFilter(next);
                  setPage(0);
                  if (next.trim()) {
                    setSearchParams({ run_id: next.trim() });
                  } else {
                    setSearchParams({});
                  }
                }}
                size="small"
                fullWidth
              />
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      {error && <ErrorAlert message={error} onRetry={() => void reload()} />}
      {loading && !data && <LoadingSkeleton cards={4} height={80} />}

      {!loading && logs.length === 0 ? (
        <EmptyState
          title="No log entries match your filters"
          description="Clear search or severity filters, or execute a pipeline to stream task logs."
        />
      ) : (
        <Card>
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Timestamp</TableCell>
                  <TableCell>Severity</TableCell>
                  <TableCell>Task</TableCell>
                  <TableCell>Run ID</TableCell>
                  <TableCell>Message</TableCell>
                  <TableCell align="right">Trace</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {logs.map((entry) => (
                  <TableRow
                    key={entry.id}
                    hover
                    sx={{
                      bgcolor: entry.severity === "ERROR" ? "rgba(185, 28, 28, 0.04)" : undefined,
                    }}
                  >
                    <TableCell sx={{ whiteSpace: "nowrap" }}>{formatDateTime(entry.logged_at)}</TableCell>
                    <TableCell>
                      <StatusChip status={entry.severity} />
                    </TableCell>
                    <TableCell>
                      <Typography variant="body2" fontWeight={600}>
                        {entry.task_name}
                      </Typography>
                    </TableCell>
                    <TableCell>
                      <Typography variant="caption" sx={{ fontFamily: "monospace" }}>
                        {entry.run_id.slice(0, 8)}
                      </Typography>
                    </TableCell>
                    <TableCell>{entry.message}</TableCell>
                    <TableCell align="right">
                      {entry.stack_trace ? (
                        <Button
                          size="small"
                          color="error"
                          onClick={() => setStackModalLog(entry)}
                        >
                          Stack Trace
                        </Button>
                      ) : (
                        "—"
                      )}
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
            onPageChange={(_, p) => setPage(p)}
            rowsPerPage={rowsPerPage}
            onRowsPerPageChange={(e) => {
              setRowsPerPage(parseInt(e.target.value, 10));
              setPage(0);
            }}
          />
        </Card>
      )}

      <Dialog
        open={Boolean(stackModalLog)}
        onClose={() => setStackModalLog(null)}
        maxWidth="md"
        fullWidth
      >
        <DialogTitle>Stack Trace — {stackModalLog?.task_name}</DialogTitle>
        <DialogContent dividers>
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
            {stackModalLog?.stack_trace}
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setStackModalLog(null)}>Close</Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
