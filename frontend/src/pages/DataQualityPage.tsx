import { useState } from "react";
import {
  Box,
  Button,
  Card,
  CardContent,
  CardHeader,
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
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import CheckCircleOutlineIcon from "@mui/icons-material/CheckCircleOutline";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import FactCheckOutlinedIcon from "@mui/icons-material/FactCheckOutlined";
import RefreshIcon from "@mui/icons-material/Refresh";
import ReportProblemOutlinedIcon from "@mui/icons-material/ReportProblemOutlined";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { EmptyState } from "../components/EmptyState";
import { ErrorAlert } from "../components/ErrorAlert";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { PageHeader } from "../components/PageHeader";
import { StatCard } from "../components/StatCard";
import { StatusChip } from "../components/StatusChip";
import { useAsyncData } from "../hooks/useAsyncData";
import { retailflowApi } from "../services/retailflowApi";
import type { RejectedRecord } from "../types/api";
import { formatDateTime, formatNumber } from "../utils/formatters";

export function DataQualityPage() {
  const [entityFilter, setEntityFilter] = useState("");
  const [selectedRejected, setSelectedRejected] = useState<RejectedRecord | null>(null);

  const summaryQuery = useAsyncData(() => retailflowApi.getQualitySummary(), []);
  const checksQuery = useAsyncData(
    () =>
      retailflowApi.listQualityResults({
        page: 1,
        page_size: 25,
        entity_name: entityFilter || undefined,
      }),
    [entityFilter]
  );
  const rejectedQuery = useAsyncData(
    () =>
      retailflowApi.listRejectedRecords({
        page: 1,
        page_size: 25,
        entity_name: entityFilter || undefined,
      }),
    [entityFilter]
  );

  const summary = summaryQuery.data;
  const checks = checksQuery.data?.items ?? [];
  const rejected = rejectedQuery.data?.items ?? [];
  const error = summaryQuery.error || checksQuery.error || rejectedQuery.error;

  const reloadAll = () => {
    void summaryQuery.reload();
    void checksQuery.reload();
    void rejectedQuery.reload();
  };

  return (
    <Box>
      <PageHeader
        title="Data Quality & Quarantine"
        subtitle="Pandera contract assertions, referential integrity checks, and quarantined record payloads."
        actions={
          <Button variant="outlined" startIcon={<RefreshIcon />} onClick={reloadAll}>
            Refresh
          </Button>
        }
      />

      {error && <ErrorAlert message={error} onRetry={reloadAll} />}
      {summaryQuery.loading && !summary && <LoadingSkeleton cards={4} />}

      {summary && (
        <Grid container spacing={2.5} sx={{ mb: 3 }}>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              label="Total Checks"
              value={formatNumber(summary.total_checks)}
              icon={<FactCheckOutlinedIcon />}
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              label="Passed Checks"
              value={formatNumber(summary.passed_checks)}
              icon={<CheckCircleOutlineIcon />}
              accentColor="success.main"
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              label="Failed / Warning Checks"
              value={formatNumber(summary.failed_checks + summary.warning_checks)}
              subtitle={`${summary.failed_checks} failed • ${summary.warning_checks} warning`}
              icon={<ErrorOutlineIcon />}
              accentColor="error.main"
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              label="Rejected Records"
              value={formatNumber(summary.total_rejected_records)}
              icon={<ReportProblemOutlinedIcon />}
              accentColor="warning.main"
            />
          </Grid>
        </Grid>
      )}

      <Grid container spacing={2.5} sx={{ mb: 3 }}>
        <Grid item xs={12} md={5}>
          <Card sx={{ height: "100%" }}>
            <CardHeader title="Rejections by Stage & Entity" />
            <CardContent sx={{ height: 280 }}>
              {(summary?.rejection_reasons_breakdown.length ?? 0) === 0 ? (
                <EmptyState
                  title="Zero rejected records"
                  description="No records have failed validation or referential checks yet."
                />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={summary?.rejection_reasons_breakdown ?? []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="entity" />
                    <YAxis allowDecimals={false} />
                    <Tooltip />
                    <Bar dataKey="count" name="Rejected Rows" fill="#B45309" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={7}>
          <Card sx={{ height: "100%" }}>
            <CardHeader
              title="Validation Check History"
              action={
                <TextField
                  select
                  size="small"
                  value={entityFilter}
                  onChange={(e) => setEntityFilter(e.target.value)}
                  sx={{ minWidth: 150 }}
                >
                  <MenuItem value="">All Entities</MenuItem>
                  <MenuItem value="orders">orders</MenuItem>
                  <MenuItem value="customers">customers</MenuItem>
                  <MenuItem value="products">products</MenuItem>
                </TextField>
              }
            />
            <CardContent sx={{ pt: 0 }}>
              {checks.length === 0 ? (
                <EmptyState
                  title="No quality checks recorded"
                  description="Run any pipeline to log Pandera and referential integrity check outcomes."
                />
              ) : (
                <TableContainer sx={{ maxHeight: 260 }}>
                  <Table size="small" stickyHeader>
                    <TableHead>
                      <TableRow>
                        <TableCell>Entity</TableCell>
                        <TableCell>Check</TableCell>
                        <TableCell>Status</TableCell>
                        <TableCell align="right">Checked</TableCell>
                        <TableCell align="right">Failed</TableCell>
                        <TableCell>Checked At</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {checks.map((c) => (
                        <TableRow key={c.id} hover>
                          <TableCell>{c.entity_name}</TableCell>
                          <TableCell>{c.check_name}</TableCell>
                          <TableCell>
                            <StatusChip status={c.status} />
                          </TableCell>
                          <TableCell align="right">{formatNumber(c.records_checked)}</TableCell>
                          <TableCell align="right">{formatNumber(c.records_failed)}</TableCell>
                          <TableCell>{formatDateTime(c.checked_at)}</TableCell>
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

      <Card>
        <CardHeader title="Quarantined Rejected Records" />
        <CardContent sx={{ pt: 0 }}>
          {rejected.length === 0 ? (
            <EmptyState
              title="No quarantined rows"
              description="Invalid records rejected during extraction, transformation, or FK checks appear here."
            />
          ) : (
            <TableContainer>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>Entity</TableCell>
                    <TableCell>Stage</TableCell>
                    <TableCell>Source</TableCell>
                    <TableCell>Rejection Reason</TableCell>
                    <TableCell>Rejected At</TableCell>
                    <TableCell align="right">Payload</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {rejected.map((r) => (
                    <TableRow key={r.id} hover>
                      <TableCell>{r.entity_name}</TableCell>
                      <TableCell>
                        <StatusChip status={r.rejection_stage} />
                      </TableCell>
                      <TableCell>{r.source_name}</TableCell>
                      <TableCell>{r.rejection_reason}</TableCell>
                      <TableCell>{formatDateTime(r.rejected_at)}</TableCell>
                      <TableCell align="right">
                        <Button size="small" onClick={() => setSelectedRejected(r)}>
                          Inspect
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          )}
        </CardContent>
      </Card>

      <Dialog
        open={Boolean(selectedRejected)}
        onClose={() => setSelectedRejected(null)}
        maxWidth="sm"
        fullWidth
      >
        <DialogTitle>Rejected Record #{selectedRejected?.id}</DialogTitle>
        <DialogContent dividers>
          <Typography variant="subtitle2" color="error.main" sx={{ mb: 1.5 }}>
            {selectedRejected?.rejection_reason}
          </Typography>
          <Box
            component="pre"
            sx={{ p: 1.5, bgcolor: "#F8FAFC", borderRadius: 1.5, overflow: "auto", fontSize: 12 }}
          >
            {JSON.stringify(selectedRejected?.raw_payload, null, 2)}
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setSelectedRejected(null)}>Close</Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
