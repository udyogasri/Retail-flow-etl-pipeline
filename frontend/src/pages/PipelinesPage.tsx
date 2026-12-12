import { useEffect, useState } from "react";
import {
  Box,
  Button,
  Card,
  CardContent,
  Checkbox,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  FormControlLabel,
  Grid,
  IconButton,
  MenuItem,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import AccountTreeIcon from "@mui/icons-material/AccountTree";
import AddIcon from "@mui/icons-material/Add";
import EditIcon from "@mui/icons-material/Edit";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import PlayArrowIcon from "@mui/icons-material/PlayArrow";
import RefreshIcon from "@mui/icons-material/Refresh";
import { EmptyState } from "../components/EmptyState";
import { ErrorAlert } from "../components/ErrorAlert";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { PageHeader } from "../components/PageHeader";
import { PipelineDagGraph } from "../components/PipelineDagGraph";
import { PipelineFormDialog } from "../components/PipelineFormDialog";
import { StatusChip } from "../components/StatusChip";
import { useAsyncData } from "../hooks/useAsyncData";
import { useSnackbar } from "../hooks/useSnackbar";
import { extractErrorMessage } from "../services/apiClient";
import { retailflowApi } from "../services/retailflowApi";
import type { PipelineConfig, PipelineCreatePayload } from "../types/api";
import { formatDateTime } from "../utils/formatters";

export function PipelinesPage() {
  const { notify } = useSnackbar();
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<PipelineConfig | null>(null);
  const [saving, setSaving] = useState(false);

  const [detailTarget, setDetailTarget] = useState<PipelineConfig | null>(null);
  const [runTarget, setRunTarget] = useState<PipelineConfig | null>(null);
  const [fullRefresh, setFullRefresh] = useState(false);
  const [triggering, setTriggering] = useState(false);
  const [selectedGraphPipelineId, setSelectedGraphPipelineId] = useState<string>("");
  const [selectedGraphRunId, setSelectedGraphRunId] = useState<string>("");

  const { data, loading, error, reload } = useAsyncData(
    () =>
      retailflowApi.listPipelines({
        page: 1,
        page_size: 50,
        search: search || undefined,
        pipeline_type: typeFilter || undefined,
        sort_by: "name",
        sort_order: "asc",
      }),
    [search, typeFilter]
  );

  const pipelines = data?.items ?? [];

  useEffect(() => {
    if (!pipelines.length) {
      setSelectedGraphPipelineId("");
      setSelectedGraphRunId("");
      return;
    }
    const stillVisible = pipelines.some((p) => p.id === selectedGraphPipelineId);
    if (!stillVisible) {
      const preferred = pipelines.find((p) => p.pipeline_type === "full_e2e") ?? pipelines[0];
      setSelectedGraphPipelineId(preferred.id);
      setSelectedGraphRunId("");
    }
  }, [pipelines, selectedGraphPipelineId]);

  const {
    data: graphData,
    loading: graphLoading,
    error: graphError,
    reload: reloadGraph,
  } = useAsyncData(
    () =>
      selectedGraphPipelineId
        ? retailflowApi.getPipelineGraph(selectedGraphPipelineId, selectedGraphRunId || undefined)
        : Promise.resolve(null),
    [selectedGraphPipelineId, selectedGraphRunId]
  );

  const handleSave = async (payload: PipelineCreatePayload) => {
    setSaving(true);
    try {
      if (editing) {
        await retailflowApi.updatePipeline(editing.id, payload);
        notify(`Updated pipeline '${payload.name}'`, "success");
      } else {
        await retailflowApi.createPipeline(payload);
        notify(`Created pipeline '${payload.name}'`, "success");
      }
      setFormOpen(false);
      setEditing(null);
      await reload();
    } catch (err) {
      notify(extractErrorMessage(err), "error");
    } finally {
      setSaving(false);
    }
  };

  const handleConfirmRun = async () => {
    if (!runTarget) return;
    setTriggering(true);
    try {
      const run = await retailflowApi.triggerPipeline(runTarget.id, {
        full_refresh: fullRefresh,
        trigger_type: "manual",
      });
      notify(`Triggered '${runTarget.name}' (Run ${run.run_id.slice(0, 8)})`, "success");
      setSelectedGraphPipelineId(runTarget.id);
      setSelectedGraphRunId(run.run_id);
      setRunTarget(null);
      setFullRefresh(false);
      setTimeout(() => void reloadGraph(), 1200);
    } catch (err) {
      notify(extractErrorMessage(err), "error");
    } finally {
      setTriggering(false);
    }
  };

  return (
    <Box>
      <PageHeader
        title="Pipeline Management"
        subtitle="Configure, schedule, inspect, and manually trigger ETL pipelines."
        actions={
          <>
            <Button variant="outlined" startIcon={<RefreshIcon />} onClick={() => void reload()}>
              Refresh
            </Button>
            <Button
              variant="contained"
              startIcon={<AddIcon />}
              onClick={() => {
                setEditing(null);
                setFormOpen(true);
              }}
            >
              New Pipeline
            </Button>
          </>
        }
      />

      <Card sx={{ mb: 2.5 }}>
        <CardContent>
          <Grid container spacing={2}>
            <Grid item xs={12} sm={6} md={4}>
              <TextField
                label="Search Pipelines"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                size="small"
                fullWidth
              />
            </Grid>
            <Grid item xs={12} sm={6} md={3}>
              <TextField
                select
                label="Pipeline Type"
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value)}
                size="small"
                fullWidth
              >
                <MenuItem value="">All Types</MenuItem>
                <MenuItem value="customers_csv">customers_csv</MenuItem>
                <MenuItem value="products_csv">products_csv</MenuItem>
                <MenuItem value="orders_csv">orders_csv</MenuItem>
                <MenuItem value="orders_api">orders_api</MenuItem>
                <MenuItem value="full_e2e">full_e2e</MenuItem>
              </TextField>
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      {error && <ErrorAlert message={error} onRetry={() => void reload()} />}
      {loading && !data && <LoadingSkeleton cards={4} height={90} />}

      {!loading && pipelines.length === 0 ? (
        <EmptyState
          title="No pipelines match your filter"
          description="Adjust your search filter or create a new ETL pipeline configuration."
        />
      ) : (
        <Card>
          <TableContainer>
            <Table>
              <TableHead>
                <TableRow>
                  <TableCell>Name</TableCell>
                  <TableCell>Type</TableCell>
                  <TableCell>Source</TableCell>
                  <TableCell>Schedule (Cron)</TableCell>
                  <TableCell>Status</TableCell>
                  <TableCell align="right">Actions</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {pipelines.map((p) => (
                  <TableRow key={p.id} hover>
                    <TableCell>
                      <Typography variant="body2" fontWeight={700}>
                        {p.name}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {p.description || "No description"}
                      </Typography>
                    </TableCell>
                    <TableCell>{p.pipeline_type}</TableCell>
                    <TableCell>
                      <Typography variant="body2">{p.source_type.toUpperCase()}</Typography>
                      <Typography variant="caption" color="text.secondary">
                        {p.source_path_or_url || "—"}
                      </Typography>
                    </TableCell>
                    <TableCell>{p.schedule_cron || "Manual only"}</TableCell>
                    <TableCell>
                      <StatusChip status={p.is_active ? "active" : "inactive"} />
                    </TableCell>
                    <TableCell align="right">
                      <Stack direction="row" spacing={0.5} justifyContent="flex-end">
                        <Tooltip title="View DAG Graph">
                          <IconButton
                            size="small"
                            color={p.id === selectedGraphPipelineId ? "primary" : "default"}
                            onClick={() => {
                              setSelectedGraphPipelineId(p.id);
                              setSelectedGraphRunId("");
                            }}
                          >
                            <AccountTreeIcon fontSize="small" />
                          </IconButton>
                        </Tooltip>
                        <Tooltip title="View Details">
                          <IconButton size="small" onClick={() => setDetailTarget(p)}>
                            <InfoOutlinedIcon fontSize="small" />
                          </IconButton>
                        </Tooltip>
                        <Tooltip title="Edit Configuration">
                          <IconButton
                            size="small"
                            onClick={() => {
                              setEditing(p);
                              setFormOpen(true);
                            }}
                          >
                            <EditIcon fontSize="small" />
                          </IconButton>
                        </Tooltip>
                        <Button
                          size="small"
                          variant="contained"
                          startIcon={<PlayArrowIcon />}
                          disabled={!p.is_active}
                          onClick={() => {
                            setFullRefresh(false);
                            setRunTarget(p);
                          }}
                        >
                          Run
                        </Button>
                      </Stack>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        </Card>
      )}

      {selectedGraphPipelineId && (
        <Box sx={{ mt: 3 }}>
          {graphError && <ErrorAlert message={graphError} onRetry={() => void reloadGraph()} />}
          {graphData && (
            <PipelineDagGraph
              graph={graphData}
              selectedRunId={selectedGraphRunId || graphData.selected_run_id || ""}
              onSelectRun={(nextRunId) => setSelectedGraphRunId(nextRunId)}
              onRefresh={() => void reloadGraph()}
              loading={graphLoading}
            />
          )}
        </Box>
      )}

      <PipelineFormDialog
        open={formOpen}
        initial={editing}
        saving={saving}
        onClose={() => {
          setFormOpen(false);
          setEditing(null);
        }}
        onSubmit={handleSave}
      />

      <Dialog open={Boolean(detailTarget)} onClose={() => setDetailTarget(null)} maxWidth="sm" fullWidth>
        <DialogTitle>Pipeline Details — {detailTarget?.name}</DialogTitle>
        <DialogContent dividers>
          {detailTarget && (
            <Stack spacing={1.25}>
              <Typography variant="body2">
                <strong>ID:</strong> {detailTarget.id}
              </Typography>
              <Typography variant="body2">
                <strong>Type:</strong> {detailTarget.pipeline_type} ({detailTarget.source_type})
              </Typography>
              <Typography variant="body2">
                <strong>Source Path / URL:</strong> {detailTarget.source_path_or_url || "—"}
              </Typography>
              <Typography variant="body2">
                <strong>Schedule Cron:</strong> {detailTarget.schedule_cron || "Manual"}
              </Typography>
              <Typography variant="body2">
                <strong>Incremental Column:</strong> {detailTarget.incremental_column || "None"}
              </Typography>
              <Typography variant="body2">
                <strong>Retry Policy:</strong> {detailTarget.retry_limit} retries /{" "}
                {detailTarget.retry_delay_seconds}s delay
              </Typography>
              <Typography variant="body2">
                <strong>Last Updated:</strong> {formatDateTime(detailTarget.updated_at)}
              </Typography>
              <Divider />
              <Typography variant="caption" fontWeight={700}>
                Configuration JSON
              </Typography>
              <Box
                component="pre"
                sx={{ p: 1.5, bgcolor: "#F8FAFC", borderRadius: 1.5, overflow: "auto", fontSize: 12 }}
              >
                {JSON.stringify(detailTarget.config_json, null, 2)}
              </Box>
            </Stack>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDetailTarget(null)}>Close</Button>
        </DialogActions>
      </Dialog>

      <Dialog open={Boolean(runTarget)} onClose={() => setRunTarget(null)} maxWidth="xs" fullWidth>
        <DialogTitle>Trigger Pipeline Execution</DialogTitle>
        <DialogContent>
          <Typography variant="body2" sx={{ mb: 1.5 }}>
            Execute <strong>{runTarget?.name}</strong> now?
          </Typography>
          <FormControlLabel
            control={
              <Checkbox checked={fullRefresh} onChange={(e) => setFullRefresh(e.target.checked)} />
            }
            label="Force full refresh (ignore incremental watermarks)"
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setRunTarget(null)} disabled={triggering}>
            Cancel
          </Button>
          <Button variant="contained" onClick={() => void handleConfirmRun()} disabled={triggering}>
            {triggering ? "Triggering..." : "Run Pipeline"}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
