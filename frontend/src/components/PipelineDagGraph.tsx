import { useEffect, useMemo, useState } from "react";
import { Link as RouterLink } from "react-router-dom";
import {
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Divider,
  MenuItem,
  Stack,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import AccountTreeIcon from "@mui/icons-material/AccountTree";
import RefreshIcon from "@mui/icons-material/Refresh";
import TerminalIcon from "@mui/icons-material/Terminal";
import VerifiedUserIcon from "@mui/icons-material/VerifiedUser";
import { StatusChip } from "./StatusChip";
import type { GraphNodeStatus, PipelineGraphData, PipelineGraphNode } from "../types/api";
import { formatDateTime, formatDuration, formatNumber } from "../utils/formatters";

const NODE_W = 216;
const NODE_H = 104;
const COL_GAP = 64;
const ROW_GAP = 26;
const PAD = 24;

const STATUS_STYLE: Record<
  GraphNodeStatus,
  { accent: string; bg: string; label: string; badgeBg: string; badgeText: string }
> = {
  success: {
    accent: "#16A34A",
    bg: "#FFFFFF",
    label: "SUCCESS",
    badgeBg: "#DCFCE7",
    badgeText: "#166534",
  },
  warning: {
    accent: "#D97706",
    bg: "#FFFBEB",
    label: "WARNING",
    badgeBg: "#FEF3C7",
    badgeText: "#92400E",
  },
  failed: {
    accent: "#DC2626",
    bg: "#FEF2F2",
    label: "FAILED",
    badgeBg: "#FEE2E2",
    badgeText: "#991B1B",
  },
  running: {
    accent: "#2563EB",
    bg: "#EFF6FF",
    label: "RUNNING",
    badgeBg: "#DBEAFE",
    badgeText: "#1E40AF",
  },
  pending: {
    accent: "#64748B",
    bg: "#F8FAFC",
    label: "PENDING",
    badgeBg: "#E2E8F0",
    badgeText: "#334155",
  },
  skipped: {
    accent: "#64748B",
    bg: "#F8FAFC",
    label: "SKIPPED",
    badgeBg: "#E2E8F0",
    badgeText: "#475569",
  },
  idle: {
    accent: "#94A3B8",
    bg: "#FFFFFF",
    label: "IDLE",
    badgeBg: "#F1F5F9",
    badgeText: "#475569",
  },
};

interface PipelineDagGraphProps {
  graph: PipelineGraphData;
  selectedRunId?: string;
  onSelectRun?: (runId: string) => void;
  onRefresh?: () => void;
  loading?: boolean;
}

function getNodePosition(node: PipelineGraphNode): { x: number; y: number } {
  return {
    x: PAD + node.column * (NODE_W + COL_GAP),
    y: PAD + node.row * (NODE_H + ROW_GAP),
  };
}

export function PipelineDagGraph({
  graph,
  selectedRunId,
  onSelectRun,
  onRefresh,
  loading = false,
}: PipelineDagGraphProps) {
  const [selectedNodeId, setSelectedNodeId] = useState<string>("");

  useEffect(() => {
    if (!graph.nodes.length) {
      setSelectedNodeId("");
      return;
    }
    const existing = graph.nodes.find((n) => n.id === selectedNodeId);
    if (existing) return;
    const priority =
      graph.nodes.find((n) => n.status === "failed") ||
      graph.nodes.find((n) => n.status === "warning") ||
      graph.nodes[0];
    setSelectedNodeId(priority.id);
  }, [graph.pipeline_id, graph.selected_run_id, graph.nodes, selectedNodeId]);

  const nodeById = useMemo(() => {
    const map = new Map<string, PipelineGraphNode>();
    for (const node of graph.nodes) {
      map.set(node.id, node);
    }
    return map;
  }, [graph.nodes]);

  const selectedNode = nodeById.get(selectedNodeId) ?? graph.nodes[0] ?? null;

  const { canvasWidth, canvasHeight } = useMemo(() => {
    const maxCol = Math.max(0, ...graph.nodes.map((n) => n.column));
    const maxRow = Math.max(0, ...graph.nodes.map((n) => n.row));
    return {
      canvasWidth: PAD * 2 + (maxCol + 1) * NODE_W + maxCol * COL_GAP,
      canvasHeight: PAD * 2 + (maxRow + 1) * NODE_H + maxRow * ROW_GAP,
    };
  }, [graph.nodes]);

  return (
    <Card data-testid="pipeline-dag-graph">
      <CardContent>
        <Stack
          direction={{ xs: "column", md: "row" }}
          justifyContent="space-between"
          alignItems={{ xs: "flex-start", md: "center" }}
          spacing={1.5}
          sx={{ mb: 2 }}
        >
          <Box>
            <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
              <AccountTreeIcon color="primary" fontSize="small" />
              <Typography variant="h6" fontWeight={700}>
                Pipeline DAG &amp; Stage Graph
              </Typography>
              <Chip size="small" label={graph.pipeline_name} color="primary" variant="outlined" />
              <Chip size="small" label={graph.pipeline_type.toUpperCase()} />
              {graph.selected_run_status ? (
                <StatusChip status={graph.selected_run_status} />
              ) : (
                <StatusChip status="idle" />
              )}
            </Stack>
            <Typography variant="caption" color="text.secondary" sx={{ mt: 0.5, display: "block" }}>
              {graph.selected_run_id
                ? `Run ${graph.selected_run_id.slice(0, 8)} • Started ${formatDateTime(graph.selected_run_start_time)} • Duration ${formatDuration(graph.selected_run_duration_seconds)}`
                : "Blueprint view — trigger this pipeline to inspect live per-stage row telemetry."}
            </Typography>
          </Box>

          <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
            {onSelectRun && graph.available_runs.length > 0 && (
              <TextField
                select
                size="small"
                label="Inspect Run"
                value={selectedRunId || graph.selected_run_id || ""}
                onChange={(e) => onSelectRun(e.target.value)}
                sx={{ minWidth: 250 }}
              >
                {graph.available_runs.map((r) => (
                  <MenuItem key={r.run_id} value={r.run_id}>
                    {r.run_id.slice(0, 8)} • {r.status.toUpperCase()} ({r.records_extracted} ext /{" "}
                    {r.records_rejected} rej)
                  </MenuItem>
                ))}
              </TextField>
            )}
            {onRefresh && (
              <Button
                size="small"
                variant="outlined"
                startIcon={<RefreshIcon />}
                onClick={onRefresh}
                disabled={loading}
              >
                Refresh
              </Button>
            )}
          </Stack>
        </Stack>

        <Stack direction="row" spacing={2} alignItems="center" flexWrap="wrap" sx={{ mb: 1.5 }}>
          {(["success", "warning", "failed", "skipped", "idle"] as GraphNodeStatus[]).map((st) => (
            <Stack key={st} direction="row" spacing={0.6} alignItems="center">
              <Box
                sx={{
                  width: 10,
                  height: 10,
                  borderRadius: "50%",
                  bgcolor: STATUS_STYLE[st].accent,
                }}
              />
              <Typography variant="caption" color="text.secondary">
                {STATUS_STYLE[st].label}
              </Typography>
            </Stack>
          ))}
          <Typography variant="caption" color="text.secondary">
            • Click any node below to inspect stage metrics &amp; logs
          </Typography>
        </Stack>

        <Box
          sx={{
            position: "relative",
            overflowX: "auto",
            border: "1px solid #E2E8F0",
            borderRadius: 2,
            bgcolor: "#F8FAFC",
            backgroundImage: "radial-gradient(#CBD5E1 1px, transparent 1px)",
            backgroundSize: "18px 18px",
          }}
        >
          <Box sx={{ position: "relative", width: canvasWidth, height: canvasHeight, minWidth: canvasWidth }}>
            <svg
              width={canvasWidth}
              height={canvasHeight}
              style={{ position: "absolute", inset: 0, pointerEvents: "none" }}
            >
              <defs>
                <marker id="arrow-main" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
                  <path d="M0,1 L7,4 L0,7 Z" fill="#2563EB" />
                </marker>
                <marker id="arrow-idle" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
                  <path d="M0,1 L7,4 L0,7 Z" fill="#94A3B8" />
                </marker>
                <marker id="arrow-quarantine" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
                  <path d="M0,1 L7,4 L0,7 Z" fill="#D97706" />
                </marker>
              </defs>

              {graph.edges.map((edge) => {
                const src = nodeById.get(edge.source);
                const tgt = nodeById.get(edge.target);
                if (!src || !tgt) return null;

                const sp = getNodePosition(src);
                const tp = getNodePosition(tgt);
                const sx = sp.x + NODE_W;
                const sy = sp.y + NODE_H / 2;
                const tx = tp.x;
                const ty = tp.y + NODE_H / 2;
                const dx = Math.max(32, (tx - sx) * 0.5);
                const pathD = `M ${sx} ${sy} C ${sx + dx} ${sy}, ${tx - dx} ${ty}, ${tx} ${ty}`;

                const isQuarantine = edge.kind === "quarantine";
                const quarantineActive = isQuarantine && tgt.status === "warning";
                const isActiveMain =
                  !isQuarantine && (src.status === "success" || src.status === "warning" || src.status === "running");

                const stroke = quarantineActive ? "#D97706" : isActiveMain ? "#2563EB" : "#94A3B8";
                const markerEnd = quarantineActive
                  ? "url(#arrow-quarantine)"
                  : isActiveMain
                    ? "url(#arrow-main)"
                    : "url(#arrow-idle)";

                const midX = (sx + tx) / 2;
                const midY = (sy + ty) / 2 - 6;

                return (
                  <g key={edge.id}>
                    <path
                      d={pathD}
                      fill="none"
                      stroke={stroke}
                      strokeWidth={isQuarantine ? 2 : 2.25}
                      strokeDasharray={isQuarantine ? "6 4" : undefined}
                      markerEnd={markerEnd}
                    />
                    {edge.label && (
                      <text
                        x={midX}
                        y={midY}
                        textAnchor="middle"
                        fontSize={10}
                        fontWeight={600}
                        fill={quarantineActive ? "#B45309" : "#64748B"}
                      >
                        {edge.label}
                      </text>
                    )}
                  </g>
                );
              })}
            </svg>

            {graph.nodes.map((node) => {
              const pos = getNodePosition(node);
              const style = STATUS_STYLE[node.status] ?? STATUS_STYLE.idle;
              const isSelected = selectedNode?.id === node.id;

              return (
                <Box
                  key={node.id}
                  role="button"
                  tabIndex={0}
                  data-testid={`dag-node-${node.id}`}
                  onClick={() => setSelectedNodeId(node.id)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      setSelectedNodeId(node.id);
                    }
                  }}
                  sx={{
                    position: "absolute",
                    left: pos.x,
                    top: pos.y,
                    width: NODE_W,
                    height: NODE_H,
                    bgcolor: style.bg,
                    borderRadius: 2,
                    border: isSelected ? "2px solid #1E3A8A" : "1px solid #CBD5E1",
                    borderLeft: `5px solid ${style.accent}`,
                    boxShadow: isSelected
                      ? "0 6px 18px rgba(30, 58, 138, 0.16)"
                      : "0 1px 4px rgba(15, 23, 42, 0.06)",
                    p: 1.25,
                    cursor: "pointer",
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "space-between",
                    transition: "transform 0.12s ease, box-shadow 0.12s ease",
                    "&:hover": {
                      transform: "translateY(-1px)",
                      boxShadow: "0 4px 12px rgba(15, 23, 42, 0.12)",
                    },
                  }}
                >
                  <Stack direction="row" justifyContent="space-between" alignItems="center" spacing={0.5}>
                    <Typography
                      variant="caption"
                      sx={{
                        fontSize: "0.65rem",
                        fontWeight: 700,
                        letterSpacing: "0.05em",
                        color: "text.secondary",
                      }}
                    >
                      {node.stage_type.toUpperCase()}
                    </Typography>
                    <Box
                      component="span"
                      sx={{
                        px: 0.75,
                        py: 0.15,
                        borderRadius: 1,
                        fontSize: "0.62rem",
                        fontWeight: 800,
                        bgcolor: style.badgeBg,
                        color: style.badgeText,
                      }}
                    >
                      {style.label}
                    </Box>
                  </Stack>

                  <Box>
                    <Tooltip title={node.label}>
                      <Typography variant="body2" fontWeight={700} noWrap>
                        {node.label}
                      </Typography>
                    </Tooltip>
                    <Tooltip title={node.table_or_source}>
                      <Typography variant="caption" color="text.secondary" noWrap display="block">
                        {node.table_or_source}
                      </Typography>
                    </Tooltip>
                  </Box>

                  <Stack direction="row" spacing={1} alignItems="center">
                    {node.records_in !== null && (
                      <Typography variant="caption" sx={{ fontSize: "0.68rem", color: "#334155" }}>
                        In: <strong>{formatNumber(node.records_in)}</strong>
                      </Typography>
                    )}
                    {node.records_out !== null && (
                      <Typography variant="caption" sx={{ fontSize: "0.68rem", color: "#15803D" }}>
                        Out: <strong>{formatNumber(node.records_out)}</strong>
                      </Typography>
                    )}
                    {node.records_rejected !== null && node.records_rejected > 0 && (
                      <Typography variant="caption" sx={{ fontSize: "0.68rem", color: "#B45309" }}>
                        Rej: <strong>{formatNumber(node.records_rejected)}</strong>
                      </Typography>
                    )}
                    {node.records_in === null && node.records_out === null && (
                      <Typography variant="caption" sx={{ fontSize: "0.68rem", color: "text.secondary" }} noWrap>
                        {node.subtitle}
                      </Typography>
                    )}
                  </Stack>
                </Box>
              );
            })}
          </Box>
        </Box>

        {selectedNode && (
          <Box
            data-testid="dag-node-inspector"
            sx={{
              mt: 2,
              p: 2,
              borderRadius: 2,
              border: "1px solid #E2E8F0",
              bgcolor: "#FFFFFF",
            }}
          >
            <Stack
              direction={{ xs: "column", sm: "row" }}
              justifyContent="space-between"
              alignItems={{ xs: "flex-start", sm: "center" }}
              spacing={1}
            >
              <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
                <Typography variant="subtitle1" fontWeight={700}>
                  {selectedNode.label}
                </Typography>
                <StatusChip status={selectedNode.status} />
                <Chip size="small" variant="outlined" label={selectedNode.table_or_source} />
              </Stack>

              <Stack direction="row" spacing={1}>
                {(selectedNode.stage_type === "quarantine" ||
                  (selectedNode.records_rejected ?? 0) > 0) && (
                  <Button
                    size="small"
                    variant="outlined"
                    color="warning"
                    startIcon={<VerifiedUserIcon />}
                    component={RouterLink}
                    to="/data-quality"
                  >
                    Inspect Quarantine
                  </Button>
                )}
                {graph.selected_run_id && (
                  <Button
                    size="small"
                    variant="outlined"
                    startIcon={<TerminalIcon />}
                    component={RouterLink}
                    to={`/logs?run_id=${graph.selected_run_id}`}
                  >
                    View Run Logs
                  </Button>
                )}
              </Stack>
            </Stack>

            <Typography variant="body2" color="text.secondary" sx={{ mt: 0.75 }}>
              {selectedNode.subtitle}
            </Typography>

            {Object.keys(selectedNode.details).length > 0 && (
              <Box sx={{ mt: 1.25 }}>
                <Divider sx={{ mb: 1 }} />
                <Typography variant="caption" fontWeight={700} color="text.secondary" display="block">
                  Stage Telemetry Details
                </Typography>
                <Box
                  component="pre"
                  sx={{
                    mt: 0.5,
                    mb: 0,
                    p: 1.25,
                    borderRadius: 1.5,
                    bgcolor: "#F8FAFC",
                    fontSize: 12,
                    overflow: "auto",
                  }}
                >
                  {JSON.stringify(selectedNode.details, null, 2)}
                </Box>
              </Box>
            )}

            {selectedNode.logs.length > 0 && (
              <Box sx={{ mt: 1.25 }}>
                <Divider sx={{ mb: 1 }} />
                <Typography variant="caption" fontWeight={700} color="text.secondary" display="block" gutterBottom>
                  Stage Execution Logs ({selectedNode.logs.length})
                </Typography>
                <Stack spacing={0.5}>
                  {selectedNode.logs.map((entry, idx) => (
                    <Stack key={`${entry.task_name}-${idx}`} direction="row" spacing={1} alignItems="center">
                      <StatusChip status={entry.severity} />
                      <Typography variant="caption" fontWeight={700}>
                        {entry.task_name}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {entry.message}
                      </Typography>
                    </Stack>
                  ))}
                </Stack>
              </Box>
            )}
          </Box>
        )}
      </CardContent>
    </Card>
  );
}
