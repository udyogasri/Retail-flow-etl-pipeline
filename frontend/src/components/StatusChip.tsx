import { Chip, type ChipProps } from "@mui/material";

const STATUS_COLOR_MAP: Record<string, ChipProps["color"]> = {
  success: "success",
  passed: "success",
  processed: "success",
  active: "success",
  healthy: "success",
  info: "info",
  running: "info",
  pending: "default",
  uploaded: "info",
  partial_success: "warning",
  warning: "warning",
  retrying: "warning",
  failed: "error",
  error: "error",
  critical: "error",
  inactive: "default",
};

export function StatusChip({ status }: { status: string }) {
  const key = status.toLowerCase();
  const color = STATUS_COLOR_MAP[key] ?? "default";
  return (
    <Chip
      size="small"
      label={status.replace(/_/g, " ").toUpperCase()}
      color={color}
      variant={color === "default" ? "outlined" : "filled"}
      sx={{ fontWeight: 700, fontSize: "0.7rem", letterSpacing: "0.03em" }}
    />
  );
}
