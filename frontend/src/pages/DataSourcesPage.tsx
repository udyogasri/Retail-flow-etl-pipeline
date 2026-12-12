import { useState } from "react";
import {
  Box,
  Button,
  Card,
  CardContent,
  Grid,
  MenuItem,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import CloudUploadIcon from "@mui/icons-material/CloudUpload";
import PlayArrowIcon from "@mui/icons-material/PlayArrow";
import RefreshIcon from "@mui/icons-material/Refresh";
import { EmptyState } from "../components/EmptyState";
import { ErrorAlert } from "../components/ErrorAlert";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { PageHeader } from "../components/PageHeader";
import { StatusChip } from "../components/StatusChip";
import { useAsyncData } from "../hooks/useAsyncData";
import { useSnackbar } from "../hooks/useSnackbar";
import { extractErrorMessage } from "../services/apiClient";
import { retailflowApi } from "../services/retailflowApi";
import type { DataSource, EntityType } from "../types/api";
import { formatBytes, formatDateTime, formatNumber } from "../utils/formatters";

const PIPELINE_TYPE_BY_ENTITY: Record<EntityType, string> = {
  orders: "orders_csv",
  customers: "customers_csv",
  products: "products_csv",
};

export function DataSourcesPage() {
  const { notify } = useSnackbar();
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [entityType, setEntityType] = useState<EntityType>("orders");
  const [uploading, setUploading] = useState(false);

  const sourcesQuery = useAsyncData(
    () => retailflowApi.listDataSources({ page: 1, page_size: 50 }),
    []
  );
  const pipelinesQuery = useAsyncData(() => retailflowApi.listPipelines({ page: 1, page_size: 50 }), []);

  const sources = sourcesQuery.data?.items ?? [];
  const pipelines = pipelinesQuery.data?.items ?? [];

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      notify("Select a CSV or JSON file first", "warning");
      return;
    }
    setUploading(true);
    try {
      const created = await retailflowApi.uploadDataFile(selectedFile, entityType);
      notify(`Uploaded '${created.original_filename}' (${created.row_count_detected ?? 0} rows)`, "success");
      setSelectedFile(null);
      await sourcesQuery.reload();
    } catch (err) {
      notify(extractErrorMessage(err), "error");
    } finally {
      setUploading(false);
    }
  };

  const handleProcessSource = async (source: DataSource) => {
    const targetType = PIPELINE_TYPE_BY_ENTITY[source.entity_type];
    const match = pipelines.find((p) => p.pipeline_type === targetType && p.is_active);
    if (!match) {
      notify(`No active '${targetType}' pipeline found to process this file.`, "warning");
      return;
    }
    try {
      const run = await retailflowApi.triggerPipeline(match.id, {
        source_id: source.id,
        trigger_type: "manual",
      });
      notify(
        `Processing '${source.original_filename}' via '${match.name}' (Run ${run.run_id.slice(0, 8)})`,
        "success"
      );
      await sourcesQuery.reload();
    } catch (err) {
      notify(extractErrorMessage(err), "error");
    }
  };

  return (
    <Box>
      <PageHeader
        title="Data Sources"
        subtitle="Upload CSV or JSON datasets, inspect file checksums, and trigger ingestion."
        actions={
          <Button variant="outlined" startIcon={<RefreshIcon />} onClick={() => void sourcesQuery.reload()}>
            Refresh
          </Button>
        }
      />

      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Typography variant="h6" sx={{ mb: 2 }}>
            Upload CSV or JSON Source File
          </Typography>
          <form onSubmit={handleUpload}>
            <Grid container spacing={2} alignItems="center">
              <Grid item xs={12} sm={4} md={3}>
                <TextField
                  select
                  label="Target Entity"
                  value={entityType}
                  onChange={(e) => setEntityType(e.target.value as EntityType)}
                  size="small"
                  fullWidth
                >
                  <MenuItem value="orders">orders</MenuItem>
                  <MenuItem value="customers">customers</MenuItem>
                  <MenuItem value="products">products</MenuItem>
                </TextField>
              </Grid>
              <Grid item xs={12} sm={5} md={5}>
                <Button variant="outlined" component="label" fullWidth sx={{ justifyContent: "flex-start" }}>
                  {selectedFile ? selectedFile.name : "Choose .csv or .json file..."}
                  <input
                    hidden
                    type="file"
                    accept=".csv,.json,.ndjson"
                    onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
                  />
                </Button>
              </Grid>
              <Grid item xs={12} sm={3} md={2}>
                <Button
                  type="submit"
                  variant="contained"
                  startIcon={<CloudUploadIcon />}
                  disabled={uploading || !selectedFile}
                  fullWidth
                >
                  {uploading ? "Uploading..." : "Upload"}
                </Button>
              </Grid>
            </Grid>
          </form>
        </CardContent>
      </Card>

      {sourcesQuery.error && (
        <ErrorAlert message={sourcesQuery.error} onRetry={() => void sourcesQuery.reload()} />
      )}
      {sourcesQuery.loading && !sourcesQuery.data && <LoadingSkeleton cards={4} height={80} />}

      {!sourcesQuery.loading && sources.length === 0 ? (
        <EmptyState
          title="No uploaded source files yet"
          description="Upload a CSV or JSON file above to inspect metadata and ingest it into the warehouse."
        />
      ) : (
        <Card>
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Filename</TableCell>
                  <TableCell>Entity</TableCell>
                  <TableCell>Format</TableCell>
                  <TableCell align="right">Size</TableCell>
                  <TableCell align="right">Rows</TableCell>
                  <TableCell>Checksum (SHA-256)</TableCell>
                  <TableCell>Status</TableCell>
                  <TableCell>Uploaded</TableCell>
                  <TableCell align="right">Action</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {sources.map((src) => (
                  <TableRow key={src.id} hover>
                    <TableCell>
                      <Typography variant="body2" fontWeight={700}>
                        {src.original_filename}
                      </Typography>
                    </TableCell>
                    <TableCell>{src.entity_type}</TableCell>
                    <TableCell>{src.file_format.toUpperCase()}</TableCell>
                    <TableCell align="right">{formatBytes(src.file_size_bytes)}</TableCell>
                    <TableCell align="right">{formatNumber(src.row_count_detected)}</TableCell>
                    <TableCell>
                      <Typography variant="caption" sx={{ fontFamily: "monospace" }}>
                        {src.checksum_sha256.slice(0, 12)}...
                      </Typography>
                    </TableCell>
                    <TableCell>
                      <StatusChip status={src.processing_status} />
                    </TableCell>
                    <TableCell>{formatDateTime(src.uploaded_at)}</TableCell>
                    <TableCell align="right">
                      <Stack direction="row" justifyContent="flex-end">
                        <Button
                          size="small"
                          variant="outlined"
                          startIcon={<PlayArrowIcon />}
                          onClick={() => void handleProcessSource(src)}
                        >
                          Ingest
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
    </Box>
  );
}
