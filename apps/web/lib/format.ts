/** Pure formatting helpers (unit-tested in tests/format.test.ts). */

export function shortHash(oid: string | null | undefined, n = 8): string {
  if (!oid) return "";
  return oid.length > n ? oid.slice(0, n) : oid;
}

const UNITS = ["B", "KB", "MB", "GB", "TB"];
export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined || !Number.isFinite(bytes)) return "—";
  let v = bytes;
  let i = 0;
  while (Math.abs(v) >= 1024 && i < UNITS.length - 1) {
    v /= 1024;
    i++;
  }
  return `${i === 0 ? v : v.toFixed(v >= 10 ? 0 : 1)} ${UNITS[i]}`;
}

/** Server timestamps may be naive (UTC without "Z"); treat them as UTC. */
export function parseDate(s: string | null | undefined): Date | null {
  if (!s) return null;
  const iso = /[zZ]|[+-]\d\d:?\d\d$/.test(s) ? s : `${s}Z`;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? null : d;
}

export function formatDate(s: string | null | undefined): string {
  const d = parseDate(s);
  if (!d) return "—";
  return d.toLocaleDateString("en-CA", { year: "numeric", month: "short", day: "numeric", timeZone: "UTC" });
}

export function formatDateTime(s: string | null | undefined): string {
  const d = parseDate(s);
  if (!d) return "—";
  return `${d.toISOString().slice(0, 16).replace("T", " ")} UTC`;
}

export function relativeTime(s: string | null | undefined, now: Date = new Date()): string {
  const d = parseDate(s);
  if (!d) return "—";
  const sec = Math.round((now.getTime() - d.getTime()) / 1000);
  const abs = Math.abs(sec);
  const fut = sec < 0;
  const fmt = (n: number, u: string) => (fut ? `in ${n}${u}` : `${n}${u} ago`);
  if (abs < 45) return "just now";
  if (abs < 3600) return fmt(Math.round(abs / 60), "m");
  if (abs < 86400) return fmt(Math.round(abs / 3600), "h");
  if (abs < 86400 * 30) return fmt(Math.round(abs / 86400), "d");
  return formatDate(s);
}

/** Metric value: up to 4 significant decimals, no trailing zeros. */
export function formatMetric(v: number | null | undefined, digits = 4): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  if (!Number.isFinite(v)) return String(v);
  if (Number.isInteger(v)) return v.toLocaleString("en-US");
  const abs = Math.abs(v);
  if (abs !== 0 && (abs < 1e-3 || abs >= 1e6)) return v.toExponential(2);
  return String(Number(v.toFixed(digits)));
}

export function formatDelta(v: number | null | undefined, digits = 4): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  const s = formatMetric(v, digits);
  return v > 0 ? `+${s}` : s;
}

export function formatMeanSd(mean: number | null | undefined, sd: number | null | undefined, digits = 4): string {
  if (mean === null || mean === undefined) return "—";
  return sd === null || sd === undefined ? formatMetric(mean, digits) : `${formatMetric(mean, digits)} ± ${formatMetric(sd, digits)}`;
}

export function formatDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) return "—";
  if (seconds < 1) return `${Math.round(seconds * 1000)} ms`;
  if (seconds < 60) return `${seconds.toFixed(seconds < 10 ? 1 : 0)} s`;
  const m = Math.floor(seconds / 60);
  const s = Math.round(seconds % 60);
  if (m < 60) return `${m}m ${s}s`;
  return `${Math.floor(m / 60)}h ${m % 60}m`;
}

export function pluralize(n: number, one: string, many = `${one}s`): string {
  return `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;
}

/** "refs/heads/main" → { kind: "branch", name: "main" } */
export function parseRef(ref: string): { kind: "branch" | "tag" | "release" | "other"; name: string } {
  if (ref.startsWith("refs/heads/")) return { kind: "branch", name: ref.slice(11) };
  if (ref.startsWith("refs/tags/")) return { kind: "tag", name: ref.slice(10) };
  if (ref.startsWith("refs/releases/")) return { kind: "release", name: ref.slice(14) };
  return { kind: "other", name: ref };
}

/** Entity ids look like "type:slug". */
export function entityType(id: string): string {
  const i = id.indexOf(":");
  return i === -1 ? "" : id.slice(0, i);
}

export function humanize(s: string | null | undefined): string {
  if (!s) return "";
  const t = s.replace(/[_-]+/g, " ").trim();
  return t.charAt(0).toUpperCase() + t.slice(1);
}

/** Stringify an arbitrary config value compactly for table cells. */
export function formatValue(v: unknown): string {
  if (v === undefined) return "—";
  if (v === null) return "null";
  if (typeof v === "number") return formatMetric(v, 6);
  if (typeof v === "string") return v;
  if (typeof v === "boolean") return String(v);
  return JSON.stringify(v);
}

/** Splits assistant answer text into plain text and [S#] citation tokens. */
export function splitCitations(text: string): ({ kind: "text"; text: string } | { kind: "cite"; sid: string })[] {
  const out: ({ kind: "text"; text: string } | { kind: "cite"; sid: string })[] = [];
  const re = /\[(S\d+)\]/g;
  let last = 0;
  let m: RegExpExecArray | null;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) out.push({ kind: "text", text: text.slice(last, m.index) });
    out.push({ kind: "cite", sid: m[1] as string });
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push({ kind: "text", text: text.slice(last) });
  return out;
}
