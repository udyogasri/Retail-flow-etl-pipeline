export function formatCurrency(value: string | number | null | undefined): string {
  const num = Number(value ?? 0);
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 2,
  }).format(Number.isFinite(num) ? num : 0);
}

export function formatNumber(value: string | number | null | undefined): string {
  const num = Number(value ?? 0);
  return new Intl.NumberFormat("en-US").format(Number.isFinite(num) ? num : 0);
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const dt = new Date(value);
  if (Number.isNaN(dt.getTime())) return value;
  return dt.toLocaleString();
}

export function formatDuration(seconds: string | number | null | undefined): string {
  if (seconds === null || seconds === undefined) return "—";
  const num = Number(seconds);
  if (!Number.isFinite(num)) return "—";
  if (num < 1) return `${Math.round(num * 1000)} ms`;
  if (num < 60) return `${num.toFixed(2)} s`;
  const mins = Math.floor(num / 60);
  const rem = (num % 60).toFixed(1);
  return `${mins}m ${rem}s`;
}

export function formatBytes(bytes: number | null | undefined): string {
  if (!bytes || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const idx = Math.min(units.length - 1, Math.floor(Math.log(bytes) / Math.log(1024)));
  const scaled = bytes / 1024 ** idx;
  return `${scaled.toFixed(idx === 0 ? 0 : 1)} ${units[idx]}`;
}
