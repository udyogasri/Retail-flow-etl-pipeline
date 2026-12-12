import { useEffect, useState } from "react";
import {
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  Grid,
  MenuItem,
  Switch,
  TextField,
} from "@mui/material";
import type { PipelineConfig, PipelineCreatePayload, PipelineType, SourceType } from "../types/api";

interface PipelineFormDialogProps {
  open: boolean;
  initial?: PipelineConfig | null;
  saving?: boolean;
  onClose: () => void;
  onSubmit: (payload: PipelineCreatePayload) => Promise<void>;
}

const PIPELINE_TYPES: PipelineType[] = [
  "orders_csv",
  "orders_api",
  "customers_csv",
  "products_csv",
  "full_e2e",
];

const SOURCE_TYPES: SourceType[] = ["csv", "json", "api", "composite"];

export function PipelineFormDialog({
  open,
  initial,
  saving = false,
  onClose,
  onSubmit,
}: PipelineFormDialogProps) {
  const [name, setName] = useState("");
  const [pipelineType, setPipelineType] = useState<PipelineType>("orders_csv");
  const [sourceType, setSourceType] = useState<SourceType>("csv");
  const [sourcePath, setSourcePath] = useState("data/sample/orders.csv");
  const [scheduleCron, setScheduleCron] = useState("0 2 * * *");
  const [description, setDescription] = useState("");
  const [retryLimit, setRetryLimit] = useState(3);
  const [retryDelay, setRetryDelay] = useState(30);
  const [incrementalColumn, setIncrementalColumn] = useState("updated_at");
  const [isActive, setIsActive] = useState(true);

  useEffect(() => {
    if (initial) {
      setName(initial.name);
      setPipelineType(initial.pipeline_type);
      setSourceType(initial.source_type);
      setSourcePath(initial.source_path_or_url || "");
      setScheduleCron(initial.schedule_cron || "");
      setDescription(initial.description || "");
      setRetryLimit(initial.retry_limit);
      setRetryDelay(initial.retry_delay_seconds);
      setIncrementalColumn(initial.incremental_column || "updated_at");
      setIsActive(initial.is_active);
    } else {
      setName("");
      setPipelineType("orders_csv");
      setSourceType("csv");
      setSourcePath("data/sample/orders.csv");
      setScheduleCron("0 2 * * *");
      setDescription("");
      setRetryLimit(3);
      setRetryDelay(30);
      setIncrementalColumn("updated_at");
      setIsActive(true);
    }
  }, [initial, open]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await onSubmit({
      name: name.trim(),
      pipeline_type: pipelineType,
      source_type: sourceType,
      source_path_or_url: sourcePath.trim() || null,
      schedule_cron: scheduleCron.trim() || null,
      description: description.trim() || null,
      retry_limit: Number(retryLimit),
      retry_delay_seconds: Number(retryDelay),
      incremental_column: incrementalColumn.trim() || null,
      is_active: isActive,
    });
  };

  return (
    <Dialog open={open} onClose={saving ? undefined : onClose} maxWidth="sm" fullWidth>
      <form onSubmit={handleSubmit}>
        <DialogTitle>{initial ? "Edit Pipeline Configuration" : "Create ETL Pipeline"}</DialogTitle>
        <DialogContent dividers>
          <Grid container spacing={2} sx={{ pt: 0.5 }}>
            <Grid item xs={12}>
              <TextField
                label="Pipeline Name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                fullWidth
                placeholder="e.g. regional_orders_csv"
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                select
                label="Pipeline Type"
                value={pipelineType}
                onChange={(e) => setPipelineType(e.target.value as PipelineType)}
                fullWidth
              >
                {PIPELINE_TYPES.map((t) => (
                  <MenuItem key={t} value={t}>
                    {t}
                  </MenuItem>
                ))}
              </TextField>
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                select
                label="Source Type"
                value={sourceType}
                onChange={(e) => setSourceType(e.target.value as SourceType)}
                fullWidth
              >
                {SOURCE_TYPES.map((s) => (
                  <MenuItem key={s} value={s}>
                    {s}
                  </MenuItem>
                ))}
              </TextField>
            </Grid>
            <Grid item xs={12}>
              <TextField
                label="Source Path or API Endpoint"
                value={sourcePath}
                onChange={(e) => setSourcePath(e.target.value)}
                fullWidth
                placeholder="data/sample/orders.csv or /v1/orders"
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                label="Cron Schedule"
                value={scheduleCron}
                onChange={(e) => setScheduleCron(e.target.value)}
                fullWidth
                placeholder="0 2 * * *"
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                label="Incremental Column"
                value={incrementalColumn}
                onChange={(e) => setIncrementalColumn(e.target.value)}
                fullWidth
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                type="number"
                label="Retry Limit"
                value={retryLimit}
                onChange={(e) => setRetryLimit(Number(e.target.value))}
                inputProps={{ min: 0, max: 10 }}
                fullWidth
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                type="number"
                label="Retry Delay (seconds)"
                value={retryDelay}
                onChange={(e) => setRetryDelay(Number(e.target.value))}
                inputProps={{ min: 1, max: 3600 }}
                fullWidth
              />
            </Grid>
            <Grid item xs={12}>
              <TextField
                label="Description"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                multiline
                rows={2}
                fullWidth
              />
            </Grid>
            <Grid item xs={12}>
              <FormControlLabel
                control={<Switch checked={isActive} onChange={(e) => setIsActive(e.target.checked)} />}
                label="Pipeline Active"
              />
            </Grid>
          </Grid>
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" variant="contained" disabled={saving}>
            {saving ? "Saving..." : initial ? "Save Changes" : "Create Pipeline"}
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  );
}
